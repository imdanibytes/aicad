from common import *
import re, collections
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools as BT
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.TopoDS import TopoDS_Compound
from OCP.gp import gp_Pnt2d, gp_Pnt
from OCP.TopAbs import TopAbs_IN, TopAbs_ON
from classify import thin_pairs, bare
def narrow(s, opens, t, n=9):
    others = TopoDS_Compound(); bb = BRep_Builder(); bb.MakeCompound(others)
    for f in faces_of(s):
        if not any(f.IsSame(o) for o in opens): bb.Add(others, f)
    best = 0.0
    for f in opens:
        u0, u1, v0, v1 = BT.UVBounds_s(f)
        surf = BRepAdaptor_Surface(f)
        for i in range(n):
            for j in range(n):
                u = u0 + (u1 - u0) * (i + .5) / n; v = v0 + (v1 - v0) * (j + .5) / n
                if BRepClass_FaceClassifier(f, gp_Pnt2d(u, v), 1e-7).State() != TopAbs_IN: continue
                d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(surf.Value(u, v)).Vertex(), others)
                if d.IsDone(): best = max(best, d.Value())
    return best
if __name__ == "__main__":
    c = collections.Counter()
    for cap in sys.argv[1:]:
        for r in map(json.loads, open(f"{cap}/log.jsonl")):
            if not r.get("open"): continue
            if r["outcome"] == "built": cls = "BUILT"
            elif bare(r["msg"]): cls = "bare:" + re.sub(r"^\S+: shell thickness=[\d.]+mm ", "", r["msg"])[:25]
            else: continue
            s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
            m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
            t = r["t"]
            a = narrow(s, o, t) < t
            b = bool(thin_pairs(s, o, t))
            c[(cls, "narrow" if a else "-", "thin" if b else "-")] += 1
    for k, v in sorted(c.items()): print(v, k)
