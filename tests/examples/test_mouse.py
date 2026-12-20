"""The freeform mouse example (`examples/mouse`): it builds, every check passing, its only warnings the moulding lints'
true findings (the solid posts' sink, the wheel's straight axle pin, the screws' straight pins and deep pilots); the
top shell is one hollow skin through its curve network (freeform round two), its rim on the floor, and runs through
its profiles; its size is the one the docstring gives (118 x 63 x 39mm)."""
import shutil
from pathlib import Path

import pytest
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib

from aicad import build_file
from tests.examples.golden import golden_test

MOUSE = Path(__file__).parents[2] / "examples" / "mouse"
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__")

pytestmark = pytest.mark.slow


@pytest.fixture(scope="module")
def result(tmp_path_factory):
    root = Path(shutil.copytree(MOUSE, tmp_path_factory.mktemp("m") / "mouse", ignore=IGNORE))
    return build_file("parts/mouse.py", root=root)


def test_it_builds_clean(result):
    assert result.built is not None
    bad = [c for c in result.checks if not c.passed]
    assert not bad, [c.message for c in bad]
    loud = [d for d in result.diagnostics if d.level in ("error", "warning")]
    assert {d.code for d in loud} == {"mould-sink", "mould-core-pin"}, [(d.code, d.message[:200]) for d in loud]
    assert len(result.checks) == 7  # hardware spec §5: the bosses' pilot wall, the floor under the screw heads


def test_its_mouldings_read_only_the_posts_sink_the_straight_pins_and_the_bosses_note(result):
    """The posts' sink and the wheel's straight axle pin (mould tooling); the base's screws (hardware spec §5) add
    their pilots' core pins, 4 x their 2mm deep and straight (one finding per pilot, each its own subject), the base's straight clearance and counterbore pins, and
    the bosses' sink note."""
    found = sorted((d.code, d.message.split(":")[0]) for d in result.diagnostics if d.code.startswith("mould-"))
    assert found == [("mould-boss-sink", "mouse.shell.pilots (2 of its 2 bosses)"),
                     ("mould-core-pin", "mouse.base.screws.seat and mouse.base.screws.wall (4 holes)"),
                     ("mould-core-pin", "mouse.shell.pilots[0].wall"), ("mould-core-pin", "mouse.shell.pilots[1].wall"),
                     ("mould-core-pin", "mouse.wheel.axle.wall"), ("mould-sink", "mouse.shell.post_l.side"),
                     ("mould-sink", "mouse.shell.post_r.side")], found
    [sink] = [d for d in result.diagnostics if d.code == "mould-boss-sink"]  # a note: the bosses may sink the top
    assert sink.level == "info" and "1.8mm wall" in sink.message
    assert not [d for d in result.diagnostics if d.code == "shell-smooth-offset"]  # a skin's own wall, no offset


def test_the_shell_is_the_size_given_and_its_rim_sits_on_the_floor(result):
    shell = result.built.children["shell"]
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shell.local_body.shape, box, False, False)
    x0, y0, z0 = box.CornerMin().X(), box.CornerMin().Y(), box.CornerMin().Z()
    x1, y1, z1 = box.CornerMax().X(), box.CornerMax().Y(), box.CornerMax().Z()
    assert z0 == pytest.approx(0.0, abs=1e-3)  # the smooth offset's rim cut to the floor's plane
    assert x1 == pytest.approx(118.0, abs=0.5)  # the tail's foot (the nose's foot is cut away under the buttons)
    assert y1 - y0 == pytest.approx(63.0, abs=0.5)
    assert z1 == pytest.approx(39.0, abs=0.5)


def test_the_posts_sit_over_the_plungers(result):
    gaps = [c for c in result.checks if c.name.startswith("gap(")]
    assert len(gaps) == 2 and all("0.3mm" in c.message for c in gaps)


def test_the_base_is_screwed_to_the_shells_bosses(result):
    """Hardware spec §5: two PT K25 screws up through the base's counterbores into pilots in the shell's bosses,
    sized by EJOT's ABS row; the fab pack finds and sizes them (PT K25x7: a 1.2mm floor and 5.8mm engaged)."""
    from aicad.kernel.fab_bom import bom_rows

    walls = [c for c in result.checks if "pilot wall" in c.name or "under seat" in c.name]
    assert len(walls) == 2 and all(c.passed for c in walls), [c.message for c in walls]
    rows, _ = bom_rows(result, result.profile)
    [screws] = [r for r in rows if r.designation.startswith("PT K25")]
    assert screws.designation == "PT K25x7 (EJOT WN 1452 pan head)" and screws.qty == 2
    assert "grip 1.2 + engagement 5.8" in screws.source


def test_the_shell_runs_through_its_profiles_with_no_seam(result):
    """The skin's outside is one face (no fillet, no seam between pieces), and every profile point the cuts left
    standing lies on the shell (0.05mm: the network's crossing tolerance)."""

    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    shell = result.built.children["shell"]
    assert len(shell.faces(shell.part.body.side)) == 1
    from tests.helpers import example_lib

    with example_lib(MOUSE / "parts"):
        import mouse
    near = 0
    for profile in mouse.profiles():
        for p in profile:
            x, y, z = (c.value for c in p)
            if z < 2 or abs(y) < 1 and x < 66:  # under the relief, or in the middle slit (it runs out the nose)
                continue
            d = BRepExtrema_DistShapeShape(shell.local_body.shape, BRepBuilderAPI_MakeVertex(gp_Pnt(x, y, z)).Vertex())
            assert d.Value() < 0.05, (x, y, z, d.Value())
            near += 1
    assert near >= 12


# the example's golden (tests/examples/golden.py)
test_unchanged = golden_test("mouse/parts/mouse.py")
