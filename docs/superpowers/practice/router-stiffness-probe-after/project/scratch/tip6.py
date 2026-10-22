from aicad import *
from aicad.kits import mech
from aicad.parts import EndMillSpec, cutting_force, EndMill, Spindle
from parts.router import Router as R0

STUB = EndMillSpec(name="STUB_1_4", shank=6.35*mm, d=6.35*mm, flute_l=9.525*mm, oal=38.1*mm, flutes=2)
SP = Spindle("DC52_500W", nose=45*mm)
COMBOS = {"a15_02": (1.5, 0.2), "a10_02": (1.0, 0.2), "a075_015": (0.75, 0.15), "a3_01": (3, 0.1), "a06_02":(0.6,0.2)}
CUTS = {k: cutting_force("aluminium_6061", EndMill(spec=STUB), fz=0.07*mm, ap=ap*mm, ae=ae*mm, spindle=SP) for k,(ap,ae) in COMBOS.items()}
import sys
for k,c in CUTS.items(): print(k, COMBOS[k], "mean", c.ft, "peak", c.peak, "across", c.across, file=sys.stderr)

class Router(R0):
    end_mill: EndMillSpec = STUB
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        for k,c in CUTS.items():
            yield mech.tip_ok(self.x.cutter.tip, self.y.spoil, load=c, within=0.025*mm, by=[x, y, z], name="c_"+k)

__main_part__ = Router
