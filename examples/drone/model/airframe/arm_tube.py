"""An arm's tube, cut from stock."""
from aicad import Datum, Extrude, Part, Sketch, mm
from model.dims import TUBE_IN, TUBE_OD, TUBE_OUT, TUBE_WALL


class ArmTube(Part):
    """25 x 1mm 6061-T6 tube, along x: the arm it makes rings faster than the propeller ever turns (`model/arm.py`)."""

    process, material = "tube", "aluminium_6061"
    designation = "arm tube, 25 x 1mm 6061-T6"

    def build(self):
        self.inner = Datum.frame(at=(TUBE_IN * mm, 0 * mm, 0 * mm), normal="+x")
        self.wall = Extrude(Sketch.circle(TUBE_OD / 2 * mm).on(self.inner), (TUBE_OUT - TUBE_IN) * mm)
        self.bore = Extrude(Sketch.circle((TUBE_OD / 2 - TUBE_WALL) * mm).on(self.wall.end), (TUBE_OUT - TUBE_IN) * mm, cut=True)
        self.lead_tie = Datum.frame(at=(100 * mm, 0 * mm, (TUBE_OD / 2 + 2.5) * mm), normal="+x")
        self.port("tie", self.lead_tie)  # the motor's lead lies on the tube here, a cable tie round both
