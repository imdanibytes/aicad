"""The reach check's tools (D1 Task 6, spec §3): DIN 911 keys by the screw, a straight shaft Ø(e + 1mm) for room
(default the long arm), a Ø20 hand zone beyond; PH1/PH2 by size; a thumb screw's finger zone; the refusals."""
import pytest

from aicad import M3, M4, UNC6_32, WOOD_8, Box, Holes, Part, deg, hole, mm, reach
from aicad.core.graph import ModelError
from aicad.access import (FingerTool, KeyTool, ReachPiece, ball_key, envelope, hex_key, screwdriver, thumb_screw, tool_for,
                         tool_text)


def test_an_m3_socket_head_takes_the_2_5mm_key():
    """Spec §3: M3 -> 2.5mm key (DIN 911), a Ø(2.82 + 1) shaft for its 56mm long arm, then a Ø20 hand zone."""
    assert envelope(tool_for(M3), M3) == (ReachPiece(0.0, 56.0, 3.82, "key"), ReachPiece(56.0, 20.0, 20.0, "hand"))
    assert envelope(hex_key(room=18 * mm), M3) == (ReachPiece(0.0, 18.0, 3.82, "key"), ReachPiece(18.0, 20.0, 20.0, "hand"))
    assert envelope(tool_for(M4), M4)[0] == ReachPiece(0.0, 63.0, 4.39, "key")
    assert envelope(tool_for(M3), M3, room=30 * mm)[0].length == 30.0
    assert tool_text(tool_for(M3), M3) == "a 2.5mm hex key (DIN 911), 56mm into the socket, a hand beyond"


def test_a_set_screw_takes_iso_4026_s_smaller_key():
    """D1 Task 9 fix round 1: a grub screw (ISO 4026, DIN 913) takes a smaller key than a socket head of its thread:
    M3 1.5mm, M4 2mm, M5 2.5mm, M6 3mm; a coupler's set screws are set screws, so reach sizes them so."""
    from aicad import M5, M6
    from aicad.kits.mech import Coupler
    from aicad.parts import SetScrew, key_for, set_screw

    assert [key_for(set_screw(b)).s.value for b in (M3, M4, M5, M6)] == [1.5, 2, 2.5, 3]
    assert key_for(M3).s.value == 2.5  # a socket head's, unchanged
    m3 = set_screw(M3)
    assert envelope(tool_for(m3), m3) == (ReachPiece(0.0, 45.0, 2.68, "key"), ReachPiece(45.0, 20.0, 20.0, "hand"))
    assert tool_text(tool_for(m3), m3) == "a 1.5mm hex key (DIN 911), 45mm into the socket, a hand beyond"
    port = Coupler().record().ports["set_a"]
    assert isinstance(port.hardware, SetScrew) and port.hardware.name == "M3" and port.hardware.kind == "bolt"


def test_phillips_heads_take_a_screwdriver_by_size():
    assert envelope(tool_for(UNC6_32), UNC6_32) == (ReachPiece(0.0, 60.0, 4.0, "shaft"), ReachPiece(60.0, 20.0, 18.0, "handle"))
    assert envelope(tool_for(WOOD_8), WOOD_8) == (ReachPiece(0.0, 100.0, 6.0, "shaft"), ReachPiece(100.0, 20.0, 36.0, "handle"))
    assert envelope(screwdriver("PH1"), M3)[0].d == 4.0
    assert tool_text(tool_for(UNC6_32), UNC6_32) == "a screwdriver, 4mm shaft 60mm long, an 18mm handle"


def test_a_thumb_screw_and_a_ball_key():
    assert envelope(thumb_screw(16 * mm), M4) == (ReachPiece(0.0, 20.0, 36.0, "fingers"),)
    assert ball_key().tilt == 25.0  # Wera's
    key = ball_key(angle=25 * deg)
    assert isinstance(key, KeyTool) and key.tilt == 25.0 and isinstance(thumb_screw(16 * mm), FingerTool)


class Base(Part):
    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 8 * mm)
        self.inserts = Holes(hole.bore(8 * mm, fit="slide")).through(self.slab.top)


@pytest.mark.parametrize("call, words", [
    (lambda: reach(Base().record().inserts), "reach takes a Holes a screw is driven through or into"),
    (lambda: reach(Holes(hole.clearance(M3)), tool="2.5mm key"), "tool= is hex_key(), ball_key()"),
    (lambda: reach(Holes(hole.clearance(M3)), room=0 * mm), "room must be positive"),
    (lambda: ball_key(angle=60 * deg), "a ball end tilts at most 30deg"),
])
def test_the_refusals_are_bad_check_args(call, words):
    with pytest.raises(ModelError) as exc:
        call()
    assert exc.value.code == "bad-check-args" and words in exc.value.message, exc.value.message


def test_reach_is_the_function_whatever_the_import_order():
    """The pure module is `aicad.access`, so no submodule shadows `aicad.reach`: `ball_key` imported first (which
    loads the module), then `reach`, in a fresh interpreter, and `reach` called."""
    import subprocess
    import sys

    code = ("import aicad.kernel.access\n"
            "from aicad import ball_key\n"
            "from aicad import M3, Holes, hole, hex_key, reach, screwdriver, thumb_screw\n"
            "assert all(callable(f) and f.__module__ == 'aicad.access' for f in (reach, ball_key, hex_key, "
            "screwdriver, thumb_screw))\n"
            "print(type(reach(Holes(hole.clearance(M3)), tool=ball_key())).__name__)\n")
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=120)
    assert out.returncode == 0 and out.stdout.strip() == "Reach", out.stderr


def test_a_set_screw_reads_as_one():
    """Review N6: a coupler's grub screw reads "M3 set screw" (ISO 4026, its source), not a socket head's "M3", in
    reach's message and the tree; its name stays the thread's."""
    from aicad import Assembly, build
    from aicad.kits.mech import Coupler
    from aicad.parts import set_screw
    from aicad.tree import _port

    m3 = set_screw(M3)
    assert str(m3) == "M3 set screw" and m3.name == "M3" and "ISO 4026" in m3.source

    class Shaft(Assembly):
        def build(self):
            self.coupler = Coupler()
            self.wall = type("W", (Base,), {})().at(25 * mm, 0 * mm, 0 * mm)

        def checks(self):
            yield reach([self.coupler.set_a])

    result = build(Shaft())
    [check] = [c for c in result.checks if c.name.startswith("reach(")]
    assert "shaft.coupler.set_a's M3 set screw is blocked" in check.message, check.message
    ports = Coupler().record().ports
    assert _port(ports["set_a"])["hardware"] == "M3 set screw"  # the tree's, inspect's


@pytest.mark.parametrize("bolt", ["M2", "M2_5"])
def test_a_small_set_screws_key_refusal_names_a_key_that_exists(bolt):
    """Review N6: ISO 4026's M2 and M2.5 keys (0.9 and 1.3mm) are not DIN 911's, so the refusal names the smallest
    key that is (1.5mm, a conservative stand-in), not hex_key(<its key>)."""
    import aicad
    from aicad.parts import key_for, set_screw
    from aicad.parts.bought import PartError

    with pytest.raises(PartError) as exc:
        key_for(set_screw(getattr(aicad, bolt)))
    assert "tool=hex_key(1.5)" in exc.value.message and "<its key>" not in exc.value.message, exc.value.message
    assert "set screw" in exc.value.message, exc.value.message
