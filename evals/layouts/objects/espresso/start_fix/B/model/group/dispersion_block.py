"""The dispersion block: a turned brass disc behind the shower screen with a central feed and a ring of outlets."""
from aicad import Extrude, Holes, Part, Sketch, mm, polar

from model.group.dims import BLOCK_D, BLOCK_T


class DispersionBlock(Part):
    process = "turn"
    material = "brass"

    def build(self):
        self.disc = Extrude(Sketch.circle(BLOCK_D / 2 * mm), BLOCK_T * mm)
        self.feed = Holes(6 * mm, 6 * mm).through(self.disc.end)
        self.outlets = Holes(3 * mm, at=polar(6, 15 * mm)).through(self.disc.start)
        self.allow("turn-off-axis", on=self.outlets, reason="drilled on a drill press: the ring of outlets is off the lathe's axis")
