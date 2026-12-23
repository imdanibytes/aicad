"""R2 spec §6 (as amended by the feasibility study's items 24–28): the CNC lints read from the B-rep, on fixtures with
answers by hand (the study's F- and the checker's X-fixtures, Hubs' numbers):

- pocket width: the least of the double-normal chords across the walls, a concave cylinder's own diameter (a dog-bone,
  a slot's end) and the largest inscribed circle, read halfway up; an open cavity with no two walls facing is a step;
- walls: double normals through material, edge and vertex supports judged by their normal cones, taps at their
  thread's major diameter;
- corners: sharp concave edges along an axis (an error) and concave cylinders under depth/3 (a warning), a floor edge
  for another setup dropped;
- undercuts and setups by rays along the six axes; stock against Gleich's grid; knife edges; rail datums."""
import math

import pytest

from aicad import (M5, Assembly, Box, Cylinder, Datum, Extrude, Holes, Part, Pose, Sketch, build, deg, hole, mm,
                   xyz)
from aicad.kernel import cnc_brep as B
from aicad.kits.machining.cnc_rules import REACH
from aicad.kernel.evaluate import evaluate
from aicad.kits.mech import Rail
from aicad.profile import Profile

CNC = Profile(process="cnc", material="aluminium_6061")


class _Cnc(Part):
    process = "cnc"
    material = "aluminium_6061"


def rect_at(w, h, x0, y0):
    x, y = w / 2, h / 2
    return (Sketch.path(start=((x0 - x) * mm, (y0 - y) * mm)).line_to(((x0 + x) * mm, (y0 - y) * mm))
            .line_to(((x0 + x) * mm, (y0 + y) * mm)).line_to(((x0 - x) * mm, (y0 + y) * mm)).close())


def rounded_rect(w, h, r):
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x * mm, -y * mm)).line_to((x * mm, -y * mm)).fillet(r * mm)
            .line_to((x * mm, y * mm)).fillet(r * mm).line_to((-x * mm, y * mm)).fillet(r * mm).close(fillet=r * mm))


# --- the fixtures: plates 60 x 40 x 15 (x ±30, y ±20, z 0..15), pockets from the top, unless stated -----------------


class Sharp(_Cnc):  # F01: 30 x 16, 6 deep: sharp corners, w 16, wall 9 (the floor)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 6 * mm, cut=True)


class Fillet4(_Cnc):  # F02: r4 corners in a 6 deep pocket: r ≥ 6/3
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(30, 16, 4).on(self.plate.top), 6 * mm, cut=True)


class Fillet1Deep(_Cnc):  # F03: r1 corners in a 10 deep pocket: under 10/3
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(30, 16, 1).on(self.plate.top), 10 * mm, cut=True)


class OpenSlot(_Cnc):  # F05: 8 wide, open at both ends: w 8, no corner
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.slot = Extrude(Sketch.rect(80 * mm, 8 * mm).on(self.plate.top), 5 * mm, cut=True)


class IslandRect(_Cnc):  # F07: a 16 x 10 island in a 40 x 30 pocket: w 10 (w_ins 13.016)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Box(16 * mm, 10 * mm, 6 * mm).at(0 * mm, 0 * mm, 9 * mm)


class Annulus(_Cnc):  # F08: an r10 island concentric in an r20 pocket: w 10
    def build(self):
        self.plate = Box(60 * mm, 50 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.circle(20 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Cylinder(10 * mm, 6 * mm).at(0 * mm, 0 * mm, 9 * mm)


class LUnion(_Cnc):  # F10: an 8-wide arm joined to a 20 x 24 block: w 8 (w_ins 20)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.arm = Extrude(rect_at(30, 8, -10, -8).on(self.plate.top), 5 * mm, cut=True)
        self.block = Extrude(rect_at(20, 24, 5, 0).on(self.plate.top), 5 * mm, cut=True)


class ThinBetween(_Cnc):  # F14: two pockets 0.6 apart
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.a = Extrude(rect_at(20, 20, -10.3, 0).on(self.plate.top), 8 * mm, cut=True)
        self.b = Extrude(rect_at(20, 20, 10.3, 0).on(self.plate.top), 8 * mm, cut=True)


class ThinFloor(_Cnc):  # F16: a 0.5mm floor
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 14.5 * mm, cut=True)


class CurvedThin(_Cnc):  # F17: an r15.2 pocket in an r16 disc: a 0.8mm curved wall; w 30.4 (its own diameter)
    def build(self):
        self.disc = Cylinder(16 * mm, 10 * mm)
        self.pocket = Extrude(Sketch.circle(15.2 * mm).on(self.disc.top), 6 * mm, cut=True)


class TSlotBlind(_Cnc):  # F18: a blind T-slot: its head an undercut
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 20 * mm)
        self.neck = Extrude(Sketch.rect(40 * mm, 6 * mm).on(self.plate.top), 5 * mm, cut=True)
        self.level = Datum.offset(self.origin, 15 * mm)
        self.head = Extrude(Sketch.rect(40 * mm, 14 * mm).on(self.level), 6 * mm, cut=True)


class TSlotThrough(_Cnc):  # F19: open at both ends: reached along x by the ray rule (a T-slot cutter by hand)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 20 * mm)
        self.neck = Extrude(Sketch.rect(80 * mm, 6 * mm).on(self.plate.top), 5 * mm, cut=True)
        self.level = Datum.offset(self.origin, 15 * mm)
        self.head = Extrude(Sketch.rect(80 * mm, 14 * mm).on(self.level), 6 * mm, cut=True)


