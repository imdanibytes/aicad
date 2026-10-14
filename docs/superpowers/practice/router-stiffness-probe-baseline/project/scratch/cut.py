from aicad import *
from aicad.parts import EndMill, cutting_force, C3D_201, C3D_278Z, C3D_251, DC52_500W, Spindle
import aicad.parts as P
for name, mat, cut, fz, ap, ae in [
    ("wood rough slot", "hardwood", C3D_201, 0.04*mm, 2.5*mm, 6.35*mm),
    ("wood rough slot 3mm", "hardwood", C3D_201, 0.04*mm, 3.0*mm, 6.35*mm),
    ("plywood slot", "plywood", C3D_201, 0.04*mm, 3.0*mm, 6.35*mm),
    ("alu finish #201", "aluminium_6061", C3D_201, 0.03*mm, 4*mm, 0.2*mm),
    ("alu finish #278Z", "aluminium_6061", C3D_278Z, 0.03*mm, 5*mm, 0.2*mm),
    ("alu finish #278Z ae0.1", "aluminium_6061", C3D_278Z, 0.03*mm, 5*mm, 0.1*mm),
    ("alu finish #278Z ae0.3 ap3", "aluminium_6061", C3D_278Z, 0.05*mm, 3*mm, 0.3*mm),
]:
    c = cutting_force(mat, EndMill(cut) if not hasattr(cut,'part') else EndMill(cut.name), fz=fz, ap=ap, ae=ae)
    print("=====", name); print(c)
