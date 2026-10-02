"""M2d Task 3: the four lints with measured thresholds (spec §4.2, M2d §2),
on parts written here. Oracles are closed forms and vector arithmetic
written in this file, never the lint's own helpers.

- `port-obstructed`: a face port whose face has material of its own part
  standing on it, sampled on a 25 x 25 grid over the face's original
  outline; fires at max(1mm², 1% of the outline).
- `load-on-brace`: a loaded face port whose face meets the load, θ from the
  face's inward normal, at 10deg < θ < 80deg or θ > 100deg.
- `load-across-layers` (fdm): a load within 45deg of the print direction,
  unless it presses toward the bed over a column under 90% of the face.
- `opening-too-small`: a `Tool` with an `approach`, swept out along it,
  overlaps a part other than its host."""
import math
import re

import pytest

from aicad import USB_C, Assembly, Box, Cut, Datum, Extrude, Holes, Part, Sketch, build, joint, mm
from aicad.diagnostics import ALLOWABLE
from aicad.kits.electronics import Plug
from aicad.lints import LINTS
from aicad.process import PROCESSES
from aicad.profile import Profile


def of(result, code):
    return [d for d in result.diagnostics if d.code == code]


def _level(diags, code):
    assert all(d.level == LINTS[code].level for d in diags), [d.level for d in diags]


# --- port-obstructed ------------------------------------------------------------------------------

# The f6ab7e0 bracket's geometry: a 40 x 100 x 5mm arm (x -20..20, y -50..50, z 0..5), the upright 40 x 5mm
# on its back edge (y 45..50), and a 5mm gusset (x -2.5..2.5) whose foot runs 0.8 x 95 = 76mm forward
# from the upright (y -31..45). Covered: (40·5 + 5·76) / (40·100) = 14.5% of the arm's top.
COVERED = (40 * 5 + 5 * 76) / (40 * 100) * 100
# The grid decides whether it fires; the share it reports is measured from the material standing there.


class Bracket(Part):
    process = "sls"
    seat_on = "top"  # which face of the arm the seat port is on
    holes = False
    braced = True

    def build(self):
        self.shelf = Extrude(Sketch.rect(40 * mm, 100 * mm), 5 * mm)
        self.upright = Extrude(Sketch.rect(40 * mm, 5 * mm).on(self.shelf.end, offset=(0 * mm, 47.5 * mm)), 75 * mm)
        self.gusset_plane = Datum.frame(at=(-2.5 * mm, 0 * mm, 0 * mm), normal="+x")
        if self.braced:
            self.gusset = Extrude(Sketch.polygon(points=[
                (45 * mm, 5 * mm), (45 * mm, 65 * mm), (-31 * mm, 5 * mm)]).on(self.gusset_plane), 5 * mm)
        if self.holes:
            self.screws = Holes(4.5 * mm, at=[(-10 * mm, -25 * mm), (10 * mm, -25 * mm)]).through(self.shelf.end)
        self._seat = self.port("seat", self.shelf.end if self.seat_on == "top" else self.shelf.start)


def bracket(**attrs) -> Part:
    return type("Bracket", (Bracket,), attrs)()


def test_port_obstructed_fires_on_the_face_the_upright_and_gusset_stand_on():
    result = build(bracket())
    [d] = of(result, "port-obstructed")
    _level([d], "port-obstructed")
    assert d.path == "bracket.seat"
    assert d.message.startswith("bracket.seat is on shelf.end, but upright and gusset stand on ")
    pct = float(re.search(r"stand on (\d+(?:\.\d+)?)% of it", d.message).group(1))
    assert pct == pytest.approx(COVERED, abs=0.05), (pct, COVERED)
    assert "put the port on the face nothing stands on (shelf.start)" in d.message
    part = result.built.part
    assert d.flags == frozenset({part.ports["seat"], part.upright, part.gusset})
    assert d.source == part.ports["seat"]._source


def test_port_obstructed_does_not_fire_on_the_underside_cut_by_holes_only():
    result = build(bracket(seat_on="bottom", holes=True))
    assert of(result, "port-obstructed") == []


def test_an_upright_along_the_faces_edge_alone_does_not_fire():
    # the upright covers the arm's back 5mm, edge to edge: a shelf butts against it; only the gusset, inside
    # the rest of the face, obstructs (the first test)
    assert of(build(bracket(braced=False)), "port-obstructed") == []


