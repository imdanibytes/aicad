"""Option B for the guides, Y axis only: two MGN12 rails (400mm) and an MGN12H carriage on each, a printed 26 x 56 x 8mm
plate standing in for each gantry mount (a sketch for the comparison: not a design, no screws). Same 312mm rail spacing."""
from aicad import Assembly, deg, joint, mm
from aicad.parts import Carriage, Rail
from layout import *
from options._slab import Slab


class YRails(Assembly):
    def build(self):
        self.rail_l = Rail("MGN12", length=400 * mm).at(-RY, -62 * mm, ZY, turn=90 * deg)
        self.rail_r = Rail("MGN12", length=400 * mm).at(RY, -62 * mm, ZY, turn=90 * deg)
        self.car_l = Carriage("MGN12H")
        self.car_r = Carriage("MGN12H")
        joint(self.rail_l.top, self.car_l.rail)
        joint(self.rail_r.top, self.car_r.rail)
        self.mount_l = Slab(dx=26 * mm, dy=56 * mm, dz=8 * mm).on(self.car_l.top)
        self.mount_r = Slab(dx=26 * mm, dy=56 * mm, dz=8 * mm).on(self.car_r.top)


__main_part__ = YRails
