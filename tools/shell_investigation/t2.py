from common import *
from aicad.kernel.blend_ops import chamfer, fillet
from aicad.kernel.op_guards import box
from aicad.kernel.faces import shared_edges, edges_of_keys
b = box("base", 30, 30, 30)
for d in (0.3, 0.75, 1.5, 3):
    for which in ("one", "all_front"):
        if which == "one": e = shared_edges(b.ref("base","front"), b.ref("base","top"))
        else: e = edges_of_keys(b.ref("base","front"))
        p = chamfer(b, e, d, "ch")
        o = [k.face for k in p.ref("base", "top")]
        print(d, which, [sig(raw_shell(p.shape, o, t))[:2] for t in (0.25, 0.55, 1, 2)], volume(p.shape))
