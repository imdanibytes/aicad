import os
from aicad import *
from aicad.kits import mech
from parts.router import *
from parts.router import Router as R0

DIALS = {"x": 0.11, "y": 0.06, "z": 0.05}


class Probe(R0):
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        mid = (x.to(0 * mm), y.to(0 * mm), z.to(0 * mm))
        for a in os.environ.get("AX", "xyz"):
            yield mech.tip_ok(self.x.spindle.nut, self.y.spoil, load=30 * N, within=0.1 * mm, by=[x, y, z], at=[mid],
                              measured=[mech.Dial(along=a, moved=DIALS[a] * mm, force=30 * N, resolution=0.01 * mm, at=mid)],
                              name=f"tip_ok dial_{a}")


__main_part__ = Probe
