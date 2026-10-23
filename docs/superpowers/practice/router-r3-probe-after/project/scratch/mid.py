from aicad import *
from aicad.kits import mech
from parts.router import *
from parts.router import Router as R0


class Probe(R0):
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        mid = (x.to(0 * mm), y.to(0 * mm), z.to(0 * mm))
        yield mech.tip_ok(self.x.spindle.nut, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z], at=[mid],
                          name="tip_ok collet30")
        wood, al = (tip_cut(self.end_mill, m, self.fz, self.x.spindle) for m in ("hardwood", "aluminium_6061"))
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=FINISH_WOOD, cut=wood, within=0.1 * mm, by=[x, y, z],
                          at=[mid], name="tip_ok wood_mid")
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=FINISH_AL, cut=al, within=0.025 * mm, by=[x, y, z],
                          at=[mid], name="tip_ok al_mid")
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=CUT, within=0.3 * mm, by=[x, y, z], at=[mid],
                          name="tip_ok rough30_mid")


__main_part__ = Probe