class Dovetail(_Cnc):  # F20: walls leaning out: an undercut
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.top), 6 * mm, cut=True, taper=-10 * deg)


class Counterbore(_Cnc):  # F21: a hole's faces: no corner, no pocket, no wall (holes come from their specs)
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.screw = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=0 * mm, y=0 * mm)]).through(
            self.plate.top)


class DogBone(_Cnc):  # F24: Ø6 reliefs at the corners: w 6 (their own diameter), r 3
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 6 * mm, cut=True)
        dog = 3 / math.sqrt(2) - 0.05
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            setattr(self, f"relief{i}", Extrude(Sketch.circle(3 * mm).on(
                self.plate.top, offset=(sx * (15 - dog) * mm, sy * (8 - dog) * mm)), 6 * mm, cut=True))


class NarrowDeep(_Cnc):  # F26: 4 wide, 20 deep: 5 x its width
    shop = None

    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 25 * mm)
        self.slot = Extrude(Sketch.rect(30 * mm, 4 * mm).on(self.plate.top), 20 * mm, cut=True)


class Rotated(_Cnc):  # X01: a 30 x 12 pocket turned 30deg, its corner edge 0.6 from the +y face
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 12 * mm).on(self.plate.top, offset=(0 * mm, 6.704 * mm),
                                                               turn=30 * deg), 6 * mm, cut=True)


class TwoIslands(_Cnc):  # X02: two r5 islands 6 apart: w 6
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(50 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.isl_a = Cylinder(5 * mm, 6 * mm).at(-8 * mm, 0 * mm, 9 * mm)
        self.isl_b = Cylinder(5 * mm, 6 * mm).at(8 * mm, 0 * mm, 9 * mm)


class Hexagon(_Cnc):  # X05: 20 across flats: wall 8.453 from the +y face to a corner edge
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(6, across_flats=20 * mm).on(self.plate.top), 6 * mm, cut=True)


class Diamond(_Cnc):  # X06: a diamond island's vertex 5 from the y wall: w 5
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Extrude(Sketch.polygon(points=[(10 * mm, 0 * mm), (0 * mm, 10 * mm), (-10 * mm, 0 * mm),
                                                     (0 * mm, -10 * mm)]).on(self.pocket.end), 6 * mm)


class Trapezoid(_Cnc):  # X09: no two side walls facing: the ends 30 apart, w_ins 15.87
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(points=[(-15 * mm, -10 * mm), (15 * mm, -3 * mm), (15 * mm, 3 * mm),
                                                     (-15 * mm, 10 * mm)]).on(self.plate.top), 6 * mm, cut=True)


class Triangle(_Cnc):  # X10: no double normal at all: w_ins 2 x 330 / 41.627 = 15.855
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.polygon(points=[(-15 * mm, -10 * mm), (15 * mm, -10 * mm), (0 * mm, 12 * mm)])
                              .on(self.plate.top), 6 * mm, cut=True)


class Step(_Cnc):  # a rabbet along the top's +y edge: open on three sides, no two walls facing: not a pocket
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.rabbet = Extrude(rect_at(80, 10, 0, 17).on(self.plate.top), 30 * mm / 4, cut=True)


def _body(cls):
    return B.read(evaluate(cls()), REACH)


def _widths(cls) -> list:
    body = _body(cls)
    out = []
    for f, k, h, top in B.floors(body):
        got = B.pocket_width(body, f, k, h, top)
        out.append(None if got is None else round(got[0], 3))
    return out


@pytest.mark.parametrize("cls, widths", [
    (Sharp, [16.0]), (OpenSlot, [8.0]), (IslandRect, [10.0]), (Annulus, [10.0]), (LUnion, [8.0, 8.0, 8.0]),
    (CurvedThin, [30.4]), (DogBone, [5.998] * 9), (TwoIslands, [6.0]), (Diamond, [5.0]), (Trapezoid, [15.87]),
    (Triangle, [15.855]), (Step, [None, None]),  # the rabbet's floor (+z) and its wall (+y): both steps
])
def test_pocket_width_is_the_least_of_double_normals_own_diameters_and_the_inscribed_circle(cls, widths):
    """The L's floor is three faces (a union of boxes), each reading the pocket; the dog-bones' pocket floor is nine.
    The lint reads each cavity once (by its signature)."""
    assert _widths(cls) == pytest.approx(widths, abs=0.01), _widths(cls)


@pytest.mark.parametrize("cls, wall", [(Sharp, 9.0), (ThinBetween, 0.6), (ThinFloor, 0.5), (CurvedThin, 0.8),
                                       (Rotated, 0.6), (Hexagon, 8.453)])
def test_the_thinnest_wall_by_double_normals(cls, wall):
    """X01 and X05 end on an edge or a vertex: the chord is judged by that support's normal cone."""
    walls = B.thin_walls(_body(cls), 20.0)
    assert min(t for t, *_ in walls) == pytest.approx(wall, abs=1e-3)


class TapNearEdge(_Cnc):
    """An M5 tap (Ø4.2 drill) 3.1mm from the +x face: 1.0mm at the drill, 0.6mm at the thread's major diameter."""

    def build(self):
        self.plate = Box(20 * mm, 20 * mm, 10 * mm)
        self.tap = Holes(hole.tapped(M5), 8 * mm, at=[xyz(x=6.9 * mm, y=0 * mm)]).through(self.plate.top)


