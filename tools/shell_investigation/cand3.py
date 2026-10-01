from common import *
import re, collections
from OCP.TopAbs import TopAbs_VERTEX
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AM
from aicad.kernel.faces import vertices_of
def many_face_vertex(s, opens):
    a = AM(); TopExp.MapShapesAndAncestors_s(s, TopAbs_VERTEX, TopAbs_FACE, a)
    worst = 0
    for f in opens:
        for v in vertices_of(f):
            fs = ShapeMap()
            for x in a.FindFromKey(v): fs.Add(x)
            worst = max(worst, fs.Extent())
    return worst
if __name__ == "__main__":
    from classify import thin_pairs, bare
    from cand2 import reach
    c = collections.Counter()
    for cap in sys.argv[1:]:
        for r in map(json.loads, open(f"{cap}/log.jsonl")):
            if not r.get("open"): continue
            if r["outcome"] == "built": cls = "BUILT"
            elif bare(r["msg"]): cls = "bare:" + re.sub(r"^\S+: shell thickness=[\d.]+mm ", "", r["msg"])[:25]
            else: continue
            s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
            m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
            t = r["t"]; d = reach(s, o)
            a = d is not None and d < t - 1e-6
            b = bool(thin_pairs(s, o, t))
            v = many_face_vertex(s, o)
            c[(cls, "narrow" if a else "-", "thin" if b else "-", "v%d" % min(v, 5))] += 1
    for k, v in sorted(c.items()): print(v, k)
