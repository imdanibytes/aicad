"""Discovery (G2b Task 10, spec §6, §9.3): aicad help belts and its MCP resource; a stroke that fails where its parts
are built suggests rides=."""
import pytest

from aicad import build, deg
from aicad.cli import main
from aicad.kits import mech
from tests.mech.test_slide import Stopped
from tests.mech.test_swing import PenLift
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep (an obstacle between steps)


def test_aicad_help_belts(capsys):
    """Spec §9.3: aicad help belts exists."""
    assert main(["help", "belts"]) == 0
    out = capsys.readouterr().out
    for words in ("mech.Belt", "mech.belt_clamp", "belt_ok", "Gates pp. 68, 104", "Polytech", "Rehorst",
                  "re-solves its band", "A worked axis"):
        assert words in out, words
    assert out.rstrip("\n") == mech.belts_text()


def test_the_mcp_serves_the_page():
    pytest.importorskip("mcp")
    import anyio

    from aicad.mcp_server import INSTRUCTIONS, create_server
    BELTS_URI = "aicad://reference/belts"  # a kit's topic (the core names no kit's URI)

    [served] = list(anyio.run(create_server().read_resource, BELTS_URI))
    assert served.content == mech.belts_text() and BELTS_URI in INSTRUCTIONS


def test_a_touch_where_they_are_built_suggests_rides():
    """Spec §9.3: a turns touch at the first step suggests rides= (the horn sits on the servo's spline)."""

    class Bare(PenLift):
        def lift(self):
            return mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, 30 * deg))

    [c] = [x for x in build(Bare()).checks if x.name.startswith("turns")]
    assert c.status == "fail" and "they touch as built: if they touch by design, list servo in rides=" in c.message, \
        c.message


def test_a_genuine_obstacle_suggests_no_rides():
    """A part apart from the mover where both are built (a stop, a lid) is hit by the stroke, not touched by design:
    the hint is for the first step, where the parts are as built."""
    [stop] = build(Stopped()).checks
    assert stop.status == "fail" and "rides=" not in stop.message, stop.message

    class Capped(PenLift):
        lid = True
        hi = 60 * deg

        def lift(self):
            return mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, self.hi), rides=[self.servo])

    [swing] = [x for x in build(Capped()).checks if x.name.startswith("turns")]
    assert swing.status == "fail" and "rides=" not in swing.message, swing.message


def test_the_help_pages_worked_axis_builds_clean():
    """The page's example is a module's source: its Axis builds with every belt_ok rule, turns and drives passing and
    no warning."""
    from aicad.kits.mech.help import BELT_EXAMPLE

    scope: dict = {}
    exec(compile(BELT_EXAMPLE, "<belts help>", "exec"), scope)
    result = build(scope["Axis"]())
    names = [c.name for c in result.checks]
    assert sum(n.startswith("belt_ok") for n in names) == 11 and any(n.startswith("turns") for n in names), names
    assert any(n.startswith("drives") for n in names), names
    assert all(c.status == "pass" for c in result.checks), [(c.name, c.message) for c in result.checks
                                                            if c.status != "pass"]
    assert not any(c.warns for c in result.checks), [(c.name, c.warns) for c in result.checks if c.warns]