def test_a_tapped_hole_is_read_at_its_threads_major_diameter():
    walls = B.thin_walls(_body(TapNearEdge), 20.0)
    t, fa, fb, mid, grown = min(walls, key=lambda w: w[0])
    assert t == pytest.approx(0.6, abs=1e-3) and grown == pytest.approx(0.4, abs=1e-6)
    result = build(TapNearEdge(), CNC)
    [d] = [d for d in result.diagnostics if d.code == "cnc-thin-wall"]
    assert d.level == "warning" and d.message.startswith("tap_near_edge.plate.right and tap_near_edge.tap.wall: a "
                                                         "0.600mm wall (a tapped hole at its thread's major diameter: "
                                                         "0.40mm off the drill's)"), d.message


def _found(cls, code, profile=CNC):
    result = build(cls(), profile)
    return result, [d for d in result.diagnostics if d.code == code]


def test_a_sharp_inside_corner_is_an_error_a_fillet_under_a_third_of_the_depth_warns():
    result, [d] = _found(Sharp, "cnc-inside-corner")
    assert d.level == "error" and not result.ok, d.message
    assert "a sharp inside corner along +z, 6.0mm deep (4 corners): no cutter leaves r = 0" in d.message, d.message
    assert _found(Fillet4, "cnc-inside-corner")[1] == []
    _, [d] = _found(Fillet1Deep, "cnc-inside-corner")
    assert d.level == "warning" and "an inside corner r1 along +z, 10.0mm deep (4 corners): under 3.33mm" in d.message
    with_cutter = Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"cutter": 8 * mm}})
    _, [d] = _found(Fillet4, "cnc-inside-corner", with_cutter)  # r4 under 1.25 x the 8mm cutter's 4mm radius
    assert d.level == "warning" and "under 5.00mm" in d.message and "1.25 x the [cnc] cutter's 4mm radius" in d.message


def test_an_open_slot_or_a_hole_has_no_corner_and_an_error_can_be_allowed():
    assert _found(OpenSlot, "cnc-inside-corner")[1] == [] and _found(Counterbore, "cnc-inside-corner")[1] == []

    class Allowed(Sharp):
        def build(self):
            super().build()
            self.allow("cnc-inside-corner", on=self.pocket, reason="EDM'd corners")

    result, [d] = _found(Allowed, "cnc-inside-corner")
    assert d.suppressed_reason == "EDM'd corners" and result.ok


def test_a_deep_narrow_pocket_warns_and_errs_under_shop_self():
    _, [d] = _found(NarrowDeep, "cnc-pocket-depth")
    assert d.level == "warning" and d.message.startswith("narrow_deep.slot.end: a pocket 20.0mm deep along +z and "
                                                         "4.00mm wide (across its walls (a double normal)): 5.0 x its "
                                                         "width, over Hubs"), d.message
    _, [d] = _found(type("N", (NarrowDeep,), {"shop": "self"}), "cnc-pocket-depth")
    assert d.level == "error"
    assert _found(Sharp, "cnc-pocket-depth")[1] == [] and _found(Step, "cnc-pocket-depth")[1] == []


def test_undercuts_by_the_ray_rule():
    _, found = _found(TSlotBlind, "cnc-undercut")
    assert found and all(d.level == "error" for d in found) and "no setup reaches" in found[0].message
    assert _found(TSlotThrough, "cnc-undercut")[1] == []  # reached along x: a T-slot cutter is named by hand
    assert _found(Dovetail, "cnc-undercut")[1]


class ThreeSides(_Cnc):  # a top pocket, a side pocket and a bottom pocket: +z, -z and +x
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.top_pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.top), 4 * mm, cut=True)
        self.bottom_pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.bottom), 4 * mm, cut=True)
        self.side_pocket = Extrude(Sketch.rect(16 * mm, 6 * mm).on(self.plate.right), 5 * mm, cut=True)


def test_setups_past_two_are_an_info():
    _, [d] = _found(ThreeSides, "cnc-setups")
    assert d.level == "info" and d.message == (
        "three_sides: machined in 3 setups (+z, -z, +x), the fewest whose axes reach every face (Regli, Gupta and "
        "Nau, Extracting alternative machining features (1994)); what needs each, reached by it alone of them: +z "
        "top_pocket (5 faces); -z bottom_pocket (5 faces); +x side_pocket (5 faces); more than 2 (aicad's design "
        "choice on setups): each setup is a fixturing and a datum to hold; a face moved or opened to an axis already "
        "used saves one")
    assert _found(Sharp, "cnc-setups")[1] == []


def test_stock_against_the_cast_plate_grid():
    _, [d] = _found(Sharp, "cnc-stock")
    assert d.message.startswith("sharp: 15 x 40 x 60mm, cast plate 15mm (Gleich G.AL C250 cast aluminium plate), a 15 "
                                "x 43 x 63mm blank (3mm over the part"), d.message
    assert _found(type("M", (Sharp,), {"material": "mdf"}), "cnc-stock")[1] == []  # sheet goods: not in these lints


