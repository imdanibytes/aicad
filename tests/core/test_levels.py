"""Check levels (spec `2026-11-22-aicad-check-levels-design.md`, plan T1-T3): `aicad.levels`' order and forms, a
declaration's `runs_at=`, a run at a level measuring each check at its heaviest form at or below it, what a build
says above its level (current, out of date, never run, from the check cache and the last-result index), a heavier
form's result standing in for a lighter one, and the commands' `--level` and `--on`.

The toy checks are `min_wall` with other forms (`HeavyWall`: heavy alone; `GradedWall`: fast, medium and heavy):
cheap, keyed and measured by aicad's own code, so the check cache keeps them."""
import json
from dataclasses import dataclass
from pathlib import Path

import pytest

from aicad import Assembly, Box, Length, Part, build, check, min_wall, mm
from aicad.actions import ACTIONS, run_level, validate
from aicad.cache import BuildCache
from aicad.check_index import ago, entry, index_path, read
from aicad.checks import CheckFilter, MinWall, declares
from aicad.cli import main
from aicad.client import WorkerError
from aicad.errors import AicadError
from aicad.levels import LEVELS, Level, above, form_at, forms, lowest, parse, sits_at


@dataclass(frozen=True)
class HeavyWall(MinWall):
    levels = ("heavy",)


@dataclass(frozen=True)
class GradedWall(MinWall):
    levels = ("fast", "medium", "heavy")


@dataclass(frozen=True)
class MediumWall(MinWall):
    levels = ("medium", "heavy")


@declares
def heavy_wall(t=None, *, name=None):
    return HeavyWall(t, name=name)


@declares
def graded_wall(t=None, *, name=None):
    return GradedWall(t, name=name)


# --- levels and forms ---------------------------------------------------------------------------------------------


def test_the_levels_are_ordered_and_parse_from_their_names():
    assert LEVELS == (Level.EDIT, Level.FAST, Level.MEDIUM, Level.HEAVY)
    assert Level.EDIT < Level.FAST < Level.MEDIUM < Level.HEAVY and Level.HEAVY >= "medium" and not Level.MEDIUM > "heavy"
    assert parse(" Heavy ") is Level.HEAVY and str(parse("fast")) == "fast" and json.dumps(Level.MEDIUM) == '"medium"'
    with pytest.raises(AicadError) as err:
        parse("slow")
    assert err.value.code == "bad-check-args" and "edit, fast, medium, heavy" in str(err.value)


def test_a_check_runs_at_its_heaviest_form_at_or_below_the_level():
    plain, heavy, graded, medium = MinWall(), HeavyWall(), GradedWall(), MediumWall()
    assert forms(plain) == (Level.FAST,) and forms(GradedWall) == LEVELS[1:]
    assert [form_at(plain, lv) for lv in LEVELS] == [Level.FAST] * 4  # fast alone: the same at every level
    assert [form_at(heavy, lv) for lv in LEVELS] == [None, None, None, Level.HEAVY]  # heavy alone: only at heavy
    assert [form_at(graded, lv) for lv in LEVELS] == [Level.FAST, *LEVELS[1:]]  # at edit, its fast form
    assert [form_at(medium, lv) for lv in LEVELS] == [None, None, Level.MEDIUM, Level.HEAVY]
    assert lowest(heavy) is Level.HEAVY and lowest(medium) is Level.MEDIUM and sits_at(medium) is Level.MEDIUM


def test_runs_at_moves_a_check_and_runs_its_heaviest_form_from_there_up():
    up, down = MinWall(runs_at="heavy"), GradedWall(runs_at="fast")
    assert [form_at(up, lv) for lv in LEVELS] == [None, None, None, Level.FAST]
    assert [form_at(down, lv) for lv in LEVELS] == [None] + [Level.HEAVY] * 3
    assert lowest(down) is Level.HEAVY and sits_at(up) is Level.HEAVY


