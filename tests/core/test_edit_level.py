"""The `edit` level: a build after an edit measures the checks about one part or one joint, and says of each check about
a whole assembly that it has not run on this model, never that it passed (`aicad.levels`, `Declaration.scope`)."""
import functools
import random
from dataclasses import dataclass

import pytest

from aicad import Assembly, Box, Length, Part, build, min_wall, mm
from aicad.actions import ACTIONS, run_level, validate
from aicad.cache import BuildCache
from aicad.checks import MinWall, declares
from aicad.cli import main
from aicad.errors import AicadError
from aicad.levels import Level, above, form_at, sits_at


@dataclass(frozen=True)
class WideWall(MinWall):
    """A wall check that says it is about the whole assembly: cheap, kept by the check cache, and wide."""

    levels = ("fast", "heavy")
    scope = "assembly"


@declares
def wide_wall(t=None, *, name=None):
    return WideWall(t, name=name)


class Plate(Part):
    thick: Length = 4 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, self.thick)

    def checks(self):
        yield min_wall(2 * mm, name="wall")


class Machine(Assembly):
    a: Length = 4 * mm
    b: Length = 4 * mm

    def build(self):
        self.one = Plate(thick=self.a)
        self.two = Plate(thick=self.b).at(40 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield wide_wall(3 * mm, name="wide")


@pytest.fixture
def cache(tmp_path) -> BuildCache:
    return BuildCache(tmp_path / "cache")


def _wide(result) -> list:
    """The states the build gives the wide check at fast."""
    return [(a.state, a.status) for a in result.above if a.name.endswith("wide") and a.level == "fast"]


# --- what runs -------------------------------------------------------------------------------------------------------


def test_edit_runs_the_fast_form_of_what_is_about_a_part_or_a_joint():
    assert form_at(MinWall(), "edit") is Level.FAST and sits_at(MinWall()) is Level.EDIT
    assert form_at(WideWall(), "edit") is None and sits_at(WideWall()) is Level.FAST
    assert above(WideWall(), "edit") == [(Level.FAST, Level.FAST), (Level.HEAVY, Level.HEAVY)]
    assert above(MinWall(), "edit", Level.FAST) == []


def test_runs_at_edit_keeps_a_wide_check_in_every_build():
    assert form_at(WideWall(runs_at="edit"), "edit") is Level.HEAVY
    assert form_at(MinWall(runs_at="fast"), "edit") is None


def test_a_declaration_that_misstates_either_is_refused():
    @dataclass(frozen=True)
    class Vague(MinWall):
        scope = "everything"

    @dataclass(frozen=True)
    class Early(MinWall):
        levels = ("edit",)

    for wrong, said in ((Vague(), "Vague.scope must be one of part, joint, assembly"), (Early(), "edit is no form")):
        with pytest.raises(AicadError, match=said) as err:
            form_at(wrong, "edit")
        assert err.value.code == "bad-kit"


# --- what a build says of what it left out -------------------------------------------------------------------------


def test_a_wide_check_that_would_fail_is_never_counted_as_passed(cache):
    thin = functools.partial(build, Machine(a=2.5 * mm), cache=cache)  # thick enough for each part, not for the machine
    first = thin(level="edit")
    assert first.ok and [c.name for c in first.checks] == ["wall", "wall"]
    assert _wide(first) == [("never", None)]
    assert "2 checks passed at edit" in str(first) and "fast: 1 never run (wide)" in str(first)

    assert not thin(level="fast").ok
    after = thin(level="edit")  # the failure is known now, of this very model
    assert not after.ok and _wide(after) == [("current", "fail")]

    mended = build(Machine(a=5 * mm), level="edit", cache=cache)  # another model: the failure is not its own
    assert mended.ok and _wide(mended) == [("stale", "fail")] and "out of date (wide: last failed" in str(mended)


def test_an_edit_after_a_pass_leaves_the_wide_check_out_of_date(cache):
    assert build(Machine(), level="fast", cache=cache).ok
    assert _wide(build(Machine(), level="edit", cache=cache)) == [("current", "pass")]
    edited = build(Machine(b=3.5 * mm), level="edit", cache=cache)
    assert _wide(edited) == [("stale", "pass")]
    assert len(edited.check_cache["hits"]) == 1  # the plate no one touched


def test_random_edits_at_random_levels_say_current_only_of_what_a_fresh_run_finds(cache):
    rng = random.Random(1170)
    for _ in range(40):
        params = {k: rng.choice([2.5, 3.5, 4.0]) * mm for k in ("a", "b")}
        got = build(Machine(**params), level=rng.choice(["edit", "edit", "fast", "heavy"]), cache=cache)
        fresh = build(Machine(**params), level="fast")
        truth = next(c.status for c in fresh.checks if c.name == "wide")
        ran = [c.status for c in got.checks if c.name == "wide"]
        said = [status for state, status in _wide(got) if state == "current"]
        assert (ran or said or [truth]) == [truth]
        assert ran or _wide(got)  # run, or named as still to run
        assert got.ok == (truth == "pass" if ran or said else True)


# --- where it is the default -------------------------------------------------------------------------------------------


PART = """from aicad import Box, Part, mm
from tests.core.test_edit_level import wide_wall


class Kit(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 2 * mm)

    def checks(self):
        yield wide_wall(3 * mm, name="wide")
"""


def test_a_plain_build_runs_at_edit_and_a_test_at_fast(tmp_path, monkeypatch, capsys):
    (tmp_path / "parts").mkdir()
    (tmp_path / "parts" / "kit.py").write_text(PART)
    (tmp_path / "project.toml").write_text("")
    monkeypatch.chdir(tmp_path)
    assert main(["build", "parts/kit.py", "--no-skills"]) == 0
    said = capsys.readouterr().out
    assert "0 checks passed at edit" in said and "fast: 1 never run (wide)" in said
    assert main(["test"]) != 0


def test_the_actions_default_as_the_commands_do():
    assert validate("build", ACTIONS["build"], {"target": "x.py"})["level"] == "edit" and validate("test", ACTIONS["test"], {"dir": "."})["level"] == "fast"
    assert run_level("build", {}) == "edit" and run_level("inspect", {}) == "fast"
    assert run_level("export", {"format": "fab"}) == "heavy"
    assert build(Plate()).level == "fast"
