"""The steam wand: an 8mm stainless tube (6mm bore) that rises from the boiler's steam port, turns forward through the
fascia and turns down to its tip. Drawn from the riser's top (origin), in the machine's axes."""
from aicad import Datum, Part, Sketch, Spine, Sweep, mm

from model.dims import PIPE_ID, PIPE_OD
from model.hydraulics.dims import BEND, WAND_RISE as RISE

RUN = 90.0        # the run forward: past the fascia (y -130) and the group's boss
DROP = 95.0       # the drop below the run


class SteamWand(Part):
    process = "none"      # bought as an assembly: a tube bent and fitted with a steam tip
    material = "stainless_316"

    def build(self):
        self.spine = Spine.lines([(0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, RISE * mm),
                                  (0 * mm, -RUN * mm, RISE * mm), (0 * mm, -RUN * mm, (RISE - DROP) * mm)],
                                 bend=BEND * mm)
        self.tube = Sweep(Sketch.circle(PIPE_OD / 2 * mm), self.spine)
        self.bore = Sweep(Sketch.circle(PIPE_ID / 2 * mm), self.spine, cut=True)
        # the tip, where the steam leaves: the bore's closure frame, n out of the steam (down)
        self.tip_frame = Datum.frame(at=(0 * mm, -RUN * mm, (RISE - DROP) * mm), normal="-z")
        self.port("tip", self.tip_frame)
