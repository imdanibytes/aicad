"""The cast-iron vise example (`examples/vise`): it builds clean, every check passing and every warning allowed with
its reason; its cast parts read no casting lint (drafted, filleted, machined where marked); the moving jaw slides its
whole range. The fab pack's castings and build order are `aicad export --format fab`'s (not run here: minutes)."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file

VISE = Path(__file__).parent.parent / "examples" / "vise"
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
