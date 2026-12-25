"""The turning process (the vise's gaps): a `turn` part gets the round bar it is turned from (`turn-stock`) and the
faces a lathe does not turn (`turn-off-axis`), the drilled-hole lints as a milled part, and never the milling ones
that read a cutter down an axis."""
import pytest

from aicad import M6, Cylinder, Datum, Holes, Part, Thread, build, hole, mm, thread
from aicad.profile import Profile

TURN = Profile(process="turn", material="steel")


def codes(part, code, profile=TURN):
    return [d for d in build(part, profile).diagnostics if d.code == code]


class Spindle(Part):  # a Ø30 head, a Ø16 journal, a Tr16 thread: all turned about +z
    def build(self):
        self.head = Cylinder(15 * mm, 30 * mm).at(0 * mm, 0 * mm, -30 * mm)
        self.journal = Cylinder(8 * mm, 32 * mm)
        self.thread = Thread(thread.trapezoidal("Tr16x4"), 40 * mm).on(self.journal.top)
        self.centre = Holes(hole.tapped(M6), depth=12 * mm).through(self.head.bottom)  # on the axis


class CrossDrilled(Spindle):  # and a cross hole through the head for a tommy bar: a second setup
    def build(self):
        super().build()
        self.bar_at = Datum.frame(at=(15 * mm, 0 * mm, -15 * mm), normal="+x")
        self.bar = Holes(10 * mm, depth=30 * mm).through(self.bar_at)


class Sideways(Spindle):  # turned about x: everything is off its axis
    turn_axis = (1, 0, 0)


def test_a_turned_part_reads_its_bar():
    [d] = codes(Spindle(), "turn-stock")
    assert d.measured == "Ø30mm" and d.expected == "Ø32mm bar", d.message  # 30 + 2 -> the 32mm bar
    assert "Ø30 x 102mm" in d.message and "Ø32 x 107mm blank" in d.message  # 30 + 32 + 40 long, 5mm over


def test_what_is_on_the_axis_is_turned_and_a_cross_hole_is_not():
    assert codes(Spindle(), "turn-off-axis") == []  # the centre tap, the thread: on the axis
    [d] = codes(CrossDrilled(), "turn-off-axis")
    assert "bar" in d.message and "second setup" in d.message


def test_the_turn_axis_is_the_parts_own():
    assert codes(Sideways(), "turn-off-axis")
    r = build(type("Bad", (Spindle,), {"turn_axis": (0, 0, 0)})(), TURN)
    assert "bad-profile" in {d.code for d in r.diagnostics if d.level == "error"}


def test_no_milling_lint_reads_a_turned_part():
    found = {d.code for d in build(CrossDrilled(), TURN).diagnostics}
    assert not found & {"cnc-undercut", "cnc-inside-corner", "cnc-setups", "cnc-stock"}, found


def test_a_turned_parts_drawing_carries_the_general_tolerance():
    from aicad.drawing.kernel.drawing import fields, find_made
    from aicad.kernel.fab_bom import bom_build

    result = build(Spindle(), TURN)
    bom = bom_build(result, TURN)
    node, _, row = find_made(result, result.built.part.path, bom)
    got = fields(result, node, row, bom, TURN)
    assert got["process"] == "turn" and got["tolerance"] == TURN.settings("cnc").tolerance == "ISO 2768-m"
    assert "turned from Ø32mm round bar" in row.stock


def test_a_shaft_off_its_axis_is_read_to_its_farthest_point():
    """#70: the envelope is the farthest point from the axis, not the box corners' or the seam's: an offset journal."""

    class Offset(Part):  # Ø20 at (15, 20), 25 from the axis its Ø60 web is on: 35 to its far side
        def build(self):
            self.web = Cylinder(30 * mm, 20 * mm)
            self.body = Cylinder(10 * mm, 40 * mm).at(15 * mm, 20 * mm)

    [d] = codes(Offset(), "turn-stock")
    assert d.measured == "Ø70mm" and d.expected == "Ø75mm bar", d.message


class Throttle(Part):
    """An engine's throttle shaft, Ø9 x 95 along y, drawn where it goes, 300mm from the part's origin."""

    def build(self):
        self.at_ = Datum.frame(at=(120 * mm, -45 * mm, 300 * mm), normal="+y")
        self.rod = Cylinder(4.5 * mm, 95 * mm).on(self.at_)
        self.disc_at = Datum.frame(at=(124.5 * mm, 0 * mm, 300 * mm), normal="+x")
        self.screw = Holes(2 * mm, depth=8 * mm).through(self.disc_at)


@pytest.mark.parametrize("axis", [None, (0, 1, 0), (0, -2, 0)])
def test_a_shaft_drawn_away_from_its_origin_is_read_about_its_own_line(axis):
    """#328: it was read about +z through its origin, and given a Ø657 forged blank."""
    part = Throttle() if axis is None else type("Named", (Throttle,), {"turn_axis": axis})()
    result = build(part, TURN)
    found = {c: [d for d in result.diagnostics if d.code == c] for c in ("turn-stock", "turn-slender", "turn-off-axis")}
    [stock], [slender], off = found.values()
    assert stock.measured == "Ø9mm" and stock.expected == "Ø12mm bar" and "through (120, 0, 300)mm" in stock.message
    assert slender.level == "warning" and slender.location == pytest.approx((120, 2.5, 300))
    assert off and all(".screw." in d.message.split(":")[0] for d in off)  # its cross hole, and not the rod


def test_a_named_axis_no_round_face_runs_along_is_kept():
    [d] = codes(type("Across", (Throttle,), {"turn_axis": (0, 0, 1)})(), "turn-stock")
    assert "about +z," in d.message