class Knife(_Cnc):
    """X's motor plate's channel: an Ø8 bore whose axis is 3.55mm inside the -x face breaks out by 0.45mm, leaving two
    knife edges of acos(3.55/4) = 27.4deg."""

    def build(self):
        self.body = Box(15 * mm, 40 * mm, 30 * mm).at(7.5 * mm, 0 * mm, 0 * mm)
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, 30 * mm), normal="+z")
        self.channel = Holes(8 * mm, 20 * mm, at=[xyz(x=3.55 * mm, y=0 * mm)]).through(self.top_plane)


def test_a_knife_edge_is_an_info():
    _, [d] = _found(Knife, "cnc-acute-edge")
    assert d.level == "info" and "a knife edge, 27.4deg of material (2 edges), under 45deg" in d.message, d.message


class RailBed(_Cnc):
    def build(self):
        self.body = Box(200 * mm, 80 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Slide(Assembly):
    ys = (20, -20)

    def build(self):
        self.bed = RailBed()
        self.rails = Rail("MGN12", 150 * mm).at_each([Pose(-75 * mm, y * mm, 0 * mm) for y in self.ys])


def test_a_face_a_rail_stands_on_is_a_datum_halved_for_two_rails_on_one_plane():
    _, [d] = _found(Slide, "rail-datum")
    assert d.level == "info" and d.path == "slide.bed" and d.message.startswith(
        "slide.bed: rails[0] and rails[1] stand on one of its planes: skim it flat to 0.025mm per 200mm (HIWIN MG"), \
        d.message
    _, [d] = _found(type("One", (Slide,), {"ys": (20,)}), "rail-datum")
    assert "rails[0] stand on one of its planes: skim it flat to 0.05mm per 200mm" in d.message, d.message


# --- Batch F (T11 I1-I3 and minors): depth to the cavity's rim, the better axis, slot ends and bores -------------------


class LSlot(_Cnc):  # an L-bracket: base 80 x 40 x 10, upright 10 x 40 x 60 (x -40..-30); a 6 x 30 slot 3 deep
    def build(self):
        self.base = Box(80 * mm, 40 * mm, 10 * mm)
        self.upright = Box(10 * mm, 40 * mm, 60 * mm).at(-35 * mm, 0 * mm, 10 * mm)
        self.slot = Extrude(rect_at(30, 6, 15, 0).on(self.base.top), 3 * mm, cut=True)


class LSlotAcross(_Cnc):  # the same bracket, a 6 wide slot 3 deep across y, 30mm from the upright
    def build(self):
        self.base = Box(80 * mm, 40 * mm, 10 * mm)
        self.upright = Box(10 * mm, 40 * mm, 60 * mm).at(-35 * mm, 0 * mm, 10 * mm)
        self.slot = Extrude(rect_at(6, 50, 3, 0).on(self.base.top), 3 * mm, cut=True)


class Bossed(_Cnc):  # a plate with a 40-tall boss at one end, a 6 wide slot 4 deep at the other
    def build(self):
        self.plate = Box(80 * mm, 40 * mm, 10 * mm)
        self.boss = Box(10 * mm, 10 * mm, 40 * mm).at(-30 * mm, 0 * mm, 10 * mm)
        self.slot = Extrude(rect_at(20, 6, 25, 0).on(self.plate.top), 4 * mm, cut=True)


class BesideUpright(_Cnc):  # a 6 wide slot 3 deep against the upright: its wall rises 60mm, the holder stays above it
    def build(self):
        self.base = Box(80 * mm, 40 * mm, 10 * mm)
        self.upright = Box(10 * mm, 40 * mm, 60 * mm).at(-35 * mm, 0 * mm, 10 * mm)
        self.slot = Extrude(rect_at(6, 20, -27, 0).on(self.base.top), 3 * mm, cut=True)


class Stepped(_Cnc):  # a 3 wide slot 3 deep in the floor of a 10 wide pocket 10 deep: the tool reaches through both
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 10 * mm).on(self.plate.top), 10 * mm, cut=True)
        self.slot = Extrude(Sketch.rect(20 * mm, 3 * mm).on(self.pocket.end), 3 * mm, cut=True)


class GrooveInWide(_Cnc):  # a 3 wide groove 2 deep in the floor of a 50 x 30 pocket 10 deep: a holder enters the pocket
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(50 * mm, 30 * mm).on(self.plate.top), 10 * mm, cut=True)
        self.groove = Extrude(Sketch.rect(30 * mm, 3 * mm).on(self.pocket.end), 2 * mm, cut=True)


@pytest.mark.parametrize("cls, depth", [(LSlot, 3.0), (LSlotAcross, 3.0), (Bossed, 4.0), (BesideUpright, 63.0),
                                        (Stepped, 13.0), (GrooveInWide, 2.0), (NarrowDeep, 20.0)])
def test_a_pockets_depth_runs_to_its_cavitys_rim_not_the_parts_top(cls, depth):
    """T11 I1: the depth is from the floor to the top of the walls the cavity's section meets, and on up through a step
    above narrower than a holder (16mm, an ERM11's nut); a wall that rises (the upright beside the slot) counts."""
    body = _body(cls)
    got = [g for g in (B.pocket_width(body, f, k, h, top) for f, k, h, top in B.floors(body)) if g is not None]
    assert got and min(got)[4] == pytest.approx(depth, abs=1e-3), got  # the narrowest pocket's


@pytest.mark.parametrize("cls", [LSlot, LSlotAcross, Bossed, GrooveInWide])
def test_a_shallow_slot_on_a_tall_part_is_no_deep_pocket(cls):
    assert _found(cls, "cnc-pocket-depth")[1] == []