class Plate(Part):
    """A 100 x 100mm plate with a boss on its top: 0.5% (5 x 10mm) is under the 1% threshold (100mm²),
    1.44% (12 x 12mm) over it. The grid's cells are 4 x 4mm, centred on multiples of 4mm: the small boss
    (x -2.5..2.5, y -1..9) holds 1 x 3 cell centres (48mm², 0.48%), the large one (x, y -6..6) 3 x 3
    (144mm², 1.44%)."""

    boss = (5, 10, 4)  # (dx, dy, v offset) in mm

    def build(self):
        self.base = Box(100 * mm, 100 * mm, 5 * mm)
        dx, dy, v = self.boss
        self.knob = Box(dx * mm, dy * mm, 5 * mm).on(self.base.top, offset=(0 * mm, v * mm))
        self.port("top", self.base.top)


def test_port_obstructed_respects_its_threshold():
    small = type("Plate", (Plate,), {"boss": (5, 10, 4)})()
    assert 5 * 10 / (100 * 100) < 0.01  # 0.5%: under the threshold
    assert of(build(small), "port-obstructed") == []
    large = type("Plate", (Plate,), {"boss": (12, 12, 0)})()
    assert 12 * 12 / (100 * 100) > 0.01
    [d] = of(build(large), "port-obstructed")
    assert d.message.startswith("plate.top is on base.top, but knob stands on 1.4% of it")


class Based(Part):
    """A 40 x 40 x 5mm base whose top port has a 10 x 10 x 5mm boss on it (100 / 1600 = 6.25% covered)."""

    process = "fdm"

    def build(self):
        self.base = Box(40 * mm, 40 * mm, 5 * mm)
        self.boss = Box(10 * mm, 10 * mm, 5 * mm).on(self.base.top)
        self.port("top", self.base.top)


class Cover(Part):
    """A 40 x 40 x 2mm cover, optionally with a 12 x 12mm hole the boss locates in."""

    process = "fdm"
    hole = False

    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 2 * mm)
        if self.hole:
            self.socket = Extrude(Sketch.rect(12 * mm, 12 * mm).on(self.plate.top), None, cut=True)
        self.port("bottom", self.plate.bottom)


def stack(hole: bool) -> Part:
    class Stack(Assembly):
        def build(self):
            self.base = Based()
            self.cover = type("Cover", (Cover,), {"hole": hole})()
            joint(self.base.top, self.cover.bottom)

    return Stack()


def test_a_joined_part_that_cuts_through_what_stands_there_fires():
    [d] = of(build(stack(hole=False)), "port-obstructed")
    assert d.message.startswith("stack.base.top is on base.top, but boss stands on ")
    assert "stack.cover, joined here, cuts through it" in d.message


def test_a_joined_part_that_clears_what_stands_there_does_not():
    # the boss (10 x 10mm) locates in the cover's 12 x 12mm hole: meant to stand there
    assert of(build(stack(hole=True)), "port-obstructed") == []


def test_port_obstructed_can_be_allowed_on_the_port():
    class Allowed(Bracket):
        def build(self):
            super().build()
            self.allow("port-obstructed", reason="a hanger, not a shelf", on=self._seat)

    [d] = of(build(Allowed()), "port-obstructed")
    assert d.suppressed_reason == "a hanger, not a shelf"


# --- load-on-brace ---------------------------------------------------------------------------------


class Arm(Part):
    """A 40 x 100 x 5mm arm; `face` is the port's face, `load` its load."""

    process = "sls"
    face = "top"
    load = "down"

    def build(self):
        self.base = Box(40 * mm, 100 * mm, 5 * mm)
        self.port("shelf", getattr(self.base, self.face), load=self.load)


def arm(**attrs) -> Part:
    return type("Arm", (Arm,), attrs)()


def _theta(normal, load) -> float:
    """The angle between `load` and the face's inward normal (-normal), in degrees."""
    n = math.sqrt(sum(c * c for c in normal))
    lo = math.sqrt(sum(c * c for c in load))
    cos = -sum(a * b for a, b in zip(normal, load)) / (n * lo)
    return math.degrees(math.acos(max(-1.0, min(1.0, cos))))


def test_a_load_down_on_the_arms_top_face_does_not_fire():
    assert _theta((0, 0, 1), (0, 0, -1)) == 0.0
    assert of(build(arm()), "load-on-brace") == []


def test_a_load_down_on_the_underside_pulls_off_and_fires():
    assert _theta((0, 0, -1), (0, 0, -1)) == 180.0
    [d] = of(build(arm(face="bottom")), "load-on-brace")
    _level([d], "load-on-brace")
    assert d.path == "arm.shelf"
    assert d.message.startswith("arm.shelf's load (-z) pulls the mating part off its face (normal -z)")
    assert 'give the load in its own axes (load="+z")' in d.message


def test_an_upside_down_model_with_its_load_in_its_own_axes_does_not_fire():
    assert _theta((0, 0, -1), (0, 0, 1)) == 0.0
    assert of(build(arm(face="bottom", load="+z")), "load-on-brace") == []


