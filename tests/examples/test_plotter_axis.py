"""examples/plotter_axis (G2b spec §6): one belt axis that passes belt_ok, drives, sag, lifts and turns."""
from pathlib import Path

import pytest

from aicad.project import build_file
from tests.examples.golden import golden_test

ROOT = Path(__file__).parents[2] / "examples" / "plotter_axis"


@pytest.fixture(scope="module")
def result():
    return build_file("parts/axis.py", root=ROOT)


def test_it_builds_clean(result):
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]


@pytest.mark.parametrize("prefix", ["belt_ok(", "drives(", "sag(", "lifts(", "turns(", "screw_fits(", "reach(",
                                    "holds("])
def test_it_passes_each_kind_of_check(result, prefix):
    checks = [c for c in result.checks if c.name.startswith(prefix)]
    assert checks and all(c.status == "pass" for c in checks), [c.message for c in checks]


def test_its_verdicts_can_be_cached(result):
    """G2b final fixes (P-perf): every value of its checks has an exact stored form, so an unchanged rebuild
    replays them instead of checking again (`aicad.verdicts`)."""
    from aicad.verdicts import dump

    assert dump(result.diagnostics, result.checks, True, [[] for _ in result.diagnostics], []) is not None


def test_no_reading_prints_minus_zero(result):
    """G2b final fixes (review N2): the follower's travel printed "horn at 0deg: -0mm" (a float's -1e-12)."""
    assert not [c.message for c in result.checks if "-0mm" in c.message]


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("plotter_axis/parts/axis.py")
