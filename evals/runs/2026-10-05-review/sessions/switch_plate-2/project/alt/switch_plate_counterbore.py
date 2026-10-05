"""Option 2 of parts/switch_plate.py: the same plate with counterbored screw
holes (a cylindrical pocket for the head) instead of countersunk. Kept out of
parts/ because `aicad test` builds every file there; compared with
`aicad compare parts/switch_plate.py --option "counterbore alt/switch_plate_counterbore.py"`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from parts.switch_plate import SwitchPlate, rounded  # noqa: E402

from aicad import Chamfer, Extrude, Holes, check, clearance, min_wall, mm  # noqa: E402


class CounterboredPlate(SwitchPlate):
    def build(self):
        at = [(0 * mm, self.pitch / 2), (0 * mm, -self.pitch / 2)]
        self.plate = Extrude(rounded(self.width, self.height, self.corner), self.t)
        self.opening = Extrude(rounded(self.open_w, self.open_h, self.open_r).on(self.plate.end),
                               self.t, cut=True)
        # the head's pocket first (head_d + 0.4mm, head_h + 0.2mm deep), then the clearance hole through
        self.pocket = Holes(self.screw.head_d + 0.4 * mm, self.screw.head_h + 0.2 * mm, at=at).through(self.plate.end)
        self.fixings = Holes(clearance(self.screw), at=at).through(self.plate.end)
        self.bed = Chamfer(self.bed_edge, edges_between=(self.plate.end, self.plate.side))
        self.bed_opening = Chamfer(self.bed_edge, edges_between=(self.plate.end, self.opening.side))
        self.port("wall", self.plate.start, load="up")
        self.port("screws", self.fixings, hardware=self.screw)

    def checks(self):
        yield min_wall()
        yield check("2mm or more of plate is left under the head's pocket (designing-for-fdm: 2mm where a "
                    "screw load goes through)", self.t - (self.screw.head_h + 0.2 * mm) >= 2 * mm)


__main_part__ = CounterboredPlate
