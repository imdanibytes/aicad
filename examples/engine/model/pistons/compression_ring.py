"""A compression ring: a plain rectangular-section cast-iron ring at the bore's diameter (its end gap, twist and the top
ring's nitrided face are not modelled: a later capability, bought piston rings). Built about its own y, from y 0 up
its height."""
from aicad import Length, Part, Revolve, Sketch, mm

from model.dims import BORE


class CompressionRing(Part):
    process = "none"
    turn_axis = (0, 1, 0)
    material = "cast_iron_piston_ring"
    height: Length = 1.16 * mm
    radial: Length = 3.2 * mm

    def build(self):
        r = BORE / 2
        c = r * mm - self.radial / 2
        # the section centred off the axis, the axis moved back onto the ring's own y (as mech.BearingShell's)
        self.ring = Revolve(Sketch.rect(self.radial, self.height).at(c, self.height / 2), offset=-c)
