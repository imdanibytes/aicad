"""The bought-in parts of the focus stage, each `process = "none"`: a NEMA 17 stepper, the flexible coupler, the Tr8x2
lead screw, its brass flange nut, the guide rod, the LM8UU bearing, the control board, the microscope tube and the
M4 thumb screw. Sizes not in the aicad catalog are typical values recalled from memory (marked in dims.py)."""
from aicad import Box, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, Tool, deg, hole, mm, polar, M3
from parts.dims import (BOARD_H, BOARD_HOLES, BOARD_PARTS_H, BOARD_T, BOARD_W, COUPLER_D, COUPLER_IN, COUPLER_L, LEAD_D, LEAD_L,
                        LM8UU, MOTOR, MOTOR_BODY, NUT_BODY_D, NUT_BODY_L, NUT_FLANGE_D, NUT_FLANGE_T, NUT_PCD, ROD_D,
                        SHAFT_L, TUBE_D)


class Motor(Part):
    """NEMA 17: its flange face at z = 0, the body above it (+z), the pilot boss and the shaft below (-z)."""
    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(MOTOR.flange, MOTOR.flange, MOTOR_BODY)
        self.pilot = Cylinder(MOTOR.pilot / 2, MOTOR.pilot_h).on(self.body.bottom)
        self.shaft = Cylinder(MOTOR.shaft / 2, SHAFT_L - MOTOR.pilot_h).on(self.pilot.top)  # hangs down: the boss's free end is its top


class Coupler(Part):
    """Flexible shaft coupler, along z from 0 to its length."""
    process = "none"
    material = "steel"

    def build(self):
        self.body = Cylinder(COUPLER_D / 2, COUPLER_L)
        self.motor_bore = Holes(MOTOR.shaft, 16 * mm).through(self.body.top)  # the motor's shaft goes 14mm in: a 2mm pocket
        self.screw_bore = Holes(LEAD_D, COUPLER_IN + 1 * mm).through(self.body.bottom)  # the lead screw 8mm in: a 1mm pocket
        self.port("bottom", self.body.bottom)


class LeadScrew(Part):
    """The Tr8x2 screw, modelled as its 8mm major-diameter cylinder, z from 0 to 150."""
    process = "none"
    material = "steel"

    def build(self):
        self.body = Cylinder(LEAD_D / 2, LEAD_L)


class FlangeNut(Part):
    """T8 brass flange nut: the flange's top face at z = 0 (n +z), the flange below it, the body rising from it."""
    process = "none"
    material = "brass"

    def build(self):
        self.flange = Cylinder(NUT_FLANGE_D / 2, NUT_FLANGE_T).at(0 * mm, 0 * mm, -NUT_FLANGE_T)
        self.body = Cylinder(NUT_BODY_D / 2, NUT_BODY_L).on(self.flange.top)  # rises from the flange's top face
        self.holes = Holes(hole.clearance(M3), at=polar(4, NUT_PCD / 2, start=45 * deg)).through(self.flange.bottom)
        self.screw_bore = Holes(LEAD_D).through(self.body.top)  # the lead screw's way through
        self.mating = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+z")  # the flange's top face
        self.port("seat", self.mating)


class Rod(Part):
    process = "none"
    material = "steel"
    length: Length = 170 * mm

    def build(self):
        self.body = Cylinder(ROD_D / 2, self.length)


class Bearing8(Part):
    """LM8UU: 15mm outside, 8mm bore, 24mm long, z from 0 to 24."""
    process = "none"
    material = "steel"

    def build(self):
        self.body = Cylinder(LM8UU.od / 2, LM8UU.width)
        self.bore = Holes(LM8UU.bore).through(self.body.top)


class Board(Part):
    """The 40 x 30mm control board lying in XY, top +z; the components as one box."""
    process = "none"
    material = "fr4"

    def build(self):
        self.board = Box(BOARD_W, BOARD_H, BOARD_T)
        du, dv = BOARD_HOLES
        at = [(u, v) for u in (-du / 2, du / 2) for v in (-dv / 2, dv / 2)]
        self.mounting = Holes(hole.clearance(M3, "close"), at=at).through(self.board.top)
        self.parts_box = Box(BOARD_W - 10 * mm, BOARD_H - 10 * mm, BOARD_PARTS_H).on(self.board.top)
        self.port("mount", self.mounting, face=self.board.bottom, hardware=M3)
        self.port("underside", self.board.bottom, load="up")


class Tube(Part):
    """The microscope's 32mm tube, an envelope along z of the given length."""
    process = "none"
    material = "steel"
    length: Length = 110 * mm

    def build(self):
        self.body = Cylinder(TUBE_D / 2, self.length)


class Reach(Tool):
    """A screwdriver or hex key's room: a cylinder from its origin along `direction` (+z, -z, -y, -x, +y). A Tool: it
    cuts nothing here, is left out of renders and exports, and no_interference checks its envelope."""
    direction = "+z"
    radius: Length = 5 * mm
    length: Length = 30 * mm

    def build(self):
        self.frame0 = Datum.frame(normal=self.direction)
        self.body = Extrude(Sketch.circle(self.radius).on(self.frame0), self.length)


class ReachUp(Reach):
    direction = "+z"


class ReachDown(Reach):
    direction = "-z"


class ReachFront(Reach):
    direction = "-y"


class ReachBack(Reach):
    direction = "+y"


class ReachLeft(Reach):
    direction = "-x"


__main_part__ = Motor  # `aicad test` builds one part per file; the others are built through the stage
