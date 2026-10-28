"""The flexure gripper example (`examples/gripper`): it builds with every check passing at rest, fully open and
fully closed; its one-piece fingers are one solid of eight leaves; the flex checks read the docstring's numbers (the
jaws 36mm apart open, 28 at rest, 19.3 closed; 20 and 30mm objects gripped, the servo stalling on them); and the
servo, horn and pin clear the print in every pose."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.faces import solids_of

GRIPPER = Path(__file__).parent.parent / "examples" / "gripper"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    return Path(shutil.copytree(GRIPPER, tmp_path_factory.mktemp("g") / "gripper", ignore=IGNORE))


@pytest.fixture(scope="module")
def result(root):
    return build_file("parts/gripper.py", root=root)


def test_it_builds_with_every_check_passing(result):
    assert result.built is not None
    assert not [d for d in result.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
    assert all(c.passed and c.warns is None for c in result.checks), [c.message for c in result.checks
                                                                       if not c.passed or c.warns]
    names = {c.name for c in result.checks}
    assert {f"flex {k}" for k in ("stress", "fatigue", "buckling", "print", "clearance", "drive")} <= names
    assert sum(n.startswith("no_interference") for n in names) == 6


def test_the_fingers_are_one_solid_of_eight_leaves(result):
    fingers = result.built.children["fingers"]
    assert len(solids_of(fingers.body.shape)) == 1
    from aicad.kits import flex

    assert len(flex.design_of(fingers.part).leaves) == 8


def test_the_drive_check_reads_the_docstrings_numbers(result):
    drive = next(c for c in result.checks if c.name == "flex drive")
    assert "the jaws 36mm apart at -2.4mm, 28mm at rest, 19.3mm at +2.4mm" in drive.message, drive.message
    assert "a 20mm object met at" in drive.message and "a 30mm object met at" in drive.message
    assert drive.message.count("the drive stalling") == 2


@pytest.mark.parametrize("travel", ["-2.4mm", "2.4mm"])
def test_it_passes_fully_open_and_fully_closed(root, travel):
    posed = build_file("parts/gripper.py", root=root, overrides={"travel": travel})
    assert posed.built is not None
    assert all(c.passed for c in posed.checks), [c.message for c in posed.checks if not c.passed]
    assert not [d for d in posed.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]
