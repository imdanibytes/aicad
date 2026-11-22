"""The sump: a 1.5mm steel pan bent from one blank (`process = "sheet"`): its base, four walls bent up with closed
(overlap) corners and a flange bent out round the top, bolted by M6 through a cork-rubber gasket to the block's
skirt (under its bulkheads) and to the oil pump housing's foot and ledge at the front. In the base a welded drain
nut (M14x1.5) and its plug; in the intake side's wall the dipstick tube's hole. In the engine's axes."""
from aicad import M6, Datum, Extrude, Holes, Part, Sketch, hole, mm, thread
from aicad.kits import sheet
from model.dims import SUMP_Z
from model.frames import auto, pattern
from model.lubrication.dims import (
    DIPSTICK_X,
    DRAIN_X,
    DRAIN_Y,
    FRONT_BOLT_X,
    GASKET_T,
    RIM_FRONT,
    RIM_REAR,
    RIM_SIDE,
    SUMP_BOLT_Y,
    SUMP_BOLTS_X,
    SUMP_FLOOR,
    SUMP_FRONT,
    SUMP_FRONT_BOLTS,
    SUMP_HALF,
    SUMP_REAR,
    SUMP_T,
)

WALL_FRONT, WALL_REAR = SUMP_FRONT + RIM_FRONT, SUMP_REAR - RIM_REAR   # the walls' outer faces
WALL_Y = SUMP_HALF - RIM_SIDE
TOP = SUMP_Z - GASKET_T     # the flange's top face, on the gasket
DIP_Z = -110.0              # the dipstick tube's hole in the intake wall
DRAIN_NUT = (24.0, 10.0)    # the drain nut: across, high


def bolt_points() -> list:
    return [(x, s * SUMP_BOLT_Y) for x in SUMP_BOLTS_X for s in (1, -1)] + [(FRONT_BOLT_X, y)
                                                                            for y in SUMP_FRONT_BOLTS]


class Sump(Part):
    process = "sheet"
    material = "steel"

    def build(self):
        bend = 2 * SUMP_T       # a bend's outside radius past the sheet it bends from (r = t)
        x0, x1 = WALL_FRONT + bend, WALL_REAR - bend
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, SUMP_FLOOR * mm), normal="+z")
        self.base = Extrude(Sketch.rect((x1 - x0) * mm, 2 * (WALL_Y - bend) * mm).on(
            self.plane, offset=((x0 + x1) / 2 * mm, 0 * mm)), SUMP_T * mm)
        h = TOP - SUMP_FLOOR - bend
        self.front_wall = sheet.Flange(self.base.side["-u"], height=h * mm, toward=self.base.end)
        self.rear_wall = sheet.Flange(self.base.side["+u"], height=h * mm, toward=self.base.end)
        self.left_wall = sheet.Flange(self.base.side["-v"], height=h * mm, toward=self.base.end)
        self.right_wall = sheet.Flange(self.base.side["+v"], height=h * mm, toward=self.base.end)
        for a, b, name in ((self.front_wall, self.left_wall, "fl"), (self.front_wall, self.right_wall, "fr"),
                           (self.rear_wall, self.left_wall, "rl"), (self.rear_wall, self.right_wall, "rr")):
            setattr(self, f"corner_{name}", sheet.Corner(a, b))
        for wall, name, rim in ((self.front_wall, "front", RIM_FRONT), (self.rear_wall, "rear", RIM_REAR),
                                (self.left_wall, "left", RIM_SIDE), (self.right_wall, "right", RIM_SIDE)):
            setattr(self, f"{name}_flange", sheet.Flange(wall.end, height=(rim + SUMP_T) * mm, toward=wall.outer))
        self.allow("sheet-bend-order", reason="a sump is deep drawn in one press stroke, not brake bent: the "
                   "walls and the flange are drawn here as the sheet kit's bends (aicad has no drawn process)")
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (0, 0, TOP), '+z',
            [(x, y, TOP) for x, y in bolt_points()])
        self.bolt_holes = Holes(hole.clearance(M6), at=bolt_holes_at_o).through(bolt_holes_at_f)
        self.drain_hole = Holes(15 * mm).through(auto(self, DRAIN_X, DRAIN_Y, SUMP_FLOOR, '-z'))
        self.dipstick_hole = Holes(10 * mm).through(auto(self, DIPSTICK_X, WALL_Y, DIP_Z, '+y'))

    @property
    def designation(self) -> str:
        return f"sump, {SUMP_T:g}mm DC04 steel"


class DrainNut(Part):
    """The drain plug's nut, projection welded on the base's inside over its hole."""

    process = "none"
    material = "steel"

    def build(self):
        z = SUMP_FLOOR + SUMP_T
        self.body = Extrude(Sketch.polygon(6, across_flats=DRAIN_NUT[0] * mm).on(
            auto(self, DRAIN_X, DRAIN_Y, z, '+z')), DRAIN_NUT[1] * mm)
        self.thread = Holes(hole.tapped(thread.metric("M14x1.5"))).through(
            auto(self, DRAIN_X, DRAIN_Y, z, '-z'))

    @property
    def designation(self) -> str:
        return "sump drain nut M14x1.5, weld-on"


class SumpGasket(Part):
    """The sump's gasket: 1mm cork-rubber, the flange's ring, its bolts' holes."""

    process = "none"
    material = "nbr"

    def build(self):
        self.plane_at = at = Datum.frame(at=(0 * mm, 0 * mm, TOP * mm), normal="+z")
        cx = (SUMP_FRONT + SUMP_REAR) / 2
        self.sheet = Extrude(Sketch.rect((SUMP_REAR - SUMP_FRONT) * mm, 2 * SUMP_HALF * mm).on(at, offset=(cx * mm, 0 * mm)),
                             GASKET_T * mm)
        self.top_at = Datum.frame(at=(0 * mm, 0 * mm, (TOP + GASKET_T) * mm), normal="+z")
        self.inside = Extrude(Sketch.rect((WALL_REAR - WALL_FRONT) * mm, 2 * WALL_Y * mm).on(
            self.top_at, offset=((WALL_FRONT + WALL_REAR) / 2 * mm, 0 * mm)), GASKET_T * mm, cut=True)
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (0, 0, TOP), '-z',
            [(x, y, TOP) for x, y in bolt_points()])
        self.bolt_holes = Holes(hole.clearance(M6), at=bolt_holes_at_o).through(bolt_holes_at_f)

    @property
    def designation(self) -> str:
        return "sump gasket, 1mm cork-rubber"
