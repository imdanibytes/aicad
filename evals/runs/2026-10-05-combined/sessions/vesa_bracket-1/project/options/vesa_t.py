"""Option B: the same bracket as a T: a narrow riser carries a VESA plate at its foot,
instead of one full-width web. Not built in parts/ (it is an option; the chosen design is
parts/vesa_bracket.py); compare them with
aicad compare parts/vesa_bracket.py --option "t options/vesa_t.py" --root ."""
from aicad import Box, Length, mm
import sys

from parts.bracket import FIX_X, FIX_Y, VESA_PITCH, Bracket
from parts.vesa_bracket import HangingMonitor
from aicad import Chamfer, Holes, clearance


class TBracket(Bracket):
    riser: Length = 60 * mm  # the riser's width

    def build(self):
        plate_h = VESA_PITCH + 2 * 15 * mm  # 15mm of metal round the VESA holes
        self.flange_body = Box(self.width, self.depth, self.flange).at(0 * mm, self.depth / 2, self.height - self.flange)
        self.stem = Box(self.riser, self.web, self.height - self.flange).at(0 * mm, self.web / 2, 0 * mm)
        self.plate = Box(self.width, self.web, plate_h).at(0 * mm, self.web / 2, 0 * mm)
        half = VESA_PITCH / 2
        # the plate's front: n -y, u +x, v +z, at its middle, which is the VESA centre (15mm above the foot + 50)
        self.vesa_holes = Holes(clearance(self.monitor_screw),
                                at=[(u, v) for u in (-half, half) for v in (-half, half)]).through(self.plate.front)
        fix = [(u, y - self.depth / 2) for u in (-FIX_X, FIX_X) for y in FIX_Y]
        self.fix_holes = Holes(self.screw.d - 0.8 * mm, at=fix).through(self.flange_body.top)
        self.port("monitor", self.plate.front, load="down")
        self.port("monitor_screws", self.vesa_holes, hardware=self.monitor_screw)
        self.port("shelf", self.flange_body.top, load="down")
        self.port("shelf_screws", self.fix_holes, hardware=self.screw)

    def checks(self):
        yield from ()


class THanging(HangingMonitor):
    bracket_kind = TBracket


__main_part__ = THanging
