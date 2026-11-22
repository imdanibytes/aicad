"""The oil control ring: a three-piece ring drawn as one rectangular section at the bore's diameter (its rails and
expander are not modelled). Built about its own y, from y 0 up its height."""
from aicad import Length, Part, Revolve, Sketch, mm

from model.dims import BORE


class OilRing(Part):
    process = "none"
    turn_axis = (0, 1, 0)
    material = "steel"
    height: Length = 2.46 * mm
    radial: Length = 2.9 * mm

    def build(self):
        r = BORE / 2
        c = r * mm - self.radial / 2
        # the section centred off the axis, the axis moved back onto the ring's own y (as mech.BearingShell's)
        self.ring = Revolve(Sketch.rect(self.radial, self.height).at(c, self.height / 2), offset=-c)
