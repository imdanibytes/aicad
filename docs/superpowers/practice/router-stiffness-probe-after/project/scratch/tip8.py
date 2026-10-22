import sys
from aicad import *
from aicad.kits import mech
from aicad.parts import cutting_force, EndMill, Spindle
from parts.router import Router as R0, STUB

SP = Spindle("DC52_500W", nose=45*mm)
C1 = cutting_force("aluminium_6061", EndMill(spec=STUB), fz=0.07*mm, ap=3*mm, ae=0.3*mm, spindle=SP)
print("a3_03 mean", C1.ft, "peak", C1.peak, file=sys.stderr)

class Router(R0):
    def checks(self):
        x, y, z = self.x.travel, self.y.travel, self.x.ztravel
        t, w = self.x.cutter.tip, self.y.spoil
        yield mech.tip_ok(t, w, load=10*N, within=0.025*mm, by=[x, y, z], name="t_10N")
        yield mech.tip_ok(t, w, load=3*N, within=0.025*mm, by=[x, y, z], name="t_3N")
        yield mech.tip_ok(t, w, load=C1, within=0.05*mm, by=[x, y, z], name="t_a3")

__main_part__ = Router
