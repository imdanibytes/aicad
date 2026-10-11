"""The probe's plotter (E1 Task 7, spec §9.2): holds on its X belt loop fails "folds", naming the base's tiles and
its seam; with the X rods bearing on both towers (and the motor bridge on foot blocks, not tabs) it passes. The
fixture is the G2b after-probe's model with one class flag (`tests/fixtures/plotter_probe`)."""
from pathlib import Path

import pytest

from aicad.project import build_file

ROOT = Path(__file__).parents[1] / "fixtures" / "plotter_probe"


def _holds(cls):
    result = build_file(f"{ROOT / 'parts' / 'frames.py'}:{cls}", root=str(ROOT))
    [c] = [c for c in result.checks if c.name.startswith("holds")]
    return c


@pytest.fixture(scope="module")
def as_built():
    return _holds("HoldsX")


def test_the_probes_base_folds_under_its_x_belt(as_built):
    c = as_built
    assert not c.passed and c.message.startswith("folds under xbelt's tension")
    assert "tile_c" in c.message and "the joint tile_c–arm_r (3 M3)" in c.message
    assert "a lap: the couple across this seam" in c.message  # the half-lap seams, judged
    assert "bends across its layers" in c.message  # the motor bridge's 6mm tabs
    assert c.measured.value > 50  # the wraps close tens of mm in linear theory: far outside it


def test_with_the_rods_bearing_on_both_towers_it_holds():
    c = _holds("HoldsStrut")
    assert c.passed and c.warns == "printed-near-heat", c.message
    assert "xbelt's tension closes its wraps" in c.message and c.measured.value < 0.5
