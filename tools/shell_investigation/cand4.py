from common import *
import re, collections, time
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepTools import BRepTools as BT
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.gp import gp_Pnt2d, gp_Pnt
from OCP.TopAbs import TopAbs_IN, TopAbs_VERTEX, TopAbs_REVERSED
from OCP.TopoDS import TopoDS_Compound
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AM
from aicad.kernel.faces import vertices_of
def inner_points(f, n):
    u0, u1, v0, v1 = BT.UVBounds_s(f); surf = BRepAdaptor_Surface(f); out = []
    for i in range(n):
        for j in range(n):
            u = u0 + (u1 - u0) * (i + .5) / n; v = v0 + (v1 - v0) * (j + .5) / n
            if BRepClass_FaceClassifier(f, gp_Pnt2d(u, v), 1e-7).State() != TopAbs_IN: continue
            pr = BRepLProp_SLProps(surf, u, v, 1, 1e-9)
            if not pr.IsNormalDefined(): continue
            nn = pr.Normal(); sg = -1 if f.Orientation() == TopAbs_REVERSED else 1
            p = pr.Value()
            out.append(((p.X(), p.Y(), p.Z()), (sg * nn.X(), sg * nn.Y(), sg * nn.Z())))
    return out
def collide(s, opens, t, n=4):
    a = AM(); TopExp.MapShapesAndAncestors_s(s, TopAbs_VERTEX, TopAbs_FACE, a)
    faces = [f for f in faces_of(s) if not any(f.IsSame(o) for o in opens)]
    touching = {}
    for f in faces:
        m = ShapeMap()
        for v in vertices_of(f):
            for g in a.FindFromKey(v): m.Add(g)
        touching[id(f)] = m
    worst = None
    for f in faces:
        others = [g for g in faces if not touching[id(f)].Contains(g)]
        if not others: continue
        comp = TopoDS_Compound(); bb = BRep_Builder(); bb.MakeCompound(comp)
        for g in others: bb.Add(comp, g)
        for p, nrm in inner_points(f, n):
            q = gp_Pnt(*(p[k] - t * nrm[k] for k in range(3)))
            d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(q).Vertex(), comp)
            if not d.IsDone() or d.NbSolution() == 0: continue
            if d.Value() < t - 1e-6 and (worst is None or d.Value() < worst[0]):
                worst = (d.Value(), p)
    return worst
if __name__ == "__main__":
    from classify import bare
    from cand2 import reach
    from cand3 import many_face_vertex
    c = collections.Counter(); times = []
    for cap in sys.argv[1:]:
        for r in map(json.loads, open(f"{cap}/log.jsonl")):
            if not r.get("open"): continue
            if r["outcome"] == "built": cls = "BUILT"
            elif bare(r["msg"]): cls = "bare:" + re.sub(r"^\S+: shell thickness=[\d.]+mm ", "", r["msg"])[:25]
            else: continue
            s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
            m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
            t = r["t"]; d = reach(s, o)
            a = d is not None and d < 1.05 * t
            t0 = time.time(); b = collide(s, o, t) is not None; times.append(time.time() - t0)
            v = many_face_vertex(s, o) > 3
            c[(cls, "narrow" if a else "-", "collide" if b else "-", "v4" if v else "-")] += 1
    for k, v in sorted(c.items()): print(v, k)
    times.sort(); print("collide secs median %.3f p95 %.3f max %.3f" % (times[len(times)//2], times[int(.95*len(times))], times[-1]))
