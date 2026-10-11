"""A belt clamp plate (PETG): 20 x 24 x 4mm, two M3 clearance holes 16mm apart (8mm each side of the belt, which is 6mm
wide). It presses the belt's strip against the carriage's or the post's face; the screws pass beside the strip. Printed
flat; the screw side up."""
from aicad import M3, Box, Holes, Part, hole, min_wall, mm, xyz


class BeltClamp(Part):
    def build(self):
        self.plate = Box(20 * mm, 24 * mm, 4 * mm)
        self.screws = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=-8 * mm), xyz(x=0 * mm, y=8 * mm)]).through(self.plate.top)

    def checks(self):
        yield min_wall()


__main_part__ = BeltClamp