def test_a_slot_against_a_tall_wall_or_under_a_narrow_step_is_deep():
    _, [d] = _found(BesideUpright, "cnc-pocket-depth")
    assert "a pocket 63.0mm deep along +z and 6.00mm wide" in d.message, d.message
    _, [d] = _found(Stepped, "cnc-pocket-depth")
    assert "a pocket 13.0mm deep along +z and 3.00mm wide" in d.message, d.message


class OpenEnd(_Cnc):  # a top slot 8 wide and 5 deep, open at +x only, 35 long in the part
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.slot = Extrude(rect_at(40, 8, 15, 0).on(self.plate.top), 5 * mm, cut=True)


class OpenEndShort(_Cnc):  # the same, 12 long in the part, and a pocket underneath: its blind end cut along +x
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.slot = Extrude(rect_at(14, 8, 25, 0).on(self.plate.top), 5 * mm, cut=True)
        self.under = Extrude(rounded_rect(20, 10, 2).on(self.plate.bottom), 4 * mm, cut=True)


def test_a_side_open_slot_is_read_along_its_better_axis_and_its_blind_ends_corners_are_reported():
    """T11 I2: the blind end is a wall of a 5 deep slot along +z, not the floor of a 35 deep pocket along +x; cut along
    +x as a floor's edge its corners need 35mm of reach in its 8mm opening (4.4 x), so they stay sharp corners along +z."""
    assert _found(OpenEnd, "cnc-pocket-depth")[1] == []
    _, [d] = _found(OpenEnd, "cnc-inside-corner")
    assert d.level == "error" and "a sharp inside corner along +z, 5.0mm deep (2 corners)" in d.message, d.message
    assert "along +x it needs 35.0mm of reach in a 8.00mm opening: 4.4 x" in d.message, d.message


def test_a_blind_end_cut_along_the_side_counts_that_setup():
    """The feasibility study's verdict 6: a corner dropped as a floor edge for +x needs the +x setup (without it +z and
    -z reach every face: the blind end is a wall along +z)."""
    assert _found(OpenEndShort, "cnc-inside-corner")[1] == []
    _, [d] = _found(OpenEndShort, "cnc-setups")
    assert "machined in 3 setups (+z, -z, +x)" in d.message, d.message
    assert "+x slot (3 faces)" in d.message, d.message  # H2 (stuck point 5): the blind end's floor edges need +x


class AdjustSlot(_Cnc):  # an M5 adjustment slot through a 12mm plate: its ends r2.75, half a turn each
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 12 * mm)
        self.slot = Extrude(Sketch.slot(20 * mm, 5.5 * mm).on(self.plate.top), 12 * mm, cut=True)


class Bore(_Cnc):  # a Ø4 bore 20 deep cut by Extrude: 5 x its width
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 25 * mm)
        self.bore = Extrude(Sketch.circle(2 * mm).on(self.plate.top), 20 * mm, cut=True)


def test_slot_ends_and_bores_are_not_corners_the_depth_rule_owns_them():
    """T11 I3: a concave cylinder of half a turn or more is a slot's end or a bore, never rounded wider than its width:
    one cause, one message."""
    assert _found(AdjustSlot, "cnc-inside-corner")[1] == []
    result = build(Bore(), CNC)
    found = [d for d in result.diagnostics if d.code in ("cnc-inside-corner", "cnc-pocket-depth")]
    assert [d.code for d in found] == ["cnc-pocket-depth"], [d.message for d in found]
    assert "a pocket 20.0mm deep along +z and 4.00mm wide (its own diameter" in found[0].message


class Fillet2(_Cnc):  # r2 corners in a 6 deep pocket: exactly Hubs' depth/3
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(30, 16, 2).on(self.plate.top), 6 * mm, cut=True)


def test_a_corner_exactly_at_a_third_of_its_depth_passes():
    """T11 m2: the depth is the cylinder's own height, not its box's (which the tolerance enlarges)."""
    assert _found(Fillet2, "cnc-inside-corner")[1] == []


class Notch(_Cnc):  # a closed 2.5 x 10 slot 8 deep with sharp corners: r ≥ 8/3 cannot fit in it
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.notch = Extrude(rect_at(2.5, 10, 0, 0).on(self.plate.top), 8 * mm, cut=True)


def test_a_sharp_corner_too_narrow_to_round_names_a_full_round_end():
    """A fix that works: where the cavity is narrower than twice the radius asked, round the end fully (a slot)."""
    _, [d] = _found(Notch, "cnc-inside-corner")
    assert "round it to r ≥ 2.67mm" in d.message and "narrower than 5.33mm" in d.message, d.message
    assert "Sketch.slot" in d.message, d.message


def test_stock_past_30mm_is_cast_plate_on_gleichs_grid():
    """T11 m4: Gleich's C250 runs 35, 40, 50, 60, 70 and 80mm (the research)."""
    from aicad.kits.machining import cnc_rules

    assert cnc_rules.stock_for(32.0) == ("faced from cast plate", 35.0)
    assert cnc_rules.stock_for(40.0) == ("cast plate", 40.0)
    assert cnc_rules.stock_for(78.0) == ("a block past Gleich's cast plate (80mm), faced to", 81.0)


