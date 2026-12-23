"""A run's stages (`kernel.measure.run._spread`): a heavy build measures its cheap checks first, and an analysis is held,
unsolved and not a pass, until they pass."""
import pytest

from aicad import Assembly, Box, Part, W, build, build_file, gap, mm
from aicad.cache import BuildCache
from aicad.checks import Gap
from aicad.kernel.measure import run
from aicad.kits import growth, thermal

HEAVY = ["thermal.network", "growth.free", "build_order"]


class Bar(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(200 * mm, 20 * mm, 10 * mm)
        self.port("left", self.body.left)
        self.port("right", self.body.right)


class Rig(Assembly):
    def __init__(self, apart=5 * mm, **params):
        super().__init__(**params)
        self.apart = apart

    def build(self):
        self.a = Bar()
        self.b = Bar().at(200 * mm + self.apart, 0 * mm, 0 * mm)

    def checks(self):
        yield growth.free(anchor=self.a.left)
        yield thermal.source(self.a, 8 * W)
        yield thermal.network(ambient=25)
        yield gap(self.a.right, self.b.left, at_least=5 * mm)


@pytest.fixture
def solved(monkeypatch):
    """The analyses solved, in order."""
    seen = []
    solve = run.solve

    def noted(node, decl, *args):
        seen.append(decl.default_name())
        return solve(node, decl, *args)

    monkeypatch.setattr(run, "solve", noted)
    return seen


def test_a_failed_quick_check_holds_the_analyses_unsolved(solved):
    result = build(Rig(apart=1 * mm), level="heavy")
    assert [c.name for c in result.checks] == ["gap(a.right, b.left)"] and not result.ok
    assert solved == []
    assert sorted(a.name for a in result.above) == sorted(HEAVY)
    assert {a.held for a in result.above} == {"rig: gap(a.right, b.left)"}
    assert "heavy: 3 held until rig: gap(a.right, b.left) passes (" in str(result)
    assert all(row["held"] for row in result.to_dict()["above"]["heavy"]["never"])


def test_fail_fast_stops_before_an_analysis_is_solved(solved):
    result = build(Rig(apart=1 * mm), level="heavy", fail_fast=True)
    assert solved == [] and result.partial.stopped == "rig: gap(a.right, b.left)" and result.partial.of == 4


def test_once_it_passes_they_run_and_every_check_is_in_its_declared_place(solved):
    result = build(Rig(), level="heavy")
    assert [c.name for c in result.checks] == ["growth.free", "thermal.network", "gap(a.right, b.left)", "build_order"]
    assert result.ok and not result.above and set(solved) == {"thermal.network", "growth.free"}


def test_a_held_check_runs_when_it_is_named(solved):
    result = build(Rig(apart=1 * mm), level="heavy", only="thermal")
    assert [c.name for c in result.checks] == ["thermal.network"] and result.partial is not None


def test_a_partial_build_counts_what_it_held():
    result = build(Rig(apart=1 * mm), level="heavy", skip="build_order")
    assert (result.partial.run, result.partial.of) == (1, 4)


def test_a_check_that_reads_what_an_analysis_solves_waits_with_it(monkeypatch, solved):
    """Measured in the first stage, it would read the fallback in place of the solved value."""
    monkeypatch.setattr(Gap, "facet_reads", lambda self: (("temperature", None),))
    result = build(Rig(apart=1 * mm), level="heavy")
    assert "thermal.network" in solved and "gap(a.right, b.left)" in [c.name for c in result.checks]


def test_a_replayed_build_still_says_what_is_held(tmp_path):
    source = open(__file__, encoding="utf-8").read()
    rig = source[source.index("class Bar"):source.index("@pytest.fixture")].replace("apart=5 * mm", "apart=1 * mm")
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "rig.py").write_text("from aicad import Assembly, Box, Part, W, gap, mm\n"
                                     f"from aicad.kits import growth, thermal\n\n\n{rig}")
    first, again = (build_file("rig.py:Rig", root=tmp_path, level="heavy", cache=BuildCache(tmp_path / "cache")) for _ in range(2))
    assert again.replayed and {a.name: a.held for a in again.above} == {a.name: a.held for a in first.above}
    assert sorted(a.name for a in again.above) == sorted(HEAVY)


def test_checks_named_together_do_not_hold_each_other(solved):
    result = build(Rig(apart=1 * mm), level="heavy", only="gap,thermal")
    assert {c.name: c.passed for c in result.checks} == {"gap(a.right, b.left)": False, "thermal.network": True}
    assert solved == ["thermal.network"] and not [a for a in result.above if a.held]


def test_a_replayed_failure_stops_fail_fast_before_a_held_check_is_measured_at_its_lighter_form(tmp_path):
    (tmp_path / "project.toml").write_text("")
    (tmp_path / "bar.py").write_text("""from dataclasses import dataclass

from aicad import Box, Part, min_wall, mm
from aicad.checks import MinWall


@dataclass(frozen=True)
class Graded(MinWall):
    levels = ("fast", "heavy")


class Bar(Part):
    def build(self):
        self.body = Box(200 * mm, 20 * mm, 10 * mm)

    def checks(self):
        yield min_wall(50 * mm, name="first")
        yield Graded(5 * mm, name="second")
""")
    for level in ("fast", "heavy"):  # the heavy run replays the fast one's failure
        result = build_file("bar.py:Bar", root=tmp_path, level=level, fail_fast=True, cache=BuildCache(tmp_path / "cache"))
        assert [(c.name, c.status) for c in result.checks] == [("first", "fail")]
        assert result.partial.stopped == "bar: first" and result.partial.of == 2
