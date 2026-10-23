from aicad import *
from aicad.parts import EndMill, EndMillSpec, ONSRUD_63_620, C3D_201, Spindle, cutting_force
sp = Spindle("DC52_500W", nose=45*mm)
for name, em in ():
    print("=====", name, em)
for mat, em, fz, ap, ae in [
  ("hardwood", ONSRUD_63_620, 0.04*mm, 2.5*mm, 6.35*mm),
  ("hardwood", ONSRUD_63_620, 0.04*mm, 6*mm, 0.5*mm),
  ("plywood", ONSRUD_63_620, 0.04*mm, 6*mm, 0.5*mm),
  ("aluminium_6061", ONSRUD_63_620, 0.02*mm, 0.5*mm, 0.5*mm),
  ("aluminium_6061", C3D_201, 0.02*mm, 3*mm, 0.2*mm),
  ("aluminium_6061", C3D_201, 0.02*mm, 1*mm, 0.5*mm),
  ]:
    c = cutting_force(mat, em, fz=fz, ap=ap, ae=ae, spindle=sp)
    print(mat, em.name if hasattr(em,'name') else em, fz, ap, ae, "ft", c.ft, "feed", c.feed, "across", c.across, "axial", c.axial, "peak", c.peak)
print(C3D_201, ONSRUD_63_620)
