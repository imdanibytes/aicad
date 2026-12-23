"""The thermostat and its housing on the head's rear face, over the exhaust water gallery's mouth: the housing
(EN AC-42100 sand cast, its chamber cored) carries the gallery's Ø12 on through its neck (an O-ring face gland round
the mouth on the head) into the thermostat's chamber, open at its far end for the seat to be faced and the thermostat
dropped in; the cover, on the same two bolts, closes it and carries the outlet spigot to the radiator along +x. The
thermostat (a wax element, 88C, drawn open): its flange seated on the chamber's floor, its bridge and pellet in the
chamber. In the engine's axes."""
from aicad import M6, Extrude, Fillet, Holes, Part, Revolve, Sketch, deg, hole, mm
from aicad.kits import fluid
from model.cooling.dims import (
    COVER_T,
    SPIGOT,
    STAT_BACK,
    STAT_BODY,
    STAT_BOLTS,
    STAT_CHAMBER,
    STAT_NECK,
    STAT_OUT,
    STAT_OUTLINE,
    STAT_Y,
    STAT_Z,
)
from model.frames import auto, axial, pattern
from model.head.dims import WATER_D

STAT_GLAND = fluid.Gland(fluid.oring(15.5 * mm, 2 * mm), "face", 19.2 * mm)
COVER_GLAND = fluid.Gland(fluid.oring(41 * mm, 2 * mm), "face", 44 * mm)
COVER_AT = STAT_BACK + STAT_BODY
DRAFT = 1.5             # the pattern's draft (deg)
FILLET = 3.0



class ThermostatHousing(Part):
    """The body on the head: the neck, and the chamber open to the cover, the thermostat's seat faced at its bottom."""

    process = "cast"
    material = "aluminium_a356"
    pull_direction = (1, 0, 0)

    def build(self):
        self.body = _block(self, STAT_BACK, STAT_BODY)
        self.neck = Holes(WATER_D * mm, depth=STAT_NECK * mm).through(auto(self, STAT_BACK, STAT_Y, STAT_Z, "-x"))
        self.chamber = Extrude(_round(self, COVER_AT, STAT_CHAMBER), (STAT_BODY - STAT_NECK) * mm, cut=True)
        self.gland = Revolve(STAT_GLAND.section(0 * mm).on(axial(self, '-x', STAT_BACK, STAT_Y, STAT_Z)), cut=True)
        self.bolt_holes = _bolt_holes(self, COVER_AT)
        self.machined(self.body.start, self.body.end, self.gland, self.chamber.end)  # its joints, and the seat
        self.cored(self.chamber, core="thermostat's chamber")

    @property
    def designation(self) -> str:
        return "thermostat housing, EN AC-42100"


class OutletCover(Part):
    """The cover over the chamber, the outlet's spigot on it, an O-ring in its face: the thermostat goes in under it."""

    process = "cast"
    material = "aluminium_a356"
    pull_direction = (1, 0, 0)

    def build(self):
        end = COVER_AT + COVER_T
        self.body = _block(self, COVER_AT, COVER_T)
        self.spigot = Extrude(_round(self, end, SPIGOT[0]), (STAT_OUT - COVER_T) * mm, taper=DRAFT * deg)
        self.spigot_root = Fillet(FILLET * mm, edges_between=(self.spigot.side, self.body.end))
        self.outlet = Holes(SPIGOT[1] * mm).through(auto(self, COVER_AT + STAT_OUT, STAT_Y, STAT_Z, "+x"))
        self.gland = Revolve(COVER_GLAND.section(0 * mm).on(axial(self, '-x', COVER_AT, STAT_Y, STAT_Z)), cut=True)
        self.bolt_holes = _bolt_holes(self, end)
        self.machined(self.body.start, self.gland)
        self.port("mouth", auto(self, COVER_AT + STAT_OUT, STAT_Y, STAT_Z, "+x"))

    @property
    def designation(self) -> str:
        return "thermostat outlet cover, EN AC-42100"


def _block(part, x: float, t: float) -> Extrude:
    """The outline the two castings share, `t` thick from `x`."""
    return Extrude(Sketch.polygon(points=[(y * mm, z * mm) for y, z in STAT_OUTLINE]).on(auto(part, x, 0, 0, "+x")),
                   t * mm, taper=DRAFT * deg)


def _round(part, x: float, d: float) -> Sketch:
    return Sketch.circle(d / 2 * mm).on(auto(part, x, 0, 0, "+x"), offset=(STAT_Y * mm, STAT_Z * mm))


def _bolt_holes(part, x: float) -> Holes:
    face, at = pattern(part, "bolt_holes_at", (x, 0, 0), "+x", [(x, y, z) for y, z in STAT_BOLTS])
    return Holes(hole.clearance(M6), at=at).through(face)


class Thermostat(Part):
    """A wax thermostat, 88C, drawn open: its flange ring on the chamber's step, a bridge across it and the pellet."""

    process = "none"
    material = "steel"

    def build(self):
        x0 = STAT_BACK + STAT_NECK
        at = auto(self, x0, 0, 0, "+x")
        self.flange = Extrude(Sketch.circle(STAT_CHAMBER / 2 * mm).on(at, offset=(STAT_Y * mm, STAT_Z * mm)), 2 * mm)
        self.opening = Extrude(Sketch.circle(11 * mm).on(auto(self, x0 + 2, 0, 0, "+x"), offset=(STAT_Y * mm, STAT_Z * mm)), 2 * mm, cut=True)
        self.bridge = Extrude(Sketch.rect(24 * mm, 4 * mm).on(auto(self, x0 + 2, 0, 0, "+x"),
                                                              offset=(STAT_Y * mm, STAT_Z * mm)), 2 * mm)
        self.pellet = Extrude(Sketch.circle(7 * mm).on(auto(self, x0 + 4, 0, 0, "+x"), offset=(STAT_Y * mm, STAT_Z * mm)),
                              12 * mm)

    @property
    def designation(self) -> str:
        return "thermostat, wax element, opens 88C"