class Slope(Part):
    """A 20 x 20 x 5mm pad on a frame tilted `tilt` degrees from +z about x; the port is its top."""

    process = "sls"
    tilt = 45.0

    def build(self):
        t = math.radians(self.tilt)
        self.plane = Datum.frame(normal=(0.0, -math.sin(t), math.cos(t)))
        self.pad = Box(20 * mm, 20 * mm, 5 * mm).on(self.plane)
        self.port("rest", self.pad.top, load="down")


@pytest.mark.parametrize("tilt, fires", [(45.0, True), (5.0, False), (30.0, True), (85.0, False)])
def test_a_sloped_face_fires_between_10_and_80deg(tilt, fires):
    t = math.radians(tilt)
    theta = _theta((0.0, -math.sin(t), math.cos(t)), (0, 0, -1))
    assert theta == pytest.approx(tilt)
    assert (10 < theta < 80) == fires
    found = of(build(type("Slope", (Slope,), {"tilt": tilt})()), "load-on-brace")
    assert bool(found) == fires
    if fires:
        assert f"bears on a face sloped {tilt:.0f}deg to it" in found[0].message


# --- load-across-layers ---------------------------------------------------------------------------


class StandingL(Part):
    """A 10 x 10 x 60mm post (z 0..60) with a 10 x 40 x 10mm arm at its top (y 0..40, z 45..55); the port is
    the arm's top (z = 55), loaded down. Printed standing (+z), only y 0..5 of the arm's 40mm has the post
    under it: 12.5% of the face, short of 90%."""

    process = "fdm"

    def build(self):
        self.post = Box(10 * mm, 10 * mm, 60 * mm)
        self.arm_plane = Datum.frame(at=(0 * mm, 20 * mm, 45 * mm))
        self.arm = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.arm_plane), 10 * mm)
        self.port("lip", self.arm.end, load="down")


class FlatL(Part):
    """The standing L on its side: the post along x (x -30..30, z 0..10), the arm at x 45..55 reaching
    along y; up becomes +x, so the port is the arm's +x face, loaded along -x."""

    process = "fdm"

    def build(self):
        self.post = Box(60 * mm, 10 * mm, 10 * mm)
        self.arm_plane = Datum.frame(at=(20 * mm, 20 * mm, 0 * mm))
        self.arm = Extrude(Sketch.rect(10 * mm, 40 * mm).on(self.arm_plane), 10 * mm)
        self.port("lip", self.arm.side["+u"], load="-x")


class Pad(Part):
    """A 20 x 20 x 5mm foot pad, loaded straight down onto the bed: a column everywhere."""

    process = "fdm"

    def build(self):
        self.base = Box(20 * mm, 20 * mm, 5 * mm)
        self.port("top", self.base.top, load="down")


def _angle(a, b) -> float:
    """The angle between the lines of `a` and `b` (0..90deg)."""
    cos = abs(sum(x * y for x, y in zip(a, b))) / math.sqrt(sum(x * x for x in a) * sum(y * y for y in b))
    return math.degrees(math.acos(min(1.0, cos)))


def test_an_l_printed_standing_fires():
    assert _angle((0, 0, -1), (0, 0, 1)) == 0.0
    assert 5 / 40 < 0.9  # the column under the arm's top
    [d] = of(build(StandingL()), "load-across-layers")
    _level([d], "load-across-layers")
    assert d.path == "standing_l.lip"
    assert d.message.startswith("standing_l.lip's load (-z) runs within 45deg of the print direction (+z): it "
                                "pulls the layers apart; print the part on its side, or give [fdm] print_direction")


def test_the_same_l_printed_on_its_side_does_not():
    assert _angle((-1, 0, 0), (0, 0, 1)) == 90.0
    assert of(build(FlatL()), "load-across-layers") == []


def test_a_foot_pad_pressing_on_a_column_does_not():
    assert of(build(Pad()), "load-across-layers") == []


def test_an_sls_part_never_gets_it():
    sls = type("StandingL", (StandingL,), {"process": "sls"})()
    assert of(build(sls), "load-across-layers") == []
    assert LINTS["load-across-layers"].processes == ("fdm",)


def test_the_print_direction_changes_the_outcome():
    # standing L: -z is 90deg from +y; flat L: -x is 90deg from +y. Both clear under "+y".
    on_y = Profile(print_direction=(0, 1, 0))
    assert _angle((0, 0, -1), (0, 1, 0)) == 90.0
    assert of(build(StandingL(), on_y), "load-across-layers") == []
    # the flat L under "+x": its load -x lies along it and presses toward the bed (x falls), but under its
    # +x face (x 55) only the arm runs down to x 45, not to the part's lowest x (-30): no column.
    on_x = Profile(print_direction=(1, 0, 0))
    assert _angle((-1, 0, 0), (1, 0, 0)) == 0.0
    [d] = of(build(FlatL(), on_x), "load-across-layers")
    assert "print direction (+x)" in d.message


