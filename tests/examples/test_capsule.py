"""The crew capsule example (`examples/capsule`): every engineering check passes but the two that compare it with the
class's public figures, and those two fail by the margins recorded here (a mismatch stays a mismatch: its mass at
launch and its pressurised volume are its own, not CST-100's); no warning is left unexplained. The capsule's pressure
shell, seals, helium bottles, entry, landing and abort read the figures in its docstring."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

CAPSULE = Path(__file__).parents[2] / "examples" / "capsule"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")
AGAINST_THE_CLASS = {"mass at launch", "pressurised volume"}


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(CAPSULE, tmp_path_factory.mktemp("c") / "capsule", ignore=IGNORE))
    return build_file("parts/capsule.py", root=root)


def _named(result, name):
    [check] = [c for c in result.checks if c.name == name]
    return check


def test_it_builds_with_only_the_comparisons_failing(result):
    assert result.built is not None
    bad = {c.name for c in result.checks if not c.passed}
    assert bad == AGAINST_THE_CLASS
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 47


def test_the_comparisons_with_the_class_miss_as_recorded(result):
    assert _named(result, "mass at launch").measured.startswith("9264kg (4833kg drawn, 2150kg not drawn")
    assert _named(result, "pressurised volume").measured == "13.9m³"


def test_the_pressure_shell_and_its_seals(result):
    assert _named(result, "pressure shell: the cone's hoop stress at 2 x MDP").measured == "79MPa"
    assert _named(result, "forward bulkhead at 2 x MDP").measured == "152MPa"
    assert _named(result, "girth bolts: 96 M10 12.9 at 2 x MDP").measured == "20.1kN a bolt"
    assert _named(result, "the hatch seats with the pressure").passed
    assert _named(result, "face gland 14.2 x 2.62 (internal): extrusion gap").passed  # on its back-up ring


def test_the_helium_bottles_by_the_composite_kit(result):
    assert _named(result, "helium bottle: burst").measured == "1024bar"  # of 930bar asked
    assert "Ti-6Al-4V fatigue" in _named(result, "helium bottle: liner fatigue").message
    assert _named(result, "helium: the bottles empty the tanks").measured.startswith("11.3kg")


def test_flight_from_the_models_mass(result):
    assert _named(result, "delta-v").measured == "804m/s at Isp 290s"
    assert _named(result, "abort: thrust to weight on the pad").measured == "7.6"
    assert _named(result, "entry: peak deceleration").measured == "4.4g"
    assert _named(result, "entry: ablator thickness").measured.startswith("55mm (needs 49.9mm")
    assert _named(result, "landing on 2 mains").measured.startswith("7.8m/s")
    assert _named(result, "crew module: centre of mass height").measured.startswith("z 1297mm (0.29 D)")


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("capsule/parts/capsule.py", "capsule/parts/flight.py")
