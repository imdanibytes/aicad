"""A mounting plate with four M3 screw holes, one near each corner.

Given: 60mm by 40mm, 4mm thick, PLA. Assumed: the holes are 6mm in from each edge."""
from aicad import M3, Box, Holes, Length, Part, check, clearance, mm


class Plate(Part):
    process = "fdm"
    material = "pla"
    width: Length = 60 * mm
    depth: Length = 40 * mm
    thick: Length = 4 * mm
    inset: Length = 6 * mm  # from each edge to a hole's centre
    screw = M3

    def build(self):
        self.body = Box(self.width, self.depth, self.thick)
        dx = self.width / 2 - self.inset
        dy = self.depth / 2 - self.inset
        self.holes = Holes(clearance(self.screw), at=[(-dx, -dy), (dx, -dy), (-dx, dy), (dx, dy)]).through(
            self.body.top)
        self.port("fixings", self.holes, hardware=self.screw)

    def checks(self):
        yield check("the holes clear the edges by 4mm or more", self.inset - clearance(self.screw) / 2 >= 4 * mm)


__main_part__ = Plate
