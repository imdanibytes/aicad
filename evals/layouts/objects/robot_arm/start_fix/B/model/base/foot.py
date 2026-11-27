from aicad import Cylinder, Part, mm

from model.base.dims import FOOT_H

class Foot(Part):
    """A rubber foot, 20mm across and FOOT_H high, screwed up into the plate (bought)."""

    process = "none"
    material = "rubber"

    def build(self):
        self.pad = Cylinder(10 * mm, FOOT_H)
        self.port("top", self.pad.top)
