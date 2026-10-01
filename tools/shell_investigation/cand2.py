from common import *
import re, collections
from OCP.BRepAdaptor import BRepAdaptor_Surface, BRepAdaptor_Curve
from OCP.BRepTools import BRepTools as BT
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
from OCP.gp import gp_Pnt2d
from OCP.TopAbs import TopAbs_IN, TopAbs_EDGE, TopAbs_FACE
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from aicad.kernel.faces import is_planar, plane_normal, centroid
def samples(f, n):
    u0, u1, v0, v1 = BT.UVBounds_s(f); surf = BRepAdaptor_Surface(f); out = []
    for i in range(n):
        for j in range(n):
            u = u0 + (u1 - u0) * (i + .5) / n; v = v0 + (v1 - v0) * (j + .5) / n
            if BRepClass_FaceClassifier(f, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
                p = surf.Value(u, v); out.append((p.X(), p.Y(), p.Z()))
    return out
def reach(s, opens, n=15):
    """how far into the material the opening reaches past its neighbours (max over its points of the least
    depth behind a neighbour across a convex edge); None if it cannot say"""
    anc = AncestorMap(); TopExp.MapShapesAndAncestors_s(s, TopAbs_EDGE, TopAbs_FACE, anc)
    nbrs = []
    for f in opens:
        pts = samples(f, 5)
        if not pts: continue
        for e in edges_of(f):
            if not anc.Contains(e): continue
            for g in anc.FindFromKey(e):
                g = TopoDS.Face(g)
                if any(g.IsSame(o) for o in opens) or any(g.IsSame(x) for x in nbrs): continue
                if is_planar(g):
                    nrm = plane_normal(g); c = centroid(g)
                    # concave edge: the opening lies outside g's plane
                    c0 = centroid(f)
                    if sum((c0[k] - c[k]) * nrm[k] for k in range(3)) > 1e-7: continue
                nbrs.append(g)
    if not nbrs: return None
    best = 0.0
    for f in opens:
        for p in samples(f, n):
            least = float("inf")
            for g in nbrs:
                if is_planar(g):
                    nrm = plane_normal(g); c = centroid(g)
                    d = -sum((p[k] - c[k]) * nrm[k] for k in range(3))
                else:
                    x = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex(), g)
                    d = x.Value() if x.IsDone() else float("inf")
                least = min(least, d)
            best = max(best, least)
    return best
from OCP.gp import gp_Pnt
if __name__ == "__main__":
    from classify import thin_pairs, bare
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
            c[(cls, "narrow" if a else "-", "thin" if b else "-")] += 1
            if cls == "BUILT" and a: print("FP narrow", r["id"], cap[-4:], d, t)
    for k, v in sorted(c.items()): print(v, k)
