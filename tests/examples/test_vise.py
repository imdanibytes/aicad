"""The cast-iron vise example (`examples/vise`): it builds clean, every check passing and every warning allowed with
its reason; its cast parts read no casting lint (drafted, filleted, machined where marked); the moving jaw slides its
whole range. The fab pack's castings and build order are `aicad export --format fab`'s (not run here: minutes)."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from tests.examples.golden import golden_test

VISE = Path(__file__).parents[2] / "examples" / "vise"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(VISE, tmp_path_factory.mktemp("v") / "vise", ignore=IGNORE))
    return build_file("parts/vise.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert not loud, [(d.code, d.message[:200]) for d in loud]


def test_its_castings_read_no_casting_lint(result):
    assert not [d for d in result.diagnostics if d.code.startswith("cast-")]
    processes = {n.part.path: n.part.process for n in result.built.children.values()}
    assert processes["vise.body"] is None and processes["vise.jaw"] is None  # the project's: cast


def test_the_jaw_slides_its_range(result):
    [turns] = [c for c in result.checks if c.name.startswith("turns")]
    assert turns.passed, turns.message


def test_the_screw_mates_its_nut_by_class(result):
    """The machined Tr16x4 pair: checked by its class (7e/7H), with no overlap left to allow."""
    [mate] = [c for c in result.checks if c.name.startswith("threads_mate")]
    assert mate.passed and "by class 7e/7H" in mate.message, mate.message
    assert not [d for d in result.diagnostics if d.code == "parts-overlap"]


def test_the_turned_parts_read_their_bar(result):
    bars = {d.path: d.expected for d in result.diagnostics if d.code == "turn-stock"}
    assert bars == {"vise.screw": "Ø32mm bar", "vise.collar": "Ø30mm bar", "vise.bar": "Ø14mm bar",
                    "vise.knob_a": "Ø22mm bar", "vise.knob_b": "Ø22mm bar"}, bars
    found = {d.code for d in result.diagnostics if d.path in bars}
    assert not found & {"cnc-undercut", "cnc-inside-corner", "cnc-stock"}, found


def test_its_screw_and_jaws_hold_the_clamping_force(result):
    """The vise's finding 8: thread.clamp_checks at 300N on a knob (26.7N·m, the rated 5kN) and at the peak, 600N
    (53.4N·m, 15.7kN): the root, the threads' shear, the buckling, and the jaws' bending (a cantilever estimate)."""
    found = {c.name: c for c in result.checks if c.name.startswith(("screw Tr16x4", "fixed jaw", "moving jaw"))}
    assert sorted(found) == sorted([
        "screw Tr16x4: clamping force at 26.7N·m", "screw Tr16x4: root section at 53.4N·m",
        "screw Tr16x4: thread shear over 47.79mm", "screw Tr16x4: buckling over 109mm",
        "fixed jaw bending at 53.4N·m (a cantilever estimate)", "moving jaw bending at 53.4N·m (a cantilever estimate)"])
    assert all(c.passed for c in found.values()), [c.message for c in found.values() if not c.passed]
    force = found["screw Tr16x4: clamping force at 26.7N·m"]
    assert 7.8 < float(force.measured.value) / 1000 < 7.9 and "rated 5kN" in force.message
    assert 215 < float(found["screw Tr16x4: root section at 53.4N·m"].measured.value) < 225  # at d3 11.5mm


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("vise/parts/vise.py")
