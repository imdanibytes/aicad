"""examples/plotter_axis (G2b spec §6): one belt axis that passes belt_ok, drives, sag, lifts and turns."""
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "examples" / "plotter_axis"


@pytest.fixture(scope="module")
def result():
    return build_file("parts/axis.py", root=ROOT)


def test_it_builds_clean(result):
    assert result.ok, [d.message for d in result.diagnostics if d.level == "error"]
    assert not [d for d in result.diagnostics if d.level == "warning" and d.suppressed_reason is None], [
        d.message for d in result.diagnostics]


@pytest.mark.parametrize("prefix", ["belt_ok(", "drives(", "sag(", "lifts(", "turns(", "screw_fits(", "reach("])
def test_it_passes_each_kind_of_check(result, prefix):
    checks = [c for c in result.checks if c.name.startswith(prefix)]
    assert checks and all(c.status == "pass" for c in checks), [c.message for c in checks]
