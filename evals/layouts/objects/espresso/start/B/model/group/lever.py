"""The brew lever: a turned stainless bar lying across the brew head's top, an arm along +x with a knob at its end and
a pivot hole at its root. Drawn about its own z (its length); the assembly lays it along +x."""
from aicad import Cylinder, Extrude, Part, Sketch, mm

from model.group.dims import LEVER_ARM_D as ARM_D, LEVER_ARM_LEN as ARM_LEN

KNOB_D, KNOB_LEN = 28.0, 36.0


class Lever(Part):
    process = "turn"
    material = "stainless_316"

    def build(self):
        self.arm = Cylinder(ARM_D / 2 * mm, ARM_LEN * mm)
        self.knob = Cylinder(KNOB_D / 2 * mm, KNOB_LEN * mm).at(0 * mm, 0 * mm, ARM_LEN * mm)
        self.pivot = Extrude(Sketch.circle(2.5 * mm).on(self.arm.start), 12 * mm, cut=True)
