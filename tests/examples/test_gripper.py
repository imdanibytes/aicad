"""The flexure gripper example (`examples/gripper`): it builds with every check passing at rest, fully open and
fully closed; its one-piece fingers are one solid of eight leaves; the flex checks read the docstring's numbers (the
jaws 36.1mm apart open at +14deg, 28 at rest, 19.2 closed at -14deg; 20 and 30mm objects gripped, the servo's crank
stalling on them at half its stall torque; the guide pins' side force and the slot ends' stops open); and the servo,
horn and pins clear the print in every pose."""
import shutil
from pathlib import Path

import pytest

from aicad import build_file
from aicad.kernel.faces import solids_of
from tests.examples.golden import golden_test

GRIPPER = Path(__file__).parents[2] / "examples" / "gripper"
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
    assert sum(n.startswith("no_interference") for n in names) == 12


def test_the_fingers_are_one_solid_of_eight_leaves(result):
    fingers = result.built.children["fingers"]
    assert len(solids_of(fingers.body.shape)) == 1
    from aicad.kits import flex

    assert len(flex.design_of(fingers.part).leaves) == 8


def test_the_drive_check_reads_the_docstrings_numbers(result):
    drive = next(c for c in result.checks if c.name == "flex drive")
    assert "the jaws 19.2mm apart at -14deg, 28mm at rest, 36.1mm at +14deg" in drive.message, drive.message
    assert "a 20mm object met at" in drive.message and "a 30mm object met at" in drive.message
    assert drive.message.count("the crank stalling") == 2  # at half the MG90S's stall torque, from the solve
    assert drive.message.count("shuttle's guide at") == 2 and "N sideways" in drive.message
    assert "stop slot_closing stays open (0.581mm" in drive.message
    assert drive.expected.startswith("<= 0.0885N·m")


@pytest.mark.parametrize("turn", ["-14deg", "14deg"])
def test_it_passes_fully_open_and_fully_closed(root, turn):
    posed = build_file("parts/gripper.py", root=root, overrides={"turn": turn})
    assert posed.built is not None
    assert all(c.passed for c in posed.checks), [c.message for c in posed.checks if not c.passed]
    assert not [d for d in posed.diagnostics if d.level in ("error", "warning") and d.suppressed_reason is None]


def test_its_probes_read_the_flex_checks_numbers(root):
    """Simulation mode: the fingers' probes at a pose are the flex checks' own numbers there (guide0_r's stress fully
    open is `flex stress`'s 5.93MPa, the jaws 36.1mm apart), the crank's torque comes out of the solve and stays under
    half the servo's stall, and the guide pins and the open stops read their forces."""
    from aicad.sim import read_probes
    from aicad.sim.sweep import parse_range, run

    out = run("parts/gripper.py", root, parse_range("turn=-14deg,0deg,14deg"))
    by = {s.name: s for s in out["series"]}
    assert not [st.errors for st in out["steps"] if st.errors]
    assert by["guide0_r stress"].unit == "MPa" and by["guide0_r stress"].values[2] == pytest.approx(5.93, abs=0.01)
    assert by["jaw gap"].values == pytest.approx([19.2, 28.0, 36.1], abs=0.05)
    assert by["guide0_r stress"].values[1] == 0 and by["crank torque"].values[1] == 0
    assert by["crank torque"].unit == "N·m" and by["crank torque"].values[0] < 0 < by["crank torque"].values[2]
    assert by["hinge_in_r strain"].unit == "%" and 0 < by["hinge_in_r strain"].values[0] < 1
    assert all(t < by["half the MG90S's stall torque"].values[0] for t in by["servo torque"].values)
    assert by["slot_closing force"].values == [0, 0, 0] and by["shuttle guide force"].unit == "N"
    posed = build_file("parts/gripper.py", root=root, overrides={"turn": "-14deg"}, checks=False)
    probes, errors = read_probes(posed.built, posed.profile)
    assert not errors and {p.path for p in probes} == {"gripper", "gripper.fingers"}


def test_its_pin_and_screws_are_bought_sourced_and_sized(result):
    """Hardware spec §3: the pin is an ISO 8734 dowel pressed into the horn's reamed H7 hole; the bracket's M3 screws
    come up through the base and the servo's M2 screws down through its flipped tabs, each found and sized by rule C."""
    from aicad.kernel.connections import Graph
    from aicad.kernel.fab_bom import bom_build

    bom = bom_build(result, result.profile)
    rows = {r.designation: r for r in bom.rows}
    pin = rows["ISO 8734 2 m6 x 12, type A, hardened steel"]
    assert pin.kind == "bought" and "ISO-8734-1997" in pin.source
    assert rows["ISO 4762 M3x16"].qty == 2 and rows["ISO 4762 M3x16"].used_on == "fingers–bracket x 2"
    assert rows["ISO 4762 M2x8"].qty == 2 and rows["ISO 4762 M2x8"].used_on == "servo–bracket x 2"
    assert not [g for g in bom.gaps if "pin" in g.where or "no source" in g.what], bom.gaps
    assert not bom.diagnostics, [d.message for d in bom.diagnostics]
    assert Graph(result.built).link("horn", "pin").touch is not None  # pressed into the horn's arm
    horn = result.built.children["horn"].part
    assert horn.pin_hole.spec.resolve("none").fit_class == "H7"


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("gripper/parts/gripper.py")
