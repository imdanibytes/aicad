from common import *
from aicad.kernel.blend_ops import chamfer, shell, fillet
from aicad.kernel.op_guards import box
from aicad.kernel.faces import shared_edges
from aicad.kernel.tagged import KernelOpError
b = box("base", 20, 20, 20)
for d in (0.5, 2, 5):
    p = chamfer(b, shared_edges(b.ref("base","back"), b.ref("base","bottom")), d, "ch")
    o = [k.face for k in p.ref("ch", "faces")]
    for t in (0.5, 1, 3):
        print(d, t, sig(raw_shell(p.shape, o, t)), volume(p.shape))
s = TopoDS_Shape(); BRepTools.Read_s(s, f"{HERE}/cap1/20180_26.brep", BRep_Builder()); print(bounds(s), [round(volume(s),1)])
