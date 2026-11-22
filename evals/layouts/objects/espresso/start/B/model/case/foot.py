"""A rubber foot, pressed into the chassis; the same part at each corner."""
from aicad import Cylinder, Part, mm

from model.case.dims import FOOT_D
from model.dims import FOOT_H


class Foot(Part):
    process = "none"      # bought: a moulded rubber foot with a screw
    material = "rubber"

    def build(self):
        self.pad = Cylinder(FOOT_D / 2 * mm, FOOT_H * mm)
