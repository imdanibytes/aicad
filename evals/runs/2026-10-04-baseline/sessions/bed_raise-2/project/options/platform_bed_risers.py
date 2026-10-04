"""The other way to raise the bed 50mm: the old 330mm legs, each standing on a 70 x 70 x 50mm pine riser block.
An option for `aicad compare`, kept out of parts/ (a loose block under each foot is not what was chosen)."""
from aicad import Box, Length, Part, mm

from parts.platform_bed import CORNERS, PlatformBed


class Riser(Part):
    """A 70mm square block under a leg's foot, standing on the floor."""

    section: Length = 70 * mm
    height: Length = 50 * mm

    def build(self):
        self.block = Box(self.section, self.section, self.height)
        self.port("foot", self.block.bottom, load="up")  # it stands on the floor


class PlatformBedRisers(PlatformBed):
    """The 330mm legs on risers: the frame sits where it did, the blocks go under it."""

    leg_h: Length = 330 * mm

    def build(self):
        super().build()
        length, width = self.inside()
        for name, (sx, sy) in CORNERS.items():
            self.add(f"riser_{name}", Riser(section=self.leg).at(
                sx * (length / 2 + self.leg / 2), sy * (width / 2 + self.leg / 2), -50 * mm))


__main_part__ = PlatformBedRisers
