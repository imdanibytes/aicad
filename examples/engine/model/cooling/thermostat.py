"""The thermostat and its housing on the head's rear face, over the exhaust water gallery's mouth: the housing
(EN AC-42100 sand cast, its chamber cored) carries the gallery's Ø12 on through its neck (an O-ring face gland round
the mouth on the head), the thermostat's chamber, and the outlet spigot to the radiator along +x. The thermostat
(a wax element, 88C, drawn open): its flange seated on the chamber's step, its bridge and pellet in the chamber. In
the engine's axes."""
from aicad import M6, Extrude, Fillet, Holes, Part, Revolve, Sketch, deg, hole, mm
from aicad.kits import fluid
from model.cooling.dims import (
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

STAT_GLAND = fluid.Gland(fluid.oring(15.5 * mm, 2 * mm), "face", 19 * mm)
DRAFT = 1.5             # the pattern's draft (deg)
FILLET = 3.0



class ThermostatHousing(Part):
    process = "cast"
    material = "aluminium_a356"
    pull_direction = (1, 0, 0)

    def build(self):
        back = auto(self, STAT_BACK, 0, 0, "+x")
        self.body = Extrude(Sketch.polygon(points=[(y * mm, z * mm) for y, z in STAT_OUTLINE]).on(back),
                            STAT_BODY * mm, taper=DRAFT * deg)
        end = STAT_BACK + STAT_BODY
        self.spigot = Extrude(Sketch.circle(SPIGOT[0] / 2 * mm).on(auto(self, end, 0, 0, "+x"),
                                                                     offset=(STAT_Y * mm, STAT_Z * mm)),
                              STAT_OUT * mm, taper=DRAFT * deg)
        self.spigot_root = Fillet(FILLET * mm, edges_between=(self.spigot.side, self.body.end))
        self.neck = Holes(WATER_D * mm, depth=STAT_NECK * mm).through(auto(self, STAT_BACK, STAT_Y, STAT_Z, "-x"))
        self.chamber = Extrude(Sketch.circle(STAT_CHAMBER / 2 * mm).on(auto(self, STAT_BACK + STAT_BODY - 4, 0, 0, "+x"),
                                                                       offset=(STAT_Y * mm, STAT_Z * mm)),
                               (STAT_BODY - STAT_NECK - 4) * mm, cut=True)
        self.chamber_roof = Fillet(FILLET * mm, edges_between=(self.chamber.side, self.chamber.start))
        self.outlet = Holes(SPIGOT[1] * mm).through(auto(self, end + STAT_OUT, STAT_Y, STAT_Z, "+x"))
        self.gland = Revolve(STAT_GLAND.section(0 * mm).on(axial(self, '-x', STAT_BACK, STAT_Y, STAT_Z)), cut=True)
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (end, 0, 0), "+x",
            [(end, y, z) for y, z in STAT_BOLTS])
        self.bolt_holes = Holes(hole.clearance(M6), at=bolt_holes_at_o).through(bolt_holes_at_f)
        self.machined(self.body.start, self.gland, self.chamber.end)  # the thermostat's seat, faced
        self.cored(self.chamber, self.chamber_roof, core="thermostat's chamber")
        self.allow("hole-edge", on=self.outlet, reason="the outlet's bore opens into the chamber by design")
        self.port("mouth", auto(self, end + STAT_OUT, STAT_Y, STAT_Z, "+x"))

    @property
    def designation(self) -> str:
        return "thermostat housing, EN AC-42100"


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
