from aicad import *
from aicad.parts import EndMill, EndMillSpec, cutting_force, Spindle
STUB = EndMillSpec(name="STUB_1_4", shank=6.35*mm, d=6.35*mm, flute_l=9.525*mm, oal=38.1*mm, flutes=2)
c = EndMill(spec=STUB, collet="ERM11") if False else EndMill(spec=STUB)
sp = Spindle("DC52_500W", nose=45*mm)
import re
for mat, fz, ap, ae in [("hardwood",0.08,3,6.35),("hardwood",0.1,6,6.35),("hardwood",0.1,6,1.0),("plywood",0.1,6,1.0),("aluminium_6061",0.07,3,0.3),("aluminium_6061",0.07,5,0.3),("aluminium_6061",0.07,3,0.5),("aluminium_6061",0.1,5,0.5)]:
    a = cutting_force(mat, c, fz=fz*mm, ap=ap*mm, ae=ae*mm, spindle=sp)
    s = str(a)
    print(mat, fz,ap,ae, s[:12], "| peak", re.search(r"peak ([\d.]+N)", s).group(1), "| cut.ft",a.ft, "feed", a.feed, "across", a.across, "axial", a.axial, "peak", a.peak)
