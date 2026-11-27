"""The throttle body: an aluminium (EN AC-42100) casting, its flange on the plenum's front pad (an O-ring in a face
gland round the bore), its barrel forward to the inlet (the air filter's hose clamps on it); the butterfly, a brass
disc on a steel shaft across the bore (y), drawn wide open (edge on to the air), the shaft running in the barrel's two
reamed bores. In the engine's axes. Its port `inlet`: the barrel's mouth, n out of the air (-x)."""
from aicad import M6, Extrude, Fillet, Holes, Part, Revolve, Sketch, deg, hole, mm
from aicad.kits import fluid
from model.frames import auto, axial, frame, pattern
from model.intake.dims import (
    PLATE_GAP,
    PLATE_T,
    PLENUM_Y,
    SHAFT_D,
    SHAFT_X,
    THROTTLE_BACK,
    THROTTLE_BODY_D,
    THROTTLE_BOLTS,
    THROTTLE_BORE,
    THROTTLE_FLANGE_T,
    THROTTLE_FRONT,
    THROTTLE_Z,
)

THROTTLE_GLAND = fluid.Gland(fluid.oring(55 * mm, 2.5 * mm), "face", 56 * mm, pressure="external")  # vacuum inside
FLANGE = 80.0
SHAFT_L = 90.0          # the shaft along y, through both bores, proud each side (its lever and sensor not drawn)
DRAFT = 1.5


class ThrottleBody(Part):
    process = "cast"
    material = "aluminium_a356"
    pull_direction = (1, 0, 0)  # drawn along the bore: the flange's back face the parting

    def build(self):
        back = frame(self, "back_at", THROTTLE_BACK, 0, 0, "-x")
        self.flange = Extrude(Sketch.rect(FLANGE * mm, FLANGE * mm).on(back, offset=(-PLENUM_Y * mm, THROTTLE_Z * mm)),
                              THROTTLE_FLANGE_T * mm, taper=DRAFT * deg)
        x1 = THROTTLE_BACK - THROTTLE_FLANGE_T
        self.barrel = Extrude(Sketch.circle(THROTTLE_BODY_D / 2 * mm).on(
            frame(self, "barrel_at", x1, 0, 0, "-x"), offset=(-PLENUM_Y * mm, THROTTLE_Z * mm)),
            (THROTTLE_BACK - THROTTLE_FLANGE_T - THROTTLE_FRONT) * mm, taper=DRAFT * deg)
        self.barrel_root = Fillet(4 * mm, edges_between=(self.flange.end, self.barrel.side))
        self.bore = Holes(THROTTLE_BORE * mm).through(frame(self, "inlet_at", THROTTLE_FRONT, PLENUM_Y, THROTTLE_Z, "-x"))
        self.shaft_bores = Holes(SHAFT_D * mm, until="all", at=[(0 * mm, 0 * mm)]).through(auto(self, SHAFT_X, PLENUM_Y + THROTTLE_BODY_D / 2 + 1, THROTTLE_Z,
                                                            "+y"))
        self.fit(self.shaft_bores, "H7")
        self.gland = Revolve(THROTTLE_GLAND.section(0 * mm).on(axial(self, "+x", THROTTLE_BACK, PLENUM_Y, THROTTLE_Z)),
                             cut=True)
        f, o = pattern(self, "bolt_holes_at", (x1, 0, 0), "-x", [(x1, y, z) for y, z in THROTTLE_BOLTS])
        self.bolt_holes = Holes(hole.clearance(M6), at=o).through(f)
        self.machined(self.flange.start, self.bore, self.gland)
        self.allow("hole-edge", on=self.shaft_bores, reason="the shaft's bores open into the bore by design")
        self.port("inlet", self.inlet_at)

    @property
    def designation(self) -> str:
        return f"throttle body Ø{THROTTLE_BORE:g}, EN AC-42100 cast"


class ThrottleShaft(Part):
    """The butterfly's shaft: Ø8 steel (g6 in the body's H7), slotted through its middle for the plate."""

    process = "turn"
    material = "steel"

    def build(self):
        y0 = PLENUM_Y - SHAFT_L / 2
        self.rod = Extrude(Sketch.circle(SHAFT_D / 2 * mm).on(auto(self, SHAFT_X, y0, THROTTLE_Z, "+y"),
                                                              offset=(0 * mm, 0 * mm)), SHAFT_L * mm)
        self.fit(self.rod.side, "g6")
        # the slot the plate passes through (milled), as long as the bore
        self.slot = Extrude(Sketch.rect((SHAFT_D + 2) * mm, PLATE_T * mm).on(
            frame(self, "slot_at", SHAFT_X, PLENUM_Y + THROTTLE_BORE / 2, THROTTLE_Z, "+y")), THROTTLE_BORE * mm,
            cut=True)

    @property
    def designation(self) -> str:
        return f"throttle shaft Ø{SHAFT_D:g} x {SHAFT_L:g}, steel"


class ThrottlePlate(Part):
    """The butterfly: a 2mm brass disc, PLATE_GAP clear of the bore all round when shut; drawn wide open (its plane
    along the bore's axis and the shaft's)."""

    process = "cnc"
    material = "brass"

    def build(self):
        r = THROTTLE_BORE / 2 - PLATE_GAP
        self.disc = Extrude(Sketch.circle(r * mm).on(frame(self, "plane", SHAFT_X, PLENUM_Y, THROTTLE_Z - PLATE_T / 2,
                                                           "+z")), PLATE_T * mm)

    @property
    def designation(self) -> str:
        return f"throttle plate Ø{THROTTLE_BORE - 2 * PLATE_GAP:g} x {PLATE_T:g}, brass"
