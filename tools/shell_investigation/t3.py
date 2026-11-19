from common import *
from aicad.kernel.blend_ops import chamfer, fillet
from aicad.kernel.op_guards import box
from aicad.kernel.faces import shared_edges, edges_of_keys, vertices_of
from OCP.TopAbs import TopAbs_VERTEX, TopAbs_EDGE
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AM
b = box("base", 30, 30, 30)
def val(s):
    a = AM(); TopExp.MapShapesAndAncestors_s(s, TopAbs_VERTEX, TopAbs_EDGE, a)
    return sorted({len(set(id(x) for x in a.FindFromIndex(i))) for i in range(1, a.Extent()+1)})
cases = {
 "front_top+front_left": shared_edges(b.ref("base","front"), b.ref("base","top")) + shared_edges(b.ref("base","front"), b.ref("base","left")),
 "front_left+front_bottom(not touching top)": shared_edges(b.ref("base","front"), b.ref("base","left")) + shared_edges(b.ref("base","front"), b.ref("base","bottom")),
 "front_left only": shared_edges(b.ref("base","front"), b.ref("base","left")),
 "front_top+top_left (both touch top)": shared_edges(b.ref("base","front"), b.ref("base","top")) + shared_edges(b.ref("base","top"), b.ref("base","left")),
}
for name, e in cases.items():
    for kind in ("chamfer", "fillet"):
        p = (chamfer if kind == "chamfer" else fillet)(b, e, 2, "ch")
        o = [k.face for k in p.ref("base", "top")]
        for opn in ("top", "bottom"):
            o = [k.face for k in p.ref("base", opn)]
            r = sig(raw_shell(p.shape, o, 1))
            print(kind, name, "open", opn, "hollow" if r[0]=="done" and r[1] < volume(p.shape)-1 else r[:2])
