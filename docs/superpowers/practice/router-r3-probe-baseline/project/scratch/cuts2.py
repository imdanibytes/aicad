from aicad import *
from aicad.parts import Spindle, cutting_force
import sys; sys.path.insert(0, ".")
from parts.router import STUB_1F
sp = Spindle("DC52_500W", nose=45*mm)
for mat, fz, ap, ae in [("hardwood",0.04*mm,2.5*mm,6.35*mm),("plywood",0.04*mm,2.5*mm,6.35*mm),("aluminium_6061",0.02*mm,0.5*mm,6.35*mm),("aluminium_6061",0.02*mm,3*mm,0.2*mm),("aluminium_6061",0.02*mm,3*mm,0.5*mm),("aluminium_6061",0.02*mm,1*mm,0.5*mm)]:
    c = cutting_force(mat, STUB_1F, fz=fz, ap=ap, ae=ae, spindle=sp)
    print(mat, fz, ap, ae, "mean", c.ft, "peak", c.peak)
