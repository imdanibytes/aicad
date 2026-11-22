"""The car engine example (`examples/engine`), build step 1: the bottom end. It builds with every check passing; its
displacement, read from the bores and the four solved strokes, is the class's 1,587cc within 0.5%; the crowns stand
at the deck at TDC; the cycle sweeps clear over 720deg; the mains, big ends, end float, fits, rods, gudgeon pins and
cap bolts pass."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

ENGINE = Path(__file__).parent.parent / "examples" / "engine"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(ENGINE, tmp_path_factory.mktemp("e") / "engine", ignore=IGNORE))
    return build_file("parts/engine.py", root=root)


def _named(result, name):
    [found] = [c for c in result.checks if c.name == name]
    return found


def test_it_builds_with_every_check_passing(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [(c.name, c.message) for c in bad]
    errors = [d for d in result.diagnostics if d.level == "error" and d.suppressed_reason is None]
    assert not errors, [(d.code, d.message[:200]) for d in errors]


def test_its_displacement_is_measured_within_half_a_percent(result):
    displacement = _named(result, "displacement")
    assert displacement.passed
    cc = float(displacement.measured.removesuffix("cc"))
    assert abs(cc - 1587.0) / 1587.0 <= 0.005
    assert _named(result, "stroke").passed and _named(result, "deck height stack").passed


def test_the_crowns_stand_at_the_deck_at_tdc(result):
    for n in (1, 4):
        assert _named(result, f"piston {n}'s crown at TDC under the deck").passed


def test_the_cycle_sweeps_clear(result):
    sweep = next(c for c in result.checks if c.name.startswith("turns(cycle"))
    assert sweep.passed, sweep.message
    assert "720deg" in sweep.message


def test_the_bearings_and_strength_checks(result):
    names = {c.name for c in result.checks}
    for n in range(1, 6):
        assert any(name.startswith(f"main {n}") for name in names)
    for n in range(1, 5):
        assert any(name.startswith(f"big end {n}") for name in names)
    for name in ("crank end float", "rod buckling at peak pressure", "gudgeon pin bending at peak pressure",
                 "gudgeon pin shear at peak pressure", "main cap bolts' clamp against the peak main load"):
        assert _named(result, name).passed
