"""The USB microscope's 32mm tube (bought in, a stand-in envelope)."""
from aicad import Cylinder, Part, mm


class Microscope(Part):
    process = "none"
    material = "abs"

    def build(self):
        self.tube = Cylinder(16 * mm, 100 * mm)


__main_part__ = Microscope