class UnderLip(_Cnc):  # a 20 x 10 opening over a 30 x 10 floor 12 deep: the floor half under a lip, half open
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 20 * mm)
        self.mouth = Extrude(rect_at(20, 4, -5, 0).on(self.plate.top), 8 * mm, cut=True)
        self.level = Datum.offset(self.origin, 12 * mm)
        self.cave = Extrude(rect_at(30, 4, 0, 0).on(self.level), 8 * mm, cut=True)


def test_a_floor_partly_under_a_lip_is_still_a_floor():
    """T11 m5: a floor is one some of whose samples (of 5 x 5) leave along its axis, as the study read it."""
    body = _body(UnderLip)
    assert any(k == 0 and abs(h - 4.0) < 1e-3 for _, k, h, _ in B.floors(body)), B.floors(body)


# --- Batch F2 (fix-F-rereview I1, I2, m1-m3): a cavity's own walls, a bore's whole surface, both axes, the boundary --


def _legs(part, length=80):  # plan-L: leg A along x (y 0..20, 10 tall), leg B along y at x 0..20, 60 tall from z 0
    part.a = Box(length * mm, 20 * mm, 10 * mm).at(length / 2 * mm, 10 * mm, 0 * mm)
    part.b = Box(20 * mm, 80 * mm, 60 * mm).at(10 * mm, 40 * mm, 0 * mm)


class PlanL(_Cnc):  # a 6 wide slot 3 deep across leg A, open at both ends, 30mm from leg B's inner face (x 20)
    def build(self):
        _legs(self)
        self.slot = Extrude(rect_at(6, 40, 13, 0).on(self.a.top), 3 * mm, cut=True)


class PlanLOneEnd(_Cnc):  # the same slot open only toward +y, into the L's inside: its blind end faces +y
    def build(self):
        _legs(self)
        self.slot = Extrude(rect_at(6, 20, 13, 6).on(self.a.top), 3 * mm, cut=True)


class PlanU(_Cnc):  # a leg at each end of a 100 long A, the slot between them, 17mm from each
    def build(self):
        _legs(self, 100)
        self.c = Box(20 * mm, 80 * mm, 60 * mm).at(90 * mm, 40 * mm, 0 * mm)
        self.slot = Extrude(rect_at(6, 40, 0, 0).on(self.a.top), 3 * mm, cut=True)


class PlanLNearLeg(_Cnc):  # a 3 wide slot 2mm from leg B's inner face: no Ø16 holder passes the leg, it reads to B's top
    def build(self):
        _legs(self)
        self.slot = Extrude(rect_at(3, 40, -16.5, 0).on(self.a.top), 3 * mm, cut=True)


class NearWallFarTower(_Cnc):  # a 3 wide slot 2mm from a 30 tall wall; a 60 tall tower 50mm away doesn't bound it
    def build(self):
        self.base = Box(80 * mm, 40 * mm, 10 * mm)
        self.wall = Box(10 * mm, 40 * mm, 30 * mm).at(-35 * mm, 0 * mm, 10 * mm)
        self.tower = Box(10 * mm, 10 * mm, 60 * mm).at(30 * mm, 0 * mm, 10 * mm)
        self.slot = Extrude(rect_at(3, 20, -26.5, 0).on(self.base.top), 3 * mm, cut=True)


def _depth_along(cls, axis: str) -> float:
    """The depth of the narrowest pocket read along `axis` ("+z")."""
    body = _body(cls)
    got = [g for g in (B.pocket_width(body, f, k, h, top) for f, k, h, top in B.floors(body)
                       if B.AXIS_NAMES[k] == axis) if g is not None]
    return min(got, key=lambda g: g[0])[4]


@pytest.mark.parametrize("cls, axis, depth", [(PlanL, "+z", 3.0), (PlanLOneEnd, "+z", 3.0), (PlanLOneEnd, "+y", 14.0),
                                              (PlanU, "+z", 3.0), (PlanLNearLeg, "+z", 53.0),
                                              (NearWallFarTower, "+z", 33.0)])
def test_a_cavitys_depth_comes_from_its_own_walls_never_one_that_does_not_enclose_it(cls, axis, depth):
    """F2 I1: a re-entrant leg rising from below the slot's level (a plan-L, U or T) faced the floor but bounds the
    outside, not the slot: its top read the slot as 53mm deep (74 along +y, open toward it). The rim starts at the
    walls the floor reaches through its own concave edges, then climbs only past what stops a holder over it: a leg
    2mm away (no Ø16 holder passes it), not a tower 50mm off."""
    assert _depth_along(cls, axis) == pytest.approx(depth, abs=1e-3)


@pytest.mark.parametrize("cls", [PlanL, PlanLOneEnd, PlanU])
def test_a_shallow_slot_beside_a_leg_rising_from_below_is_no_pocket_and_no_corner(cls):
    """F2 I1: at 9e19095e a false 53mm pocket warning, at 41460fa8 a false sharp-corner error that failed the build."""
    result = build(cls(), CNC)
    found = [d for d in result.diagnostics if d.code in ("cnc-pocket-depth", "cnc-inside-corner")]
    assert found == [] and result.ok, [d.message for d in found]