def test_above_lists_the_forms_a_heavier_run_would_measure():
    assert above(GradedWall(), "fast", Level.FAST) == [(Level.MEDIUM, Level.MEDIUM), (Level.HEAVY, Level.HEAVY)]
    assert above(GradedWall(), "medium", Level.MEDIUM) == [(Level.HEAVY, Level.HEAVY)]
    assert above(HeavyWall(), "fast", None) == [(Level.HEAVY, Level.HEAVY)]
    assert above(MinWall(), "fast", Level.FAST) == [] and above(GradedWall(), "heavy", Level.HEAVY) == []
    assert above(GradedWall(runs_at="fast"), "fast", Level.HEAVY) == []


def test_build_order_and_the_analysis_kits_declarations_are_heavy_alone():
    from aicad.fab.declare import BuildOrder
    from aicad.kits.vibration import ModesAnalysis as Modes

    assert forms(BuildOrder) == (Level.HEAVY,) and forms(Modes) == (Level.HEAVY,) and Modes.analysis
    assert not hasattr(BuildOrder, "deferred")


def test_runs_at_is_set_by_the_declaring_function_and_is_part_of_the_declaration():
    assert min_wall(runs_at="heavy").runs_at == "heavy" and min_wall().runs_at is None
    assert min_wall(runs_at="heavy") != min_wall() and min_wall(runs_at="Heavy") == min_wall(runs_at="heavy")
    assert graded_wall(runs_at="fast").function == "graded_wall"


@pytest.mark.parametrize("value", ["slow", 3, ""])
def test_a_bad_runs_at_is_bad_check_args_outside_a_build(value):
    with pytest.raises(AicadError) as err:
        min_wall(runs_at=value)
    assert err.value.code == "bad-check-args" and "runs_at" in str(err.value)


class Refusing(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def checks(self):
        yield min_wall(runs_at="slow")
        yield check("after it", True)


def test_a_bad_runs_at_inside_checks_fails_that_check_alone():
    result = build(Refusing())
    assert [(c.name, c.status, c.code) for c in result.checks] == [
        ("min_wall", "fail", "bad-check-args"), ("after it", "pass", None)]


# --- a run at a level -------------------------------------------------------------------------------------------


class Leaf(Part):
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)

    def checks(self):
        yield min_wall(1 * mm)
        yield heavy_wall(1 * mm)
        yield graded_wall(1 * mm)


class Other(Part):
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)


