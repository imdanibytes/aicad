from aicad import *
from aicad.core.units import *
from aicad.parts import ONSRUD_63_620, EndMillSpec, cutting_force, DC52_500W
from aicad.parts.cutting import DESIGN_POINTS
print(DESIGN_POINTS)
STUB = EndMillSpec("STUB_1F_26", shank=6.35 * mm, d=6.35 * mm, flute_l=9.525 * mm, oal=44 * mm, flutes=1)
for m, fz, ap, ae in [("hardwood",0.04,6,0.5),("plywood",0.04,6,0.5),("aluminium_6061",0.02,1.5,0.2),("aluminium_6061",0.02,1.5,0.5),("aluminium_6061",0.03,1.5,0.2),("aluminium_6061",0.02,1,0.2)]:
    c = cutting_force(m, STUB, fz=fz * mm, ap=ap * mm, ae=ae * mm, spindle=DC52_500W, rpm=12000*rpm)
    print(m, fz, ap, ae, "ft", c.ft, "peak", c.peak, "across", c.across, "feed", c.feed, "axial", c.axial)
c = cutting_force("hardwood", STUB, fz=0.04*mm, ap=6*mm, ae=0.5*mm, spindle=DC52_500W, rpm=12000*rpm)
print(c)
