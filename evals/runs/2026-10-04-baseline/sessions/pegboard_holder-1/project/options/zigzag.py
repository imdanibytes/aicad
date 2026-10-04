"""Option 2 for parts/holder.py (not the design): the six holes in two zigzag rows of three, 25.4mm (one board
column) apart along the board, the rows 25mm apart in depth so neighbouring 30mm handles stay 5mm or more apart.
It is shorter (152.4mm, so a shorter print) and its shelf deeper. The hooks sit in the columns two inches from the
middle. Compared with the one-row holder by `aicad compare parts/holder.py --option "zigzag options/zigzag.py"`."""
import math

from aicad import Length, mm
from parts.holder import Holder


class ZigZag(Holder):
    lateral: Length = 25.4 * mm  # between neighbouring holes, along the row
    stagger: Length = 25 * mm  # between the two rows
    pitch: Length = math.hypot(25.4, 25) * mm  # between neighbouring handles: what the handle check reads

    def layout(self):
        L = super().layout()
        x0 = L["holes"][0][0]
        L["holes"] = [(x0 + (i % 2) * self.stagger, (i - 2.5) * self.lateral) for i in range(6)]
        L["cols"] = [-2 * self.grid, 2 * self.grid]
        L["depth"] = x0 + self.stagger + self.handle / 2 + 1.5 * mm
        L["width"] = 6 * self.lateral
        return L


__main_part__ = ZigZag
