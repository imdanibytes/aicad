"""The water pump: a cast aluminium housing (EN AC-42100) on a 4mm steel back plate on the block's front face, its
impeller in a 12mm cavity, its shaft (Ø15) in a 6202 in the housing's boss and a DIN 3760 lip seal in its front
wall, its 24-tooth HTD 8M pulley on the cam belt's teeth. The coolant comes in through the inlet
spigot (forward from an ear off the cavity's side, past the belt) and leaves through the plate's outlet hole into
the block's jacket (an O-ring face gland on the block). In the engine's axes."""
import math

from aicad import (
    M6,
    Angle,
    Cylinder,
    Extrude,
    Fillet,
    Holes,
    Part,
    Revolve,
    Sketch,
    deg,
    hole,
    mm,
)
from aicad.kits import fluid, mech
from aicad.kits.mech.catalogue.drive_data import PulleySpec
from model.cooling.dims import (
    BOSS_D,
    BOSS_FRONT,
    CAVITY_D,
    CAVITY_FRONT,
    EAR,
    FLANGE_R,
    HOUSING_BACK,
    IMPELLER,
    IMPELLER_FRONT,
    INLET,
    INLET_FRONT,
    OUTLET,
    OUTLET_D,
    POCKET,
    PUMP_BOLTS,
    PUMP_TEETH,
    PUMP_Y,
    PUMP_Z,
    SHAFT_D,
    SHAFT_FRONT,
    SPIGOT,
    WALL_FRONT,
)
from model.dims import BLOCK_FRONT
from model.frames import auto, axial, pattern
from model.timing.dims import BELT_W

OUTLET_GLAND = fluid.Gland(fluid.oring(20 * mm, 2.5 * mm), "face", 24.5 * mm)
PUMP_PULLEY = mech.htd8m_pulley(PUMP_TEETH, belt=BELT_W * mm, bore=SHAFT_D * mm, name="water pump pulley")
SEAL = "DIN 3760 A 15x26x7"
DRAFT = 1.5             # the die's draft on the cast sides (deg)
FILLET = 3.0            # the cast inside corners' fillets



def rect(box):
    """A (y0, y1, z0, z1) box's sketch, for a frame square to x at the engine's origin."""
    y0, y1, z0, z1 = box
    return Sketch.rect((y1 - y0) * mm, (z1 - z0) * mm), ((y0 + y1) / 2 * mm, (z0 + z1) / 2 * mm)


class WaterPumpHousing(Part):
    process = "cast"
    material = "aluminium_a356"
    pull_direction = (-1, 0, 0)

    def build(self):
        # cast forward from the back face (the parting): each side narrows toward the front by the die's draft
        rear = auto(self, HOUSING_BACK, 0, 0, "-x")   # its (u, v) are the engine's (-y, z)
        self.flange = Extrude(Sketch.circle(FLANGE_R * mm).on(rear, offset=(-PUMP_Y * mm, PUMP_Z * mm)),
                              (HOUSING_BACK - WALL_FRONT) * mm, taper=DRAFT * deg)
        y0, y1, z0, z1 = EAR
        self.ear = Extrude(Sketch.rect((y1 - y0) * mm, (z1 - z0) * mm).on(
            rear, offset=(-(y0 + y1) / 2 * mm, (z0 + z1) / 2 * mm)), (HOUSING_BACK - WALL_FRONT) * mm, taper=DRAFT * deg)
        wall = auto(self, WALL_FRONT, 0, 0, "-x")
        self.boss = Extrude(Sketch.circle(BOSS_D / 2 * mm).on(wall, offset=(-PUMP_Y * mm, PUMP_Z * mm)),
                            (WALL_FRONT - BOSS_FRONT) * mm, taper=DRAFT * deg)
        iy, iz = INLET
        self.spigot = Extrude(Sketch.circle(SPIGOT[0] / 2 * mm).on(wall, offset=(-iy * mm, iz * mm)),
                              (WALL_FRONT - INLET_FRONT) * mm, taper=DRAFT * deg)
        self.ear_top = Fillet(FILLET * mm, edges_between=(self.flange.side, self.ear.side["+v"]))
        self.ear_foot = Fillet(FILLET * mm, edges_between=(self.flange.side, self.ear.side["-v"]))
        self.boss_root = Fillet(FILLET * mm, edges_between=(self.boss.side, self.flange.end))
        self.spigot_root = Fillet(FILLET * mm, edges_between=(self.spigot.side, self.ear.end))
        # the cavity and the inlet's pocket, machined (and cored) from the back face; the spigot's bore into it
        back = auto(self, HOUSING_BACK, PUMP_Y, PUMP_Z, "+x")
        self.cavity = Holes(CAVITY_D * mm, depth=(HOUSING_BACK - CAVITY_FRONT) * mm).through(back)
        py0, py1, pz0, pz1 = POCKET   # a slot milled from the back face, its ends round
        self.pocket = Extrude(Sketch.slot((py1 - py0) * mm, (pz1 - pz0) * mm).on(
            auto(self, HOUSING_BACK, 0, 0, "+x"), offset=((py0 + py1) / 2 * mm, (pz0 + pz1) / 2 * mm)),
            (HOUSING_BACK - CAVITY_FRONT - 2) * mm, cut=True)   # 2 shy of the cavity's floor
        self.spigot_bore = Holes(SPIGOT[1] * mm).through(auto(self, INLET_FRONT, iy, iz, "-x"))
        # the shaft's way: its bearing's bore from the front, the seal's from the cavity, the shaft's hole between
        self.shaft_hole = Holes((SHAFT_D + 1) * mm).through(auto(self, BOSS_FRONT, PUMP_Y, PUMP_Z, "-x"))
        self.bearing_bore = Holes(35 * mm, depth=11 * mm).through(auto(self, BOSS_FRONT, PUMP_Y, PUMP_Z, "-x"))
        self.seal_bore = Holes(26 * mm, depth=7 * mm).through(auto(self, CAVITY_FRONT, PUMP_Y, PUMP_Z, "+x"))
        self.fit(self.bearing_bore, "H7")   # the outer ring's stationary load
        self.fit(self.seal_bore, "H8")      # DIN 3760
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (WALL_FRONT, 0, 0), "-x",
            [(WALL_FRONT, y, z) for y, z in PUMP_BOLTS])
        self.bolt_holes = Holes(hole.clearance(M6), at=bolt_holes_at_o).through(bolt_holes_at_f)
        self.machined(self.flange.start, self.ear.start, self.boss.end, self.cavity, self.pocket)
        self.allow("hole-edge", on=self.cavity, reason="the inlet's pocket, the seal's bore and the shaft's hole open "
                   "into the impeller's cavity by design")
        self.allow("hole-edge", on=self.spigot_bore, reason="the inlet's bore opens into the ear's pocket by design")
        self.port("mouth", auto(self, INLET_FRONT, iy, iz, "-x"))
        self.port("shaft_axis", auto(self, BOSS_FRONT, PUMP_Y, PUMP_Z, "+x"))  # what the pump's shaft turns about

    @property
    def designation(self) -> str:
        return "water pump housing, EN AC-42100 die cast"


