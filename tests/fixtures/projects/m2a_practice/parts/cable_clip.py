"""A desk-edge cable clip: a C clamp over a desk edge, with a round cable
channel through its top jaw and a snap slot, narrower than the cable, cut
down into the channel (Tier 1 practice, redone in M2a: the slot is one
`Sketch.slot` cut, where overlapping round holes failed)."""
from aicad import Box, Extrude, Length, Part, Sketch, check, deg, min_wall, mm


class CableClip(Part):
    process = "fdm"
    material = "petg"
    desk: Length = 18 * mm  # the gap between the jaws
    spine: Length = 4 * mm
    width: Length = 20 * mm
    jaw_reach: Length = 18 * mm
    jaw_height: Length = 12 * mm
    cable_d: Length = 6 * mm
    slot_w: Length = 4.5 * mm  # the snap opening: narrower than the cable

    def build(self):
        height = self.desk + 2 * self.jaw_height
        self.back = Box(self.spine, self.width, height)
        jaw_x = self.jaw_reach / 2 - self.spine / 2
        self.bottom_jaw = Box(self.jaw_reach, self.width, self.jaw_height).at(jaw_x, 0 * mm)
        self.top_jaw = Box(self.jaw_reach, self.width, self.jaw_height).at(jaw_x, 0 * mm, height - self.jaw_height)
        # the channel runs along the clip (y), through the middle of the top jaw
        channel_u = 4 * mm
        self.channel = Extrude(
            Sketch.circle(self.cable_d / 2).on(self.top_jaw.front, offset=(channel_u, 0 * mm)), cut=True,
        )
        # the snap slot: from the jaw's top face down past the channel's centre, along y (turned 90deg), running off
        # both ends of the clip
        self.snap = Extrude(
            Sketch.slot(self.width + 6 * mm, self.slot_w).on(self.top_jaw.top, offset=(channel_u, 0 * mm),
                                                              turn=90 * deg),
            self.jaw_height / 2 + 0.5 * mm, cut=True,
        )

    def checks(self):
        yield min_wall()
        yield check("the snap opening is narrower than the cable", self.slot_w < self.cable_d)