class Pair(Assembly):
    a_size: Length = 10 * mm
    b_size: Length = 10 * mm

    def build(self):
        self.a = Leaf(size=self.a_size)
        self.b = Other(size=self.b_size).at(30 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield check("pair ok", True)


def _pair(**params) -> Pair:
    """A `Pair` made on this one line: the root's check keys hold the line that made it."""
    return Pair(**params)


def _thin() -> "Thin":
    return Thin()


def _rows(result) -> list:
    return [(c.path, c.name.split("(")[0], c.level) for c in result.checks]


def test_a_fast_run_measures_each_check_at_its_fast_form_and_leaves_heavy_alone_out():
    result = build(Pair())
    assert result.level == "fast" and result.ok
    assert sorted(_rows(result)) == sorted([("pair", "pair ok", "fast"), ("pair.a", "min_wall", "fast"),
                                           ("pair.a", "min_wall", "fast")])
    # the pair's default build_order, the heavy wall, the graded wall's medium and heavy forms
    assert [(a.level, a.form, a.path, a.name, a.state) for a in result.above] == [
        ("heavy", "heavy", "pair", "build_order", "never"), ("heavy", "heavy", "pair.a", "min_wall", "never"),
        ("medium", "medium", "pair.a", "min_wall", "never"), ("heavy", "heavy", "pair.a", "min_wall", "never")]
    assert str(result).splitlines()[0] == "ok — 3 checks passed at fast"


def test_a_medium_and_a_heavy_run_measure_the_heavier_forms():
    medium = build(Pair(), level="medium")
    assert sorted(c.level for c in medium.checks if c.path == "pair.a") == ["fast", "medium"]
    assert [(a.level, a.form) for a in medium.above] == [("heavy", "heavy")] * 3
    heavy = build(Pair(), level="heavy")
    assert sorted(c.level for c in heavy.checks if c.path == "pair.a") == ["fast", "heavy", "heavy"]
    assert [c.name for c in heavy.checks if c.path == "pair"] == ["pair ok", "build_order"]
    assert heavy.above == [] and heavy.level == "heavy"
    assert str(heavy).splitlines()[0] == "ok — 5 checks passed at heavy"


def test_a_measurer_is_told_the_form_through_its_call(monkeypatch):
    from aicad.kernel.measure import run as run_module

    seen = []
    real = run_module.MeasureCall

    def spy(*args, **kwargs):
        call = real(*args, **kwargs)
        seen.append(call.level)
        return call

    monkeypatch.setattr(run_module, "MeasureCall", spy)
    build(Pair(), level="medium")
    assert sorted(seen) == ["fast", "fast", "medium"]  # pair's check(), min_wall and the graded wall


def test_only_naming_a_heavier_check_runs_it_at_its_lightest_form():
    result = build(Pair(), only="min_wall")
    assert sorted(c.level for c in result.checks) == ["fast", "fast", "heavy"]
    assert result.partial is not None


def test_runs_at_on_a_declaration_moves_it_in_a_build():
    class Moved(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)

        def checks(self):
            yield min_wall(1 * mm, runs_at="heavy")
            yield graded_wall(1 * mm, runs_at="fast")

    fast = build(Moved())
    assert [c.level for c in fast.checks] == ["heavy"]  # the graded wall at its heaviest form, at fast
    assert [(a.level, a.form) for a in fast.above] == [("heavy", "fast")]  # the moved min_wall: at heavy
    assert sorted(c.level for c in build(Moved(), level="heavy").checks) == ["fast", "heavy"]


def test_runs_at_is_taken_by_every_declaring_function_the_same_way():
    """`runs_at=` reaches every function that declares checks through `@declares`, not only the core's: a bundle
    (`thread.clamp_checks`: each of its checks), `build_order`, an analysis kit's analysis and its check."""
    from aicad import build_order, kN, thread
    from aicad.core.units import Quantity
    from aicad.kits import thermal, vibration

    bundle = thread.clamp_checks(thread.trapezoidal("Tr16x4"), torque=Quantity(26.7, "torque"), rated=5 * kN,
                                 engaged=50 * mm, runs_at="heavy")
    assert bundle and {c.runs_at for c in bundle} == {"heavy"}
    assert thermal.network(ambient=20, runs_at="fast").runs_at == "fast"
    assert thermal.temps_ok(Leaf(), below=100, runs_at="fast").runs_at == "fast"
    assert vibration.modes(runs_at="medium").runs_at == "medium"
    with pytest.raises(AicadError):
        thermal.network(ambient=20, runs_at="slow")

    class Ordered(Pair):
        def checks(self):
            yield build_order(self, runs_at="fast")

    fast = build(Ordered())
    assert [(c.name, c.level) for c in fast.checks if c.name.startswith("build_order")] == [("build_order", "heavy")]
    assert not [a for a in fast.above if a.name == "build_order"]


# --- above the level: current, out of date, never run --------------------------------------------------------------


def _states(result) -> list:
    return [(a.level, a.path, a.name.split("(")[0], a.state, a.status) for a in result.above]


@pytest.fixture
def cache(tmp_path) -> BuildCache:
    return BuildCache(tmp_path / ".aicad" / "cache")


def test_the_three_states_on_a_toy_model(cache):
    never = build(_pair(), cache=cache)
    assert {s[3] for s in _states(never)} == {"never"}
    assert build(_pair(), cache=cache, level="heavy").ok
    current = build(_pair(), cache=cache)
    assert _states(current) == [("heavy", "pair", "build_order", "current", "pass"),
                                ("heavy", "pair.a", "min_wall", "current", "pass"),
                                ("medium", "pair.a", "min_wall", "current", "pass")]  # its heavy form stands in
    # the graded wall's heavy form resolves to the result its medium form already counted: listed once
    assert current.ok
    stale = build(_pair(a_size=12 * mm), cache=cache)  # an edit in pair.a's subtree, and so in pair's
    assert [s[3:] for s in _states(stale)] == [("stale", "pass"), ("stale", "pass"), ("never", None),
                                               ("stale", "pass")]  # the medium form never ran itself
    again = build(_pair(b_size=12 * mm), cache=cache)  # an edit outside pair.a: its keys unchanged
    assert [s[3] for s in _states(again)] == ["stale", "current", "current"]


def test_the_line_under_the_counts_names_what_a_heavier_level_would_check(cache):
    text = str(build(_pair(), cache=cache)).splitlines()
    assert text[1:3] == ["medium: 1 never run (min_wall); heavy: 3 never run (build_order, min_wall):",
                         "  aicad build --level heavy"]
    build(_pair(), cache=cache, level="medium")
    text = str(build(_pair(), cache=cache)).splitlines()
    assert text[1:3] == ["medium: 1 current (passed); heavy: 3 never run (build_order, min_wall):",
                         "  aicad build --level heavy"]
    build(_pair(), cache=cache, level="heavy")
    assert str(build(_pair(), cache=cache)).splitlines()[1:] == ["medium: 1 current (passed); heavy: 3 current (passed)"]
    stale = str(build(_pair(a_size=12 * mm), cache=cache)).splitlines()
    assert stale[1:3] == ["medium: 1 out of date (min_wall: last passed just now); heavy: 3 out of date (build_order, "
                          "min_wall: last passed just now):", "  aicad build --level heavy"]


class Thin(Part):
    size: Length = 10 * mm

    def build(self):
        self.body = Box(self.size, self.size, self.size)

    def checks(self):
        yield heavy_wall(50 * mm)  # fails: the walls are 10mm


def test_a_current_failure_above_the_level_fails_a_fast_build(cache):
    assert build(_thin(), cache=cache).ok  # never run at heavy: a fast pass
    heavy = build(_thin(), cache=cache, level="heavy")
    assert not heavy.ok
    fast = build(_thin(), cache=cache)
    assert not fast.ok and not fast.passed and fast.checks == []
    lines = str(fast).splitlines()
    assert lines[0] == "FAILED — 0 checks passed at fast, 1 failed at heavy"
    assert lines[1] == "heavy: 1 current (1 failed: min_wall)"
    assert "FAIL  min_wall [heavy]" in lines[2]
    reply = fast.to_dict()
    assert reply["ok"] is False and reply["level"] == "fast"
    assert reply["above"]["heavy"]["current"][0]["status"] == "fail"
    assert "message" in reply["above"]["heavy"]["current"][0]


class GradedThin(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def checks(self):
        yield graded_wall(50 * mm)  # fails at every form: the walls are 10mm


def _graded_thin() -> GradedThin:
    return GradedThin()


@pytest.mark.parametrize("level", ["fast", "medium"])
def test_a_graded_failure_at_heavy_is_counted_once_under_the_form_that_produced_it(cache, level):
    assert not build(_graded_thin(), cache=cache, level="heavy").ok
    lighter = build(_graded_thin(), cache=cache, level=level)  # its own form misses; the heavy result stands in
    assert not lighter.ok
    assert [(c.name.split("(")[0], c.level, c.status) for c in lighter.checks] == [("min_wall", "heavy", "fail")]
    assert lighter.above == []  # the forms above resolve to the same stored result: not counted again
    lines = str(lighter).splitlines()
    assert lines[0] == f"FAILED — 0 checks passed at {level}, 1 failed at heavy"
    fails = [line for line in lines if "  FAIL  " in line]
    assert len(fails) == 1 and "min_wall [heavy]" in fails[0]


def test_a_heavy_result_replays_for_a_fast_run_of_the_same_key(cache):
    build(_pair(), cache=cache, level="heavy")
    fast = build(_pair(b_size=11 * mm), cache=cache)  # misses the verdicts, replays pair.a's checks
    graded = [c for c in fast.checks if c.path == "pair.a" and c.level == "heavy"]
    assert len(graded) == 1  # the graded wall's heavy result stands in for its fast form, never measured
    assert any(label.startswith("pair.a: min_wall") for label in fast.check_cache["hits"])
    assert not any(label.startswith("pair.a") for label in fast.check_cache["misses"])


def test_the_index_records_each_form_measured_and_a_corrupt_one_is_ignored(cache):
    build(Pair(), cache=cache, level="heavy")
    path = index_path(cache)
    assert path == Path(cache.dir) / "checks-last.json"  # inside the cache's own directory
    index = read(path)
    (root,) = index
    assert root.endswith("test_levels.py:Pair")
    got = entry(index, root, "pair.a", "min_wall", "heavy")
    assert got is not None and got["status"] == "pass" and isinstance(got["key"], str)
    path.write_text("{not json")
    assert read(path) == {}
    result = build(_pair(a_size=12 * mm), cache=cache)
    assert result.ok and {a.state for a in result.above} == {"never"}
    assert read(path) != {}  # rewritten whole by the run


def test_the_index_is_beside_the_cache_and_survives_its_collector(cache):
    build(Pair(), cache=cache, level="heavy")
    path = index_path(cache)
    before = path.read_text()
    cache.collect(1)  # every entry of the store over its cap, collected
    assert path.read_text() == before


def test_a_cache_writes_its_index_inside_its_own_directory(tmp_path):
    """The index never lands beside the cache's directory (for `BuildCache(tmp_path)`, pytest's shared basetemp)."""
    inside = tmp_path / "store"
    build(Pair(), cache=BuildCache(inside), level="heavy")
    assert not any("check" in p.name for p in tmp_path.iterdir())
    assert (inside / "checks-last.json").is_file()


def test_a_failed_index_write_leaves_no_temp_file(tmp_path, monkeypatch):
    import os

    from aicad import check_index

    path = tmp_path / "checks-last.json"

    def refuse(src, dst):
        raise OSError("no")

    monkeypatch.setattr(os, "replace", refuse)
    check_index.write(path, "root", [("a", "min_wall", "heavy", "k", "pass", 1.0)])  # a courtesy: never raises
    assert list(tmp_path.iterdir()) == []


def test_a_memory_cache_keeps_no_index():
    assert index_path(BuildCache(None)) is None


def test_ago_reads_like_a_person():
    assert ago(1000.0, now=1030.0) == "just now"
    assert ago(1000.0, now=1000.0 + 5 * 60) == "5 min ago"
    assert ago(1000.0, now=1000.0 + 2 * 3600 + 5) == "2h ago"
    assert ago(1000.0, now=1000.0 + 3 * 86400) == "3 days ago"


def test_the_verdicts_are_cached_apart_for_each_level(cache):
    build(Pair(), cache=cache)
    heavy = build(Pair(), cache=cache, level="heavy")
    assert sorted(c.level for c in heavy.checks if c.path == "pair.a") == ["fast", "heavy", "heavy"]
    assert build(Pair(), cache=cache).level == "fast"


# --- --on ----------------------------------------------------------------------------------------------------------


def test_on_keeps_the_checks_declared_on_a_part_and_below():
    result = build(Pair(), on="a")
    assert {c.path for c in result.checks} == {"pair.a"} and result.partial is not None
    assert result.partial.filter.on == ("pair.a",)
    assert str(result).splitlines()[0] == "partial — 2 of 3 checks run (--on pair.a), 2 checks passed at fast"
    assert result.to_dict()["partial"]["on"] == ["pair.a"]
    assert {c.path for c in build(Pair(), on="pair").checks} == {"pair", "pair.a"}


class Row(Assembly):
    def build(self):
        self.leaves = Leaf().at_each([(0 * mm, 0 * mm), (30 * mm, 0 * mm)])
        self.other = Other().at(0 * mm, 40 * mm, 0 * mm)

    def checks(self):
        yield check("row ok", True)


def test_on_a_patterns_name_keeps_the_checks_of_all_its_instances():
    result = build(Row(), on="leaves")
    assert sorted({c.path for c in result.checks}) == ["row.leaves[0]", "row.leaves[1]"]
    assert result.partial.filter.on == ("row.leaves",)  # the pattern: each of its instances, and their parts below
    assert {c.path for c in build(Row(), on="row.leaves[1]").checks} == {"row.leaves[1]"}


def test_on_a_path_that_names_no_part_is_refused():
    result = build(Pair(), on="c")
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["unknown-path"] and result.checks == []
    assert "--on c names no part of pair" in result.diagnostics[0].message


def test_a_filter_with_on_keeps_a_check_by_its_path():
    chosen = CheckFilter.of(on="m.a")
    assert chosen.wants("x", None, "m.a") and chosen.wants("x", None, "m.a.b") and not chosen.wants("x", None, "m.ab")
    assert chosen.text() == "--on m.a"


# --- the commands ----------------------------------------------------------------------------------------------------

PART = """from aicad import Box, Part, check, min_wall, mm


class Kit(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield min_wall(1 * mm)
        yield min_wall(50 * mm, runs_at="heavy", name="thick")
"""


@pytest.fixture
def project(tmp_path, monkeypatch) -> Path:
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "kit.py").write_text(PART)
    monkeypatch.chdir(root)
    return root


def _run(capsys, *argv) -> tuple[int, str]:
    code = main(list(argv))
    return code, capsys.readouterr().out


def test_aicad_build_level_runs_the_heavier_checks(project, capsys):
    code, out = _run(capsys, "build", "parts/kit.py", "--no-skills")
    assert code == 0 and "ok — 1 check passed at edit" in out and "heavy: 1 never run (thick)" in out
    code, out = _run(capsys, "build", "parts/kit.py", "--no-skills", "--level", "heavy")
    assert code == 1 and "FAILED — 1 check passed at heavy, 1 failed" in out
    code, out = _run(capsys, "build", "parts/kit.py", "--no-skills")
    assert code == 1 and "heavy: 1 current (1 failed: thick)" in out  # the current failure fails the build
    reply = json.loads(_run(capsys, "build", "parts/kit.py", "--json")[1])
    assert reply["level"] == "edit" and reply["above"]["heavy"]["current"][0]["name"] == "thick"


def test_aicad_build_on_and_an_unknown_path(project, capsys):
    code, out = _run(capsys, "build", "parts/kit.py", "--no-skills", "--on", "kit")
    assert code == 3 and "partial — 1 of 1 check run (--on kit), 1 check passed at edit" in out
    code, out = _run(capsys, "build", "parts/kit.py", "--no-skills", "--on", "nope")
    assert code == 1 and "unknown-path" in out


def test_aicad_build_refuses_a_level_it_does_not_know(project, capsys):
    with pytest.raises(SystemExit):
        main(["build", "parts/kit.py", "--level", "slow"])


def test_aicad_test_level(project, capsys):
    code, out = _run(capsys, "test", "--level", "heavy")
    assert code == 1 and "parts/kit.py  FAILED — 1 check passed at heavy, 1 failed" in out
    code, out = _run(capsys, "test")
    assert "ok" not in out.splitlines()[-1]  # the current heavy failure fails it at fast too
    reply = json.loads(_run(capsys, "test", "--json")[1])
    assert reply["level"] == "fast"


def test_the_reads_run_their_checks_at_the_level_asked(project, capsys):
    reply = json.loads(_run(capsys, "measure", "parts/kit.py", "kit.volume", "--checks", "--level", "heavy",
                            "--json")[1])
    assert reply["build"]["level"] == "heavy" and reply["build"]["failed_checks"] == 1


@pytest.mark.parametrize("argv", [["inspect", "parts/kit.py"], ["measure", "parts/kit.py", "kit.volume"],
                                  ["query", "parts/kit.py", "faces(kit)"], ["render", "parts/kit.py", "--views", "iso"]])
def test_a_read_given_a_level_without_checks_is_refused(project, capsys, argv):
    code, out = _run(capsys, *argv, "--level", "heavy", "--json")
    reply = json.loads(out)
    assert code == 1 and reply["error"]["code"] == "bad-check-args", reply
    assert "--checks" in reply["error"]["message"]
    code, out = _run(capsys, *argv, "--level", "heavy", "--checks", "--json")
    assert json.loads(out).get("error") is None and json.loads(out)["build"]["level"] == "heavy"


def test_the_actions_take_a_level_and_on():
    action = ACTIONS["build"]
    params = validate("build", action, {"target": "x.py", "level": "medium", "on": ["a.b"]})
    assert params["level"] == "medium" and params["on"] == ["a.b"]
    assert validate("build", action, {"target": "x.py"})["level"] == "edit"
    with pytest.raises(WorkerError):
        validate("build", action, {"target": "x.py", "level": "slow"})
    assert run_level("export", {"format": "fab"}) == "heavy" and run_level("export", {"format": "stl"}) == "fast"
    assert run_level("build", {"level": "medium"}) == "medium"
    assert run_level("render", {"explode": 1.0, "checks": True}) == "fast"  # the build orders after, at heavy
    assert run_level("render", {"explode": 1.0, "checks": True, "level": "medium"}) == "medium"


def test_the_fab_pack_runs_heavy_and_refuses_a_heavy_failure_a_fast_build_passed(project, capsys):
    code, out = _run(capsys, "build", "parts/kit.py", "--no-skills")
    assert code == 0
    code, out = _run(capsys, "export", "parts/kit.py", "--format", "fab")
    assert code == 1 and "export refused" in out and "thick" in out


def test_the_pack_refuses_a_build_below_heavy():
    from aicad.kernel.fab_export import NOT_HEAVY, _refuse

    result = build(Pair())
    with pytest.raises(AicadError) as err:
        _refuse(result, None, False)
    assert err.value.code == "bad-export-args"
    assert str(err.value) == NOT_HEAVY.format(level="fast", unchecked="build_order, min_wall")


@pytest.fixture(scope="module")
def tools():
    pytest.importorskip("mcp")
    from aicad.client import WorkerClient
    from aicad.mcp_server import AicadTools

    client = WorkerClient(timeout=120)
    yield AicadTools(client)
    client.close()


def _call(tool, **params):
    import anyio

    return anyio.run(lambda: tool(**params))


def test_the_mcp_build_takes_level_and_on(tools, project):
    result = _call(tools.build, file="parts/kit.py", level="heavy", skills=False)
    reply = result.structured_content
    assert not result.is_error and reply["level"] == "heavy" and reply["build"]["level"] == "heavy"
    assert reply["build"]["failed_checks"] == 1
    result = _call(tools.build, file="parts/kit.py", on="kit", skills=False)
    assert result.structured_content["partial"]["on"] == ["kit"]
    result = _call(tools.build, file="parts/kit.py", on="nope")
    assert result.is_error and result.structured_content["diagnostics"][0]["code"] == "unknown-path"


def test_the_mcp_test_takes_level(tools, project):
    result = _call(tools.test, root=str(project), level="heavy")
    assert result.structured_content["level"] == "heavy" and result.structured_content["ok"] is False


def test_the_line_above_names_a_long_label_by_its_head():
    """A check's label on the line above a build's level is cut at its first `: ` and capped, so a sealed circuit's
    long label (`oil circuit: sealed, the strainer to every big end ...`) does not flood the line."""
    from aicad.diagnostics import NAME_SHOWN, _names

    assert _names(["oil circuit: sealed, the strainer to every big end", "turns(cycle)"]) == "oil circuit, turns(cycle)"
    long = "x" * 80
    assert len(_names([long])) == NAME_SHOWN and _names([long]).endswith("...")


# --- the line under a build names the project's task at that level -------------------------------------------------

LEVELLED = '''
from aicad import Box, Length, Part, min_wall, mm


class Kit(Part):
    wall: Length = 10 * mm

    def build(self):
        self.body = Box(20 * mm, 20 * mm, self.wall)

    def checks(self):
        yield min_wall(5 * mm, runs_at={level!r})


__main_part__ = Kit
'''


def _last_line(capsys, *argv) -> str:
    assert main([*argv, "--no-skills"]) == 0
    return capsys.readouterr().out.strip().splitlines()[-1]


@pytest.mark.parametrize("level, command", [("heavy", "aicad run verify --async"), ("medium", "aicad run check")])
def test_the_line_under_a_build_names_the_project_s_task_at_that_level(tmp_path, monkeypatch, capsys, level,
                                                                       command):
    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "project.toml").write_text("")
    (root / "parts" / "kit.py").write_text(LEVELLED.format(level=level))
    monkeypatch.chdir(root)
    assert _last_line(capsys, "build", "parts/kit.py") == f"  {command}"  # the built-in task of that level
    built = f"  aicad build --level {level}"
    assert _last_line(capsys, "build", "parts/kit.py:Kit") == built  # a class named: not what the task builds
    assert _last_line(capsys, "build", "parts/kit.py", "-o", "wall=11mm") == built  # nor a build of its own -o
    (root / "variant.py").write_text("from parts.kit import Kit\n\n__main_part__ = Kit\n")
    assert _last_line(capsys, "build", "variant.py") == built  # its root part's class is kit.py's: another file
    (root / "project.toml").write_text(f'[tasks.{"verify" if level == "heavy" else "check"}]\nskip = ["min"]\n')
    assert _last_line(capsys, "build", "parts/kit.py") == f"  aicad build --level {level}"  # changed: not that run
    (root / "project.toml").write_text('[tasks]\ntarget = "parts/other.py"\n')
    (root / "parts" / "other.py").write_text(LEVELLED.format(level=level))
    assert _last_line(capsys, "build", "parts/kit.py") == f"  aicad build --level {level}"  # it builds another file
    assert _last_line(capsys, "build", "parts/other.py") == f"  {command}"


