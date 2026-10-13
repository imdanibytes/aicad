"""Machined-part fixtures with known answers, built with aicad's own API (process cnc, 6061), for the R2 B-rep lint
feasibility probe (pocket width, inside-corner radius, wall thickness, undercuts).

Each fixture: the part class and `truth`:
- `pockets`: one record per pocket floor level the lints should read, keyed by the setup direction `d` (the
  direction the cutter comes from: a floor's outward normal) and `floor` (the floor's height along d):
  - `w`: the narrowest width a cutter must pass (the shortest chord across the cavity just above the floor that is
    normal to the walls at both ends, a reflex corner counting with its normal cone: the bottleneck),
  - `w_ins`: the diameter of the largest circle inside the cavity just above the floor (what an inward offset of
    the floor outline "survives": spec §6's literal definition),
  - `r`: the smallest vertical inside-corner radius among the pocket's walls (0 = sharp; None = no inside corner),
  - `depth`: the floor's depth below the part's top along d,
  - `open`: the cavity runs out of the part's side (a slot open at its ends),
  - `through`: a cut-out with no floor (floor = mid-height, read from a slice).
- `wall`: the thinnest wall (opposed faces with material between, curved walls included).
- `undercut`: some face is reachable from none of the six setup directions by spec §6's ray rule.

Every number is computed by hand from the dimensions written in each class (the formula is in the comment); w_ins
for F07, F09, F11 and F28 is solved in the comment (largest circle tangent to the walls and the island or corners).
Plates are Box(60, 40, t): x in [-30, 30], y in [-20, 20], z in [0, t] unless stated.
"""
import math

from aicad import *  # noqa: F401,F403
from aicad import hole
from aicad import Box, Cylinder, Datum, Extrude, Fillet, Holes, Part, Sketch, deg, mm, xyz, M5


def rounded_rect(w, h, r, x0=0.0, y0=0.0):
    """A w x h rectangle centred on (x0, y0) (mm floats), its corners r round (the machining-parts example)."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=((x0 - x) * mm, (y0 - y) * mm)).line_to(((x0 + x) * mm, (y0 - y) * mm)).fillet(r * mm)
            .line_to(((x0 + x) * mm, (y0 + y) * mm)).fillet(r * mm)
            .line_to(((x0 - x) * mm, (y0 + y) * mm)).fillet(r * mm).close(fillet=r * mm))


def rect_at(w, h, x0, y0):
    """A w x h sharp rectangle centred on (x0, y0) (mm floats), as a closed path."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=((x0 - x) * mm, (y0 - y) * mm)).line_to(((x0 + x) * mm, (y0 - y) * mm))
            .line_to(((x0 + x) * mm, (y0 + y) * mm)).line_to(((x0 - x) * mm, (y0 + y) * mm)).close())


class _Cnc(Part):
    process = "cnc"
    material = "aluminium_6061"


Z = (0.0, 0.0, 1.0)


class F01RectSharp(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 6 * mm, cut=True)


class F02RectFillet4(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(30, 16, 4).on(self.plate.top), 6 * mm, cut=True)


class F03RectFillet1Deep(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(30, 16, 1).on(self.plate.top), 10 * mm, cut=True)