def test_a_slot_by_a_leg_no_holder_passes_is_deep_to_that_leg_only():
    """The open slot runs through along y, so its +z reach is named by its floor edges' corner error (T11 I2) and,
    its 20mm run past 4 x its 3mm width (final review I2), by the depth rule as the closed one is: each to the top of
    what stops the holder."""
    _, [d] = _found(PlanLNearLeg, "cnc-inside-corner")
    assert "along +z it needs 53.0mm of reach in a 3.00mm opening: 17.7 x" in d.message, d.message
    _, [d] = _found(PlanLNearLeg, "cnc-pocket-depth")
    assert "a pocket 53.0mm deep along +z and 3.00mm wide" in d.message, d.message
    _, [d] = _found(NearWallFarTower, "cnc-pocket-depth")
    assert "a pocket 33.0mm deep along +z and 3.00mm wide" in d.message, d.message


class Collar(_Cnc):  # a split collar: a Ø10 bore through 20, a 1mm slit from it to the +y edge
    def build(self):
        self.p = Box(40 * mm, 40 * mm, 20 * mm)
        self.bore = Extrude(Sketch.circle(5 * mm).on(self.p.top), 20 * mm, cut=True)
        self.slit = Extrude(rect_at(1, 20, 0, 10).on(self.p.top), 20 * mm, cut=True)


class KeyedBore(_Cnc):  # a Ø10 bore through 20 with a 3 wide keyway 1.5 deep along it
    def build(self):
        self.p = Box(40 * mm, 40 * mm, 20 * mm)
        self.bore = Extrude(Sketch.circle(5 * mm).on(self.p.top), 20 * mm, cut=True)
        self.key = Extrude(rect_at(3, 3, 0, 5).on(self.p.top), 20 * mm, cut=True)


@pytest.mark.parametrize("cls", [Collar, KeyedBore])
def test_a_bore_interrupted_along_its_length_is_never_a_corner(cls):
    """F2 I2: the slit or the keyway splits the bore into faces of 4.61 and 1.47 rad (4.41 and 1.27); the small one
    read as a fillet r5 under 6.67mm, a fix that cannot be met. The half-turn test takes the whole cylindrical surface:
    every concave face on one axis and radius, over the same height."""
    body = _body(cls)
    bore = [f for f in body.faces if f.kind == "cyl" and f.concave]
    assert len(bore) == 2 and min(B._span(f) for f in bore) < math.pi, [B._span(f) for f in bore]
    assert all(B._turn(body, f) == pytest.approx(sum(B._span(g) for g in bore)) for f in bore)
    assert not [c for c in B.corners(body) if c[0] > 0], B.corners(body)
    result = build(cls(), CNC)
    assert not [d for d in result.diagnostics if d.code == "cnc-inside-corner" and ".bore." in d.message]


def test_a_keyways_own_square_corners_are_still_sharp():
    _, [d] = _found(KeyedBore, "cnc-inside-corner")
    assert d.level == "error" and "keyed_bore.key." in d.message and "a sharp inside corner along +z" in d.message


class SideOpenDeepLong(_Cnc):  # a 4 wide slot 20 deep, open at +x, 30 long in the part: deep along +z and along +x
    def build(self):
        self.b = Box(60 * mm, 40 * mm, 30 * mm)
        self.slot = Extrude(rect_at(34, 4, 17, 0).on(self.b.top), 20 * mm, cut=True)


def test_a_pocket_failing_along_two_axes_names_both_the_better_first():
    """F2 m1: along +z 20mm deep in 4mm (5.0 x), along +x 30mm (7.5 x): the setup a machinist would use first, and the
    other named, not the worse alone."""
    _, [d] = _found(SideOpenDeepLong, "cnc-pocket-depth")
    assert ": a pocket 20.0mm deep along +z and 4.00mm wide (across its walls (a double normal)): 5.0 x its width" \
        in d.message, d.message
    assert "along +x it is 30.0mm deep and 4.00mm wide: 7.5 x" in d.message, d.message
    assert d.measured == "5.0 x width"


class Exact4(_Cnc):  # a closed round-ended slot 6 wide and 24 deep: exactly Hubs' 4 x
    def build(self):
        self.p = Box(60 * mm, 40 * mm, 30 * mm)
        self.s = Extrude(Sketch.slot(30 * mm, 6 * mm).on(self.p.top), 24 * mm, cut=True)


def test_a_pocket_exactly_four_times_its_width_passes():
    """F2 m2 (T11 m2's class, for depth): the rim from the walls' exact tops, not their tolerance-enlarged boxes."""
    assert _found(Exact4, "cnc-pocket-depth")[1] == []
    assert _found(type("E", (Exact4,), {"shop": "self"}), "cnc-pocket-depth")[1] == []
    assert _depth_along(Exact4, "+z") == pytest.approx(24.0, abs=1e-9)


def test_a_cut_through_the_part_is_said_to_be_unread_not_halved():
    """F2 m3: "from both faces it halves the reach" doesn't hold where half is still over 4 x (a 3mm slot through
    40mm is 6.7 x from each face): said as a limitation."""
    from aicad.lints import lints

    text = lints()["cnc-pocket-depth"].measures
    assert "halves the reach" not in text and "not read" in text, text
    assert "halves the reach" not in B.__doc__ and "not depth-checked" in B.__doc__


# --- Batch H2 (final review I2): a channel through the part, its floor filleted or fully round ----------------------