def test_a_bad_tasks_table_never_breaks_the_line_under_a_build(tmp_path):
    from aicad.build_levels import AboveCheck
    from aicad.diagnostics import above_text
    from aicad.tasks import level_run

    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "kit.py").write_text("")
    source = "parts/kit.py"
    assert level_run("heavy", root, source) == "aicad run verify --async"  # no project.toml: the built-ins
    assert level_run("fast", root, source) is None and level_run("heavy", None, source) is None
    assert level_run("heavy", root, None) is None
    for bad in ("[tasks.verify]\nlevel = 'slow'\n", "not toml [", "tasks = 3\n", "[tasks.verify]\nlevel = 'medium'\n"):
        (root / "project.toml").write_text(bad)
        assert level_run("heavy", root, source) is None, bad
    above = [AboveCheck(level="heavy", form="heavy", path="kit", name="min_wall", state="never")]
    assert above_text(above, root, source).splitlines()[-1] == "  aicad build --level heavy"


def test_the_line_under_a_build_names_the_task_only_for_that_very_build(tmp_path):
    from aicad.tasks import level_run

    root = tmp_path / "proj"
    (root / "parts").mkdir(parents=True)
    (root / "parts" / "kit.py").write_text("")
    (root / "variant.py").write_text("")
    verify = "aicad run verify --async"
    assert level_run("heavy", root, "parts/kit.py") == verify
    assert level_run("heavy", root, "parts/kit.py:Other") is None  # another class of the file: not what verify builds
    assert level_run("heavy", root, "variant.py") is None  # another file, whatever part it names
    assert level_run("heavy", root, "parts/kit.py", {"wall": "2mm"}) is None  # the build's own -o
    (root / "project.toml").write_text('[tasks]\ntarget = "parts/kit.py:Frame"\n')
    assert level_run("heavy", root, "parts/kit.py") is None and level_run("heavy", root, "parts/kit.py:Kit") is None
    assert level_run("heavy", root, "parts/kit.py:Frame") == verify
    for table in ('[tasks.verify]\noverrides = {wall = "2mm"}\n', "[tasks.verify]\nfail_fast = true\n",
                  '[tasks.verify]\ndepends = ["build"]\n', '[tasks.verify]\nexport = "fab"\n',
                  '[tasks]\noverrides = {wall = "2mm"}\n'):
        (root / "project.toml").write_text(table)
        assert level_run("heavy", root, "parts/kit.py") is None, table