class WaterPumpPlate(Part):
    process = "cut"
    material = "steel"

    def build(self):
        at = auto(self, HOUSING_BACK, 0, 0, "+x")
        self.disc = Extrude(Sketch.circle(FLANGE_R * mm).on(at, offset=(PUMP_Y * mm, PUMP_Z * mm)),
                            (BLOCK_FRONT - HOUSING_BACK) * mm)
        sketch, off = rect(EAR)
        self.ear = Extrude(sketch.on(at, offset=off), (BLOCK_FRONT - HOUSING_BACK) * mm)
        oy, oz = OUTLET
        self.outlet = Holes(OUTLET_D * mm).through(auto(self, BLOCK_FRONT, oy, oz, "+x"))
        self.gland = Revolve(OUTLET_GLAND.section(0 * mm).on(axial(self, '+x', BLOCK_FRONT, oy, oz)), cut=True)
        self.allow("cut-profile", on=self.gland, reason="the O-ring's face groove is milled after the plate is cut")
        bolt_holes_at_f, bolt_holes_at_o = pattern(self, "bolt_holes_at", (BLOCK_FRONT, 0, 0), "+x",
            [(BLOCK_FRONT, y, z) for y, z in PUMP_BOLTS])
        self.bolt_holes = Holes(hole.clearance(M6), at=bolt_holes_at_o).through(bolt_holes_at_f)

    @property
    def designation(self) -> str:
        return "water pump back plate, 4mm DC01"


class Impeller(Part):
    """A pressed steel impeller: a disc and six straight radial vanes toward the back plate, on the shaft, `turn` from
    where it stands at crank 0 (right-handed about +x: the engine turns the pump at the belt's ratio)."""

    process = "none"
    material = "steel"
    turn: Angle = 0 * deg

    def build(self):
        d, t, h = IMPELLER
        at = auto(self, IMPELLER_FRONT, 0, 0, "+x")
        self.disc = Extrude(Sketch.circle(d / 2 * mm).on(at, offset=(PUMP_Y * mm, PUMP_Z * mm)), t * mm)
        vat = auto(self, IMPELLER_FRONT + t, 0, 0, "+x")
        r = (d / 2 + 9) / 2
        for k in range(6):
            a = math.pi * k / 3 + math.radians(self.turn.value)
            setattr(self, f"vane_{k}", Extrude(Sketch.rect((d / 2 - 9) * mm, 2 * mm).on(
                vat, offset=((PUMP_Y + r * math.cos(a)) * mm, (PUMP_Z + r * math.sin(a)) * mm),
                turn=math.degrees(a) * deg), h * mm))
        self.bore = Holes(SHAFT_D * mm).through(auto(self, IMPELLER_FRONT, PUMP_Y, PUMP_Z, "-x"))
        self.fit(self.bore, "G7")   # slid on the shaft's h6 (and held by the shaft's end)

    @property
    def designation(self) -> str:
        return f"water pump impeller Ø{IMPELLER[0]:g}, 6 vanes"


class PumpShaft(Part):
    process = "turn"
    material = "steel"

    def build(self):
        # stepped by its fits alone (one diameter): k5 under the pulley and the bearing's inner ring (a rotating
        # load), h6 under the seal's lip (DIN 3760 asks h11) and the impeller
        land = WALL_FRONT - SHAFT_FRONT
        self.shaft = Cylinder(SHAFT_D / 2 * mm, land * mm)
        self.fit(self.shaft, "k5")
        self.seal_land = Cylinder(SHAFT_D / 2 * mm, (IMPELLER_FRONT + IMPELLER[1] - WALL_FRONT) * mm).at(
            0 * mm, 0 * mm, land * mm)
        self.fit(self.seal_land, "h6")

    @property
    def designation(self) -> str:
        return f"water pump shaft Ø{SHAFT_D:g}"


class PumpPulley(mech.Pulley):
    process = "none"
    material = "steel"
    spec: PulleySpec = PUMP_PULLEY

    def build(self):
        super().build()
        self.fit(self.bore_hole, "F7")   # slid on the shaft's k5

    @property
    def designation(self) -> str:
        return f"water pump pulley, HTD 8M {PUMP_TEETH}T"
