"""Test parts for the helical features (G2a Tasks 1 and 2)."""
from aicad import Angle, Chamfer, Cylinder, Extrude, Holes, Length, Part, Sketch, deg, mm
from aicad.kits import mech

SPEC = mech.GearSpec(20, 1.5 * mm)


class Twisted(Part):
    """A 20-tooth gear's outline twisted `twist` over `width`."""

    width: Length = 8 * mm
    twist: Angle = 10 * deg

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), self.width, twist=self.twist)


class Herringbone(Part):
    """One sweep: the section turns `twist` over the first half of `width` and back over the second."""

    width: Length = 8 * mm
    twist: Angle = 5 * deg

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), self.width, twist=self.twist, herringbone=True)


class TwistedHub(Part):
    """A twisted gear with a hub on its end and a bore through both."""

    def build(self):
        self.teeth = Extrude(mech.gear_sketch(SPEC), 8 * mm, twist=10 * deg)
        self.hub = Cylinder(8 * mm, 5 * mm).on(self.teeth.end)
        self.bore = Holes(4 * mm).through(self.hub.top)


class TwistedRect(Part):
    def build(self):
        self.bar = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, twist=90 * deg)


class ChamferedTwistedRect(Part):
    def build(self):
        self.bar = Extrude(Sketch.rect(10 * mm, 4 * mm), 20 * mm, twist=90 * deg)
        self.edge = Chamfer(0.5 * mm, edges_of=self.bar.end)
