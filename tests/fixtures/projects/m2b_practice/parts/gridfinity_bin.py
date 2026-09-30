"""A 1 x 1 Gridfinity bin, 3 units tall (Tier 1 practice, redone in M2b).

The base is the published foot profile, built from the bed up as three
stacked extrudes: a 0.8mm 45deg chamfer, a 1.8mm vertical step, then a
2.15mm 45deg chamfer out to the bin's 41.5mm footprint (a negative taper
widens toward the end). The body stands on the foot, and one pocket is cut
down from its top, stopping a floor's thickness above the foot, so the foot
and floor are solid. The stacking lip (an inward 45deg profile round the
rim, for the bin above to seat in) is left out."""
from aicad import Box, Extrude, Length, Part, Sketch, check, deg, min_wall, mm


class GridfinityBin(Part):
    height: Length = 21 * mm  # 3 units of 7mm, bed to rim (no stacking lip)
    wall: Length = 1.2 * mm
    floor: Length = 2 * mm  # above the foot

    def build(self):
        w0 = 35.6 * mm  # the foot's footprint on the bed
        w1 = w0 + 1.6 * mm  # after the first 0.8mm chamfer, both sides
        self.step0 = Extrude(Sketch.rect(w0, w0), 0.8 * mm, taper=-45 * deg)
        self.step1 = Extrude(Sketch.rect(w1, w1).on(self.step0.end), 1.8 * mm)
        self.step2 = Extrude(Sketch.rect(w1, w1).on(self.step1.end), 2.15 * mm, taper=-45 * deg)
        width = w1 + 2 * 2.15 * mm  # 41.5mm: the 42mm grid less 0.5mm of play
        foot = (0.8 + 1.8 + 2.15) * mm
        self.body = Box(width, width, self.height - foot).on(self.step2.end)
        inside = width - 2 * self.wall
        self.pocket = Extrude(Sketch.rect(inside, inside).on(self.body.top), self.height - foot - self.floor,
                              cut=True)

    def checks(self):
        yield min_wall()
        yield check("the pocket leaves a floor above the foot", self.floor > 0 * mm)
