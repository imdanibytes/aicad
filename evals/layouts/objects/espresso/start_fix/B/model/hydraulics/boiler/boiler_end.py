"""A boiler end cap: a brass disc brazed over the shell's end, with a centre hole for a fitting (the pressurestat at one
end, the element at the other). The same part at both ends; drawn from its inside face (z 0) outward."""
from aicad import Cylinder, Holes, Part, mm

from model.dims import BOILER_OD, CAP_T
from model.hydraulics.boiler.dims import CAP_HOLE_D


class BoilerEnd(Part):
    process = "turn"
    material = "brass"

    def build(self):
        self.disc = Cylinder(BOILER_OD / 2 * mm, CAP_T * mm)
        self.fitting = Holes(CAP_HOLE_D * mm).through(self.disc.end)
