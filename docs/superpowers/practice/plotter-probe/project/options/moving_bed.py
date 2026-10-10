"""Option B for the kinematics, a sketch for the comparison (boxes and rods, not a design): the paper's bed moves in Y on two
8mm rods under a fixed portal that carries the X axis. Same 210 x 290mm pen travel, so the bed (A4 plus margin, 230 x
310mm) travels 290mm and the rods must span the bed's length plus its travel."""
from aicad import Assembly, Datum, mm
from aicad.parts import Rod
from layout import *
from options._slab import Slab

BED_L = 310 * mm
SPAN = BED_L + Y_TRAVEL + 2 * 6 * mm       # between the end towers' inner faces


class MovingBed(Assembly):
    def build(self):
        y0 = -SPAN / 2 - SEAT + 2 * mm
        self.fl = Datum.frame(at=(-RY, y0, ZY), normal="+y")
        self.fr = Datum.frame(at=(RY, y0, ZY), normal="+y")
        self.rod_l = Rod(8 * mm, length=SPAN + 2 * SEAT - 4 * mm).on(self.fl)
        self.rod_r = Rod(8 * mm, length=SPAN + 2 * SEAT - 4 * mm).on(self.fr)
        for i, (sx, sy) in enumerate([(-1, -1), (1, -1), (-1, 1), (1, 1)]):   # four towers, as the plotter's corners
            y = sy * (SPAN / 2 + TOWER_D / 2)
            self.add(f"tower_{i}", Slab(dx=TOWER_W, dy=TOWER_D, dz=TOWER_Z1 - FOOT_H).at(sx * RY, y, FOOT_H))
        self.bed = Slab(dx=230 * mm, dy=BED_L, dz=6 * mm).at(0 * mm, 0 * mm, ZY + 20 * mm)     # the bed, mid travel
        self.portal_l = Slab(dx=TOWER_W, dy=30 * mm, dz=ZX + 20 * mm).at(-RY, 0 * mm, FOOT_H)
        self.portal_r = Slab(dx=TOWER_W, dy=30 * mm, dz=ZX + 20 * mm).at(RY, 0 * mm, FOOT_H)


__main_part__ = MovingBed
