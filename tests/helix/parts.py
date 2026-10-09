"""Test parts for the helical features (G2a Tasks 1 and 2)."""
from aicad import Angle, Extrude, Length, Part, Sketch, deg, mm
from aicad.kits import mech

SPEC = mech.GearSpec(20, 1.5 * mm)


class Twisted(Part):
    """A 20-tooth gear's outline twisted `twist` over `width`."""

    width: Length = 8 * mm
    twist: Angle = 10 * deg

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), self.width, twist=self.twist)


class Herringbone(Part):
    """Two halves of opposite twist, the second on the first's end."""

    width: Length = 8 * mm
    twist: Angle = 10 * deg

    def build(self):
        self.lower = Extrude(mech.gear_sketch(SPEC), self.width / 2, twist=self.twist / 2)
        self.upper = Extrude(mech.gear_sketch(SPEC).on(self.lower.end), self.width / 2, twist=-self.twist / 2)


class TwistedRect(Part):
    def build(self):
        self.bar = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, twist=90 * deg)
