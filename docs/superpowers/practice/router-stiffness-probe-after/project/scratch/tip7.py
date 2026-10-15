import sys
from aicad import *
from aicad.kits import mech
from aicad.parts import EndMillSpec, cutting_force, EndMill, Spindle
from parts.router import Router as R0

STUB2 = EndMillSpec(name="STUB2_1_4", shank=6.35*mm, d=6.35*mm, flute_l=12.7*mm, oal=50.8*mm, flutes=2,
                    source="RTJ Tool 1/4 dia 2 flute 1/2 LOC stub length uncoated carbide, 2in overall (rtjtool.com)")
SP = Spindle("DC52_500W", nose=45*mm)
COMBOS = {"a10_02": (1.0, 0.2), "a05_01": (0.5, 0.1), "a03_005": (0.3, 0.05), "a2_005":(2,0.05)}
CUTS = {k: cutting_force("aluminium_6061", EndMill(spec=STUB2), fz=0.07*mm, ap=ap*mm, ae=ae*mm, spindle=SP) for k,(ap,ae) in COMBOS.items()}
for k,c in CUTS.items(): print(k, COMBOS[k], "mean", c.ft, "peak", c.peak, file=sys.stderr)

class Router(R0):
    end_mill: EndMillSpec = STUB2
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        t, w = self.x.cutter.tip, self.y.spoil
        yield mech.tip_ok(t, w, load=30*N, within=0.1*mm, by=[x, y, z], name="wood")
        for k,c in CUTS.items():
            yield mech.tip_ok(t, w, load=c, within=0.025*mm, by=[x, y, z], name="c_"+k)

__main_part__ = Router
