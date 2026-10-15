from aicad import *
from aicad.parts import EndMill, cutting_force, Spindle, ONSRUD_63_620
c = EndMill("ONSRUD_63_620")
sp = Spindle("DC52_500W", nose=45*mm)
for mat, fz, ap, ae in [("hardwood",0.04,2.5,6.35),("hardwood",0.08,2.5,6.35),("hardwood",0.12,2.5,6.35),("plywood",0.1,2.5,6.35),("aluminium_6061",0.05,3,0.25),("aluminium_6061",0.06,3,0.3),("aluminium_6061",0.06,3,0.5),("aluminium_6061",0.06,3,1.0)]:
    a = cutting_force(mat, c, fz=fz*mm, ap=ap*mm, ae=ae*mm, spindle=sp)
    s = str(a)
    i = s.find("peak")
    print(mat, fz,ap,ae, s[:12], "| ", s[i:i+30], "|", s[s.find("slot means"):s.find("slot means")+80] if "slot means" in s else s[s.find("by the slot"):s.find("by the slot")+200])
