"""Bought-in hardware, modelled for the checks only (process none): the stepper and its D-shaft, the 8mm
axle rod. Each in its own frame: z along the axis."""
from aicad import Box, Cylinder, Extrude, Part, Sketch, mm
from parts import dims as D

D_SHAFT = 5.0  # the motor's shaft (card nema_motor: 5mm)
D_FLAT = 4.5  # across the flat: typical, from the maker's drawings (aicad has no D-shaft for 5mm)


class Motor17(Part):
    """A NEMA 17 stepper's body (42.3mm square, 40mm long: typical) and pilot boss; z = 0 is the flange face, the body
    behind it (-z), the 22mm x 2mm pilot in front (+z). Its shaft is Shaft5D, which turns."""

    process = "none"
    material = "steel"

    def build(self):
        self.body = Box(D.MOTOR_BODY * mm, D.MOTOR_BODY * mm, D.MOTOR_LEN * mm).at(0 * mm, 0 * mm, -D.MOTOR_LEN * mm)
        self.pilot = Cylinder(11 * mm, 2 * mm)
        self.shaft_hole = Extrude(Sketch.circle(3 * mm).on(self.pilot.end), 2 * mm, cut=True)  # the shaft passes


class Shaft5D(Part):
    """The motor's 5mm D-shaft, 24mm long from the flange face (typical). It turns with the worm."""

    process = "none"
    material = "steel"

    def build(self):
        self.rod = Extrude(Sketch.d_shape(D_SHAFT * mm, D_FLAT * mm), D.SHAFT_LEN * mm)


class Axle(Part):
    """An 8mm steel rod (or an M8 bolt's shank), fixed: the wheel-and-pinion turns on it."""

    process = "none"
    material = "steel"

    def build(self):
        self.rod = Cylinder(D.AXLE_D / 2 * mm, (D.AXLE_Z1 - D.AXLE_Z0) * mm)
