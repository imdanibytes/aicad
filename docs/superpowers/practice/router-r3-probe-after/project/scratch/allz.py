from aicad import *
from aicad.kits import mech
from parts.router import *
from parts.router import Router as R0


class Probe(R0):
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        poses = [(x.to(a * mm), y.to(b * mm), z.to(c * mm)) for c in (40, 0) for a in (-150, 0, 150) for b in (-150, 0, 150)]
        wood, al = (tip_cut(self.end_mill, m, self.fz, self.x.spindle) for m in ("hardwood", "aluminium_6061"))
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=FINISH_WOOD, cut=wood, within=0.1 * mm, by=[x, y, z],
                          at=poses, name="tip_ok wood_z")
        yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=FINISH_AL, cut=al, within=0.025 * mm, by=[x, y, z],
                          at=poses, name="tip_ok al_z")


__main_part__ = Probe