class F04Slot(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.slot = Extrude(Sketch.slot(30 * mm, 8 * mm).on(self.plate.top), 5 * mm, cut=True)


class F05OpenSlot(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.slot = Extrude(Sketch.rect(80 * mm, 8 * mm).on(self.plate.top), 5 * mm, cut=True)


class F06Stepped(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.upper = Extrude(rounded_rect(40, 24, 3).on(self.plate.top), 3 * mm, cut=True)
        self.lower = Extrude(rounded_rect(20, 10, 2).on(self.upper.end), 5 * mm, cut=True)


class F07IslandRect(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Box(16 * mm, 10 * mm, 6 * mm).at(0 * mm, 0 * mm, 9 * mm)


class F08Annulus(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 50 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.circle(20 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Cylinder(10 * mm, 6 * mm).at(0 * mm, 0 * mm, 9 * mm)


class F09IslandOffCentre(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.island = Cylinder(5 * mm, 6 * mm).at(8 * mm, 3 * mm, 9 * mm)


class F10LUnion(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.arm = Extrude(rect_at(30, 8, -10, -8).on(self.plate.top), 5 * mm, cut=True)      # x -25..5, y -12..-4
        self.block = Extrude(rect_at(20, 24, 5, 0).on(self.plate.top), 5 * mm, cut=True)     # x -5..15, y -12..12


class F11Cross(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.across = Extrude(Sketch.rect(36 * mm, 8 * mm).on(self.plate.top), 5 * mm, cut=True)
        self.along = Extrude(Sketch.rect(8 * mm, 28 * mm).on(self.plate.top), 5 * mm, cut=True)


class F12Misaligned(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.left = Extrude(rect_at(20, 16, -10, 0).on(self.plate.top), 5 * mm, cut=True)     # y -8..8
        self.right = Extrude(rect_at(20, 16, 10, 1).on(self.plate.top), 5 * mm, cut=True)     # y -7..9


class F13Window(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.window = Extrude(rounded_rect(30, 16, 3).on(self.plate.top), 15 * mm, cut=True)


class F14ThinBetween(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.a = Extrude(rect_at(20, 20, -10.3, 0).on(self.plate.top), 8 * mm, cut=True)      # x -20.3..-0.3
        self.b = Extrude(rect_at(20, 20, 10.3, 0).on(self.plate.top), 8 * mm, cut=True)       # x 0.3..20.3


class F15ThinOutside(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rect_at(20, 20, 19.3, 0).on(self.plate.top), 8 * mm, cut=True)  # x 9.3..29.3


class F16ThinFloor(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 14.5 * mm, cut=True)


class F17CurvedThin(_Cnc):
    def build(self):
        self.disc = Cylinder(16 * mm, 10 * mm)
        self.pocket = Extrude(Sketch.circle(15.2 * mm).on(self.disc.top), 6 * mm, cut=True)


class F18TSlotBlind(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 20 * mm)
        self.neck = Extrude(Sketch.rect(40 * mm, 6 * mm).on(self.plate.top), 5 * mm, cut=True)      # z 15..20
        self.level = Datum.offset(self.origin, 15 * mm)
        self.head = Extrude(Sketch.rect(40 * mm, 14 * mm).on(self.level), 6 * mm, cut=True)          # z 9..15


class F19TSlotThrough(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 20 * mm)
        self.neck = Extrude(Sketch.rect(80 * mm, 6 * mm).on(self.plate.top), 5 * mm, cut=True)
        self.level = Datum.offset(self.origin, 15 * mm)
        self.head = Extrude(Sketch.rect(80 * mm, 14 * mm).on(self.level), 6 * mm, cut=True)


class F20Dovetail(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.top), 6 * mm, cut=True, taper=-10 * deg)


class F21Counterbore(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.screw = Holes(hole.clearance(M5, seat="counterbore"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)


class F22SidePocket(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(16 * mm, 8 * mm).on(self.plate.right), 5 * mm, cut=True)


class F23FloorFillet(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 6 * mm, cut=True)
        self.floor_round = Fillet(2 * mm, edges_between=(self.pocket.end, self.pocket.side))


DOG = 3 / math.sqrt(2) - 0.05   # a dog-bone's centre this far in from the corner along x and y: R/sqrt(2), the corner
                                # just inside the Ø6 relief (0.07mm)


class F24DogBone(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(30 * mm, 16 * mm).on(self.plate.top), 6 * mm, cut=True)
        for i, (sx, sy) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
            setattr(self, f"relief{i}", Extrude(Sketch.circle(3 * mm).on(
                self.plate.top, offset=(sx * (15 - DOG) * mm, sy * (8 - DOG) * mm)), 6 * mm, cut=True))


class F25MixedCorners(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        outline = (Sketch.path(start=(-15 * mm, -8 * mm)).line_to((15 * mm, -8 * mm)).fillet(4 * mm)
                   .line_to((15 * mm, 8 * mm)).fillet(4 * mm).line_to((-15 * mm, 8 * mm)).fillet(4 * mm).close())
        self.pocket = Extrude(outline.on(self.plate.top), 6 * mm, cut=True)


class F26NarrowDeep(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 25 * mm)
        self.slot = Extrude(Sketch.rect(30 * mm, 4 * mm).on(self.plate.top), 20 * mm, cut=True)


class F27Round(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.circle(10 * mm).on(self.plate.top), 8 * mm, cut=True)


class F28IslandRounded(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(rounded_rect(40, 30, 5).on(self.plate.top), 6 * mm, cut=True)
        self.island = Extrude(rounded_rect(16, 10, 2).on(self.pocket.end), 6 * mm)


class F29BottomPocket(_Cnc):
    def build(self):
        self.plate = Box(60 * mm, 40 * mm, 15 * mm)
        self.pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.plate.bottom), 4 * mm, cut=True)


def P(floor, w, w_ins, r, depth, d=Z, open=False, through=False, note=""):
    return dict(d=d, floor=floor, w=w, w_ins=w_ins, r=r, depth=depth, open=open, through=through, note=note)


# w_ins solutions (largest circle, centre (cx, cy), radius R, in the cavity's +x+y corner region):
# (each checked by truth_numeric.py, a brute force over exact distance functions)
# F07: tangent to x=20, y=15 and the island corner (8, 5): (12-R)^2 + (10-R)^2 = R^2 -> R = 22 - sqrt(240) = 6.508,
#      w_ins = 13.016 (a circle in the ring's corner is wider than either gap)
# F09: the free side x < 3 (island x 3..13): tangent to x=-20 and both y walls bounds R by 11.5 there; the island
#      (centre (8, 3), r 5) lets it move: solved numerically in truth_numeric.py (w_ins = 24.077 at (-7.96, -2.96))
# F11: the centre (0, 0) is 4*sqrt(2) from the four reflex corners (+-4, +-4): w_ins = 8*sqrt(2) = 11.314
# F28: tangent to x=20, y=15 (the r5 corner does not bind for R >= 5) and the island's r2 corner at (6, 3):
#      (14-R)^2 + (12-R)^2 = (R+2)^2 -> R = 28 - sqrt(448) = 6.834, w_ins = 13.668
FIXTURES = {
    "F01_rect_sharp": (F01RectSharp, dict(pockets=[P(9, 16, 16, 0, 6)], wall=9, undercut=False)),
    "F02_rect_fillet4": (F02RectFillet4, dict(pockets=[P(9, 16, 16, 4, 6)], wall=9, undercut=False)),
    "F03_rect_fillet1_deep": (F03RectFillet1Deep, dict(pockets=[P(5, 16, 16, 1, 10)], wall=5, undercut=False)),
    "F04_slot": (F04Slot, dict(pockets=[P(10, 8, 8, 4, 5)], wall=10, undercut=False)),
    "F05_open_slot": (F05OpenSlot, dict(pockets=[P(10, 8, None, None, 5, open=True,
                                                    note="open both ends: no inside corner; w_ins unbounded")],
                                        wall=10, undercut=False)),
    "F06_stepped": (F06Stepped, dict(pockets=[P(12, 24, 24, 3, 3, note="upper level: the cavity is the whole 40x24"),
                                              P(7, 10, 10, 2, 8)], wall=7, undercut=False)),
    "F07_island_rect": (F07IslandRect, dict(pockets=[P(9, 10, 13.016, 0, 6, note="concentric island: OCCT-048")],
                                            wall=5, undercut=False)),
    "F08_annulus": (F08Annulus, dict(pockets=[P(9, 10, 10, 20, 6, note="concentric circles: OCCT-048")],
                                     wall=5, undercut=False)),
    "F09_island_offcentre": (F09IslandOffCentre, dict(pockets=[P(9, 7, 24.077, 0, 6)], wall=5, undercut=False)),
    "F10_L_union": (F10LUnion, dict(pockets=[P(10, 8, 20, 0, 5)], wall=5, undercut=False)),
    "F11_cross": (F11Cross, dict(pockets=[P(10, 8, 11.314, 0, 5)], wall=6, undercut=False)),
    "F12_misaligned": (F12Misaligned, dict(pockets=[P(10, 15, 16, 0, 5, note="1mm steps: the neck is 15 between "
                                                                            "the reflex corners")],
                                           wall=10, undercut=False)),
    "F13_window": (F13Window, dict(pockets=[P(7.5, 16, 16, 3, 15, through=True)], wall=12, undercut=False)),
    "F14_thin_between": (F14ThinBetween, dict(pockets=[P(7, 20, 20, 0, 8), P(7, 20, 20, 0, 8)], wall=0.6,
                                              undercut=False)),
    "F15_thin_outside": (F15ThinOutside, dict(pockets=[P(7, 20, 20, 0, 8)], wall=0.7, undercut=False)),
    "F16_thin_floor": (F16ThinFloor, dict(pockets=[P(0.5, 16, 16, 0, 14.5)], wall=0.5, undercut=False)),
    "F17_curved_thin": (F17CurvedThin, dict(pockets=[P(4, 30.4, 30.4, 15.2, 6)], wall=0.8, undercut=False)),
    "F18_tslot_blind": (F18TSlotBlind, dict(pockets=[P(9, None, None, None, 11, note="the head's floor, under "
                                                                                     "the neck: an undercut")],
                                            wall=5, undercut=True)),
    "F19_tslot_through": (F19TSlotThrough, dict(pockets=[P(9, None, None, None, 11, open=True,
                                                           note="open ends: reachable along x by the ray rule")],
                                                wall=5, undercut=False)),
    "F20_dovetail": (F20Dovetail, dict(pockets=[P(9, None, None, None, 6, note="walls lean out: undercut")],
                                       wall=None, undercut=True)),
    "F21_counterbore": (F21Counterbore, dict(pockets=[], wall=None, undercut=False,
                                             note="a hole feature: the B-rep lints leave it to the hole lints")),
    "F22_side_pocket": (F22SidePocket, dict(pockets=[P(25, 8, 8, 0, 5, d=(1.0, 0.0, 0.0))], wall=3.5,
                                            undercut=False)),
    "F23_floor_fillet": (F23FloorFillet, dict(pockets=[P(9, 16, 16, 0, 6, note="floor edges r2: not vertical "
                                                                             "corners")], wall=9, undercut=False)),
    "F24_dogbone": (F24DogBone, dict(pockets=[P(9, 6, 16, 3, 6, note="dog-bones: the corners are the Ø6 reliefs, "
                                                                   "each a 6-wide lobe cut to the full depth")],
                                     wall=9, undercut=False)),
    "F25_mixed_corners": (F25MixedCorners, dict(pockets=[P(9, 16, 16, 0, 6)], wall=9, undercut=False)),
    "F26_narrow_deep": (F26NarrowDeep, dict(pockets=[P(5, 4, 4, 0, 20)], wall=5, undercut=False)),
    "F27_round": (F27Round, dict(pockets=[P(7, 20, 20, 10, 8)], wall=7, undercut=False)),
    "F28_island_rounded": (F28IslandRounded, dict(pockets=[P(9, 10, 13.668, 5, 6, note="concentric rounded "
                                                                                       "island: OCCT-048?")],
                                                  wall=5, undercut=False)),
    "F29_bottom_pocket": (F29BottomPocket, dict(pockets=[P(-4, 10, 10, 0, 4, d=(0.0, 0.0, -1.0))], wall=11,
                                                undercut=False)),
}
# wall (thinnest wall, by hand): F01 floor 15-6 = 9 (sides 15, 12); F02 9; F03 floor 5; F04 floor 10 (sides 16,
# ends 15); F05 10; F06 floor under the lower pocket 15-8 = 7 (sides 10 and 8); F07 the pocket's y walls
# (40-30)/2 = 5; F08 the round pocket to the 50-wide plate's y faces (50-40)/2 = 5 (curved to flat); F09 5;
# F10 the arm's -x end -25 to -30 = 5; F11 the along-arm's y ends (40-28)/2 = 6; F12 x ends 10, floor 10;
# F13 y walls (40-16)/2 = 12; F14 0.6 between the pockets; F15 0.7 to the +x face; F16 floor 0.5; F17 16-15.2 = 0.8
# curved; F18 the head's ceiling to the top 20-15 = 5; F19 5; F20 (dovetail) not scored; F21 not scored;
# F22 the pocket (z 3.5..11.5) to top and bottom 3.5; F23 9; F24 the reliefs reach x = 15 - DOG + 3 = 15.879,
# leaving 14.1 at the ends, floor 9; F25 9; F26 floor 5; F27 floor 7; F28 5; F29 the pocket's floor at z = 4 to the
# top 15 - 4 = 11 (sides 20, 15).