def rounded_at(w, h, r, x0, y0):
    """A w x h rectangle centred at (x0, y0), each corner rounded to r (face coordinates)."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=((x0 - x) * mm, (y0 - y) * mm)).line_to(((x0 + x) * mm, (y0 - y) * mm)).fillet(r * mm)
            .line_to(((x0 + x) * mm, (y0 + y) * mm)).fillet(r * mm).line_to(((x0 - x) * mm, (y0 + y) * mm))
            .fillet(r * mm).close(fillet=r * mm))


def u_at(w, top, centre):
    """A U of width w: its round bottom's centre at v = centre, its sides up past `top` (face coordinates)."""
    r = w / 2
    return (Sketch.path(start=(-r * mm, top * mm)).line_to((-r * mm, centre * mm))
            .arc_to((r * mm, centre * mm), centre=(0 * mm, centre * mm)).line_to((r * mm, top * mm)).close())


class DeepFilletChannel(_Cnc):  # 3 wide, 20 deep (z 10..30), r1 floor fillets, through the part along x (60)
    def build(self):
        self.b = Box(60 * mm, 40 * mm, 30 * mm)
        self.c = Extrude(rounded_at(3, 40, 1, 0, 15).on(self.b.right), 60 * mm, cut=True)


class SharpThroughChannel(_Cnc):  # the same channel with sharp floor corners
    def build(self):
        self.b = Box(60 * mm, 40 * mm, 30 * mm)
        self.c = Extrude(rect_at(80, 3, 0, 0).on(self.b.top), 20 * mm, cut=True)


class FilletGroove(_Cnc):  # 10 wide, 5 deep, r1 floor fillets, through along x (100): 0.5 x, clean as its sharp twin
    def build(self):
        self.b = Box(100 * mm, 40 * mm, 15 * mm)
        self.c = Extrude(rounded_at(10, 20, 1, 0, 12.5).on(self.b.right), 100 * mm, cut=True)


class FullRound(_Cnc):  # 3 wide, a full round bottom (r1.5, its lowest line at z 10), 20 deep, through along x
    def build(self):
        self.b = Box(60 * mm, 40 * mm, 30 * mm)
        self.c = Extrude(u_at(3, 25, -3.5).on(self.b.right), 60 * mm, cut=True)


class ShallowArc(_Cnc):  # a 5 wide groove 2 deep through along x, its bottom an r2.5 arc under half a turn (the fuzz's)
    def build(self):
        self.b = Box(60 * mm, 40 * mm, 30 * mm)
        self.c = Extrude(u_at(5, 20, 15.5).on(self.b.right), 60 * mm, cut=True)


class ShortThrough(_Cnc):  # a 3 wide slot 20 deep through a 10mm lug along x: cut along x it is 3.3 x, within 4 x
    def build(self):
        self.b = Box(10 * mm, 40 * mm, 30 * mm)
        self.c = Extrude(rect_at(20, 3, 0, 0).on(self.b.top), 20 * mm, cut=True)


SELF = Profile(process="cnc", material="aluminium_6061", sections={"cnc": {"shop": "self"}})


@pytest.mark.parametrize("cls", [DeepFilletChannel, FullRound, SharpThroughChannel])
def test_a_deep_channel_through_the_part_reads_its_depth_along_its_floors_axis(cls):
    """Final review I2: a through run along x never machines a 3 x 20 channel within 4 x (60mm of reach in a 3mm
    opening), so the floor is read along its own axis: 20mm in 3mm, 6.7 x. The full round bottom has no planar floor;
    its lowest line is one."""
    _, [d] = _found(cls, "cnc-pocket-depth")
    assert d.level == "warning" and ": a pocket 20.0mm deep along +z and 3.00mm wide" in d.message, d.message
    assert "6.7 x its width" in d.message, d.message
    _, [d] = _found(cls, "cnc-pocket-depth", SELF)
    assert d.level == "error", d.message


@pytest.mark.parametrize("cls", [DeepFilletChannel, FilletGroove, FullRound, ShallowArc])
def test_a_through_channels_floor_fillets_are_its_floors_edges_never_an_impossible_corner(cls):
    """Final review I2: each r1 floor fillet read as a corner along x, 60mm (100mm) deep, "round it to r ≥ 20mm" (33.33)
    in a 3mm (10mm) channel; under shop "self" an error no design meets. A fillet beside a floor reached along its own
    axis is that floor's edge: its setup counts, and the depth rule grades the floor. A shallow arc (under half a
    turn, the fuzz's w 5, h 2) is a round bottom's floor, never a corner "r ≥ 20mm"."""
    for profile in (CNC, SELF):
        _, found = _found(cls, "cnc-inside-corner", profile)
        assert found == [], [d.message for d in found]


def test_a_filleted_groove_reads_as_its_sharp_twin_does():
    assert _found(FilletGroove, "cnc-pocket-depth")[1] == []
    body = _body(FilletGroove)
    assert (0,) in B.required_setups(body), B.required_setups(body)  # the floor's edges need the +z setup


def test_a_short_through_slot_is_cut_along_its_run_within_the_rule():
    """The through run along x counts only where it is within 4 x the pocket's width (10mm in 3mm here)."""
    assert _found(ShortThrough, "cnc-pocket-depth")[1] == []


def test_a_thin_rim_no_grid_point_lands_on_is_reached():
    class Tray(_Cnc):  # its top is a ring 2mm wide round a 196 x 196 pocket
        def build(self):
            self.block = Box(200 * mm, 200 * mm, 12 * mm)
            self.pocket = Extrude(rounded_rect(196, 196, 8).on(self.block.top), 5 * mm, cut=True)

    result, found = _found(Tray, "cnc-undercut")
    assert result.built is not None and found == []
