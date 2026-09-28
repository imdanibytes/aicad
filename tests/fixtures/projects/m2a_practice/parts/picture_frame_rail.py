"""One rail of an oak picture frame, with the rebate for the glass, mat,
print and backing cut along its back inner edge (Tier 2 practice, redone
in M2a: the rebate is one rect cut, where the practice part had to stack
boxes to leave a shelf)."""
from aicad import Box, Extrude, Length, Part, Sketch, check, mm


class PictureFrameRail(Part):
    process = "none"
    material = "oak"
    length: Length = 200 * mm
    width: Length = 20 * mm
    thickness: Length = 15 * mm
    rebate_width: Length = 8 * mm
    rebate_depth: Length = 6 * mm

    def build(self):
        self.rail = Box(self.width, self.length, self.thickness)
        # rail.bottom is the back: n -z, u -x, v +y. The rebate runs along the inner (+x) edge, the rect
        # overshooting that edge and both ends by 2mm so no face of the cut lies on a face of the rail.
        du = self.rebate_width + 2 * mm
        self.rebate = Extrude(
            Sketch.rect(du, self.length + 4 * mm).on(
                self.rail.bottom, offset=(-(self.width / 2 - self.rebate_width + du / 2), 0 * mm)
            ),
            self.rebate_depth, cut=True,
        )

    def checks(self):
        yield check("rebate leaves the face of the rail", self.rebate_depth < self.thickness)
