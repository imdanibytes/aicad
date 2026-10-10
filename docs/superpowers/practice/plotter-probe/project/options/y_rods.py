"""Option A for the guides, Y axis only: two 8mm rods and an LM8UU pair in each printed gantry block (the plotter's own)."""
from aicad import Assembly, Datum, mm, xyz
from aicad.parts import LinearBearing, Rod
from layout import *
from parts.gantry_block import GantryBlockL, GantryBlockR


class YRods(Assembly):
    def build(self):
        y0 = Y_F_IN - SEAT + 2 * mm
        self.fl = Datum.frame(at=(-RY, y0, ZY), normal="+y")
        self.fr = Datum.frame(at=(RY, y0, ZY), normal="+y")
        self.rod_l = Rod(8 * mm, length=YROD_LEN).on(self.fl)
        self.rod_r = Rod(8 * mm, length=YROD_LEN).on(self.fr)
        self.blk_l = GantryBlockL()
        self.blk_r = GantryBlockR()
        self.f_front = Datum.frame(at=(0 * mm, -28 * mm, 0 * mm), normal="+y")
        self.f_back = Datum.frame(at=(0 * mm, 4 * mm, 0 * mm), normal="+y")
        pts = [xyz(x=-RY, z=ZY), xyz(x=RY, z=ZY)]
        self.bear_front = LinearBearing("LM8UU").on(self.f_front).at_each(pts)
        self.bear_back = LinearBearing("LM8UU").on(self.f_back).at_each(pts)


__main_part__ = YRods
