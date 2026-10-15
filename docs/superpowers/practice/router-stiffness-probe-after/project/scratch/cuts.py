from aicad import *
from aicad.parts import EndMill, cutting_force, Spindle
c = EndMill("C3D_201")
for fz, ap, ae in [(0.05,3,0.25),(0.05,5,0.2),(0.04,3,0.5),(0.05,6,0.5)]:
    a = cutting_force("aluminium_6061", c, fz=fz*mm, ap=ap*mm, ae=ae*mm, spindle=Spindle("DC52_500W", nose=45*mm))
    s = str(a)
    print(fz,ap,ae, s[:60], "| peak", s[s.find("peak"):s.find("peak")+40])