# --- opening-too-small -----------------------------------------------------------------------------


class Board(Part):
    """A 60 x 40 x 1.6mm board (x -30..30); the socket's mouth at its left end, 3mm up, n out (-x)."""

    process = "none"
    thick = 1.6

    def build(self):
        self.board = Box(60 * mm, 40 * mm, self.thick * mm)
        self.mouth = Datum.frame(at=(-30 * mm, 0 * mm, 3 * mm), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)


class Wall(Part):
    """A wall `t` thick along x, 60 x 20mm (local z 0..20), with an optional 10 x 5mm opening centred at
    local z 10."""

    process = "fdm"
    t = 2.0
    opening = True

    def build(self):
        self.body = Box(self.t * mm, 60 * mm, 20 * mm)
        if self.opening:
            self.hole = Extrude(Sketch.rect(10 * mm, 5 * mm).on(self.body.left), None, cut=True)


class Box_(Assembly):
    """The board, a wall whose inner face is `gap` mm out from the mouth (x = -30 - gap), and a USB-C plug
    in the socket. The plug's axis is at z 3; the wall's local z 10 is placed there."""

    t = 2.0
    gap = 7.5
    opening = True
    cut = False

    def build(self):
        self.pcb = Board()
        x = -30 - self.gap - self.t / 2
        self.wall = type("Wall", (Wall,), {"t": self.t, "opening": self.opening})().at(x * mm, 0 * mm, -7 * mm)
        self.plug = Plug()
        joint(self.pcb.usb, self.plug.tip)
        if self.cut:
            self.opening_cut = Cut(self.wall, by=self.plug)


def box(**attrs) -> Part:
    return type("Box", (Box_,), attrs)()


def test_a_plug_seated_inside_a_wall_fires_with_the_closed_form_range():
    # the wall spans 7.5 to 9.5mm out from the mouth; the 10 x 5mm opening passes the tip (8.85 x 3mm with
    # its clearance) but not the overmold (12.4 x 6.5mm), which starts 6.65mm out
    assert 8.25 + 0.6 < 10 and 2.4 + 0.6 < 5 and (12.4 > 10 or 6.5 > 5)
    result = build(box())
    [d] = of(result, "opening-too-small")
    _level([d], "opening-too-small")
    assert d.path == "box.plug"
    assert d.message.startswith("box.plug (USB_C plug) cannot reach its seat: moving out along -x it hits box.wall "
                                "from 7.50mm to 9.50mm out")
    assert "Cut(self.wall, by=self.plug)" in d.message
    assert "within 6.65mm of the outer face" in d.message
    assert d.flags == frozenset({result.built.part.plug})


def test_after_cutting_the_wall_with_the_plug_it_does_not_fire():
    assert of(build(box(gap=-1.0, opening=False, cut=True)), "opening-too-small") == []


def test_a_cut_that_did_not_go_through_a_deep_wall_fires():
    # the 30mm wall spans 0 to 30mm out; the plug's envelope ends 6.65 + 20 = 26.65mm out
    [d] = of(build(box(gap=0.0, t=30.0, opening=False, cut=True)), "opening-too-small")
    assert "from 26.65mm to 30.00mm out" in d.message


def test_the_host_board_is_never_counted():
    class Host(Assembly):
        def build(self):
            self.pcb = type("Board", (Board,), {"thick": 10.0})()  # the plug runs through the board itself
            self.plug = Plug()
            joint(self.pcb.usb, self.plug.tip)

    assert of(build(Host()), "opening-too-small") == []


# --- the registry ---------------------------------------------------------------------------------


def test_each_registered_lint_matches_its_implementation():
    from aicad.kernel.lint import BODY_LINTS, IMPLEMENTED

    assert set(LINTS) == set(IMPLEMENTED)
    assert {"port-obstructed", "load-on-brace", "load-across-layers", "opening-too-small", "thin-wall",
            "potential-overhang", "exceeds-build-volume", "unused-port"} == set(LINTS)
    for code, info in LINTS.items():
        assert info.code == code
        body = tuple(kind for kind, process in PROCESSES.items() if code in process.lints)
        if code in BODY_LINTS:
            assert info.processes == body
        else:
            assert not body
        assert info.processes == IMPLEMENTED[code]
        assert info.origin == "core"
        assert info.measures and info.fix
    # every lint can be allowed; the other allowable codes are not lints
    assert set(LINTS) <= set(ALLOWABLE)
    assert set(ALLOWABLE) - set(LINTS) == {"fragile-reference", "uncacheable-part", "draft-reduces"}
