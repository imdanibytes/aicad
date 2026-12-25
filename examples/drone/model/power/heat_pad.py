"""The heat pad under the motor controllers."""
from aicad import Extrude, Part, Sketch, mm
from model.dims import ESC_UP

UNDER = 2.2  # mm: how far the parts on the controllers' board reach below it


class HeatPad(Part):
    """Soft silicone gap filler, pressed between the parts on the controllers' underside and the top plate, which sheds their
    heat to the arms: without it the board passes 110°C on a hot day (`parts/hover.py`)."""

    process, material = "none", "gap_filler"
    designation = "thermal gap filler pad, 6mm, 3W/(m K), cut 32 x 23mm"

    def build(self):
        self.body = Extrude(Sketch.rect(32 * mm, 23 * mm).on(self.origin), (ESC_UP - UNDER) * mm)
