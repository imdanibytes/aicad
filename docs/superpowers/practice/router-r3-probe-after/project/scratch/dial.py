from aicad import *
from aicad.kits import mech
from parts.router import *
from parts.router import Router as R0


class Probe(R0):
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        mid = (x.to(0 * mm), y.to(0 * mm), z.to(0 * mm))
        wood = tip_cut(self.end_mill, "hardwood", self.fz, self.x.spindle)
        yield mech.tip_ok(self.x.spindle.nut, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z], at=[mid],
                          measured=[mech.Dial(along="x", moved=0.11 * mm, force=30 * N, resolution=0.01 * mm, at=mid),
                                    mech.Dial(along="y", moved=0.06 * mm, force=30 * N, resolution=0.01 * mm, at=mid),
                                    mech.Dial(along="z", moved=0.05 * mm, force=30 * N, resolution=0.01 * mm, at=mid)],
                          name="tip_ok collet")


__main_part__ = Probe
