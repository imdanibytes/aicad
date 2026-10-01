"""usage: classify.py capdir... : classify bare shell refusals"""
from common import *
import re, collections
from OCP.TopAbs import TopAbs_SHELL, TopAbs_REVERSED
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.GeomAbs import GeomAbs_Plane
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN
from aicad.kernel.faces import plane_normal, centroid, area, is_planar
names = {0:"NoError",1:"Unknown",2:"BadNormals",3:"C0Geometry",4:"NullOffset",5:"NotConnectedShell",6:"CannotTrimEdges",7:"CannotFuseVertices",8:"CannotExtentEdge",9:"UserBreak",10:"MixedConnectivity"}
def bare(m):
    m = re.sub(r"^\S+: ", "", m)
    return m.endswith("failed") or "did not hollow" in m or m.endswith("not a valid solid")
def thin_pairs(shape, opens, t):
    """planar face pairs, outward normals opposite, facing away from each other with material between, gap < 2t"""
    fs = [f for f in faces_of(shape) if is_planar(f)]
    op = {id(o) for o in opens}
    out = []
    cls = BRepClass3d_SolidClassifier(shape)
    for i, a in enumerate(fs):
        na = plane_normal(a); ca = centroid(a)
        for b in fs[i+1:]:
            nb = plane_normal(b)
            if sum(x*y for x, y in zip(na, nb)) > -1 + 1e-9: continue
            cb = centroid(b)
            d = sum((cb[k]-ca[k]) * na[k] for k in range(3))  # b's plane distance from a along a's outward normal
            gap = -d   # material lies on the -na side of a; b must lie on that side
            if gap <= 1e-9: continue
            oa = any(a.IsSame(o) for o in opens); ob = any(b.IsSame(o) for o in opens)
            need = (0 if oa else t) + (0 if ob else t)
            if gap >= need - 1e-9: continue
            # material between at midpoint of a's centroid projected
            mid = gp_Pnt(*[ca[k] - na[k] * gap / 2 for k in range(3)])
            cls.Perform(mid, 1e-7)
            if cls.State() != TopAbs_IN: continue
            out.append((round(gap, 3), need))
    return out
if __name__ == "__main__":
    rows = []
    for cap in sys.argv[1:]:
        for r in map(json.loads, open(f"{cap}/log.jsonl")):
            if r["outcome"] != "refused" or not r.get("open") or not bare(r["msg"]): continue
            s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
            m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
            op = raw_shell(s, o, r["t"])
            if isinstance(op, tuple): raw = ("raised", op[1][:50])
            elif not op.IsDone(): raw = ("notdone", names.get(int(op.MakeOffset().Error()), "?"))
            else:
                res = op.Shape(); sm = ShapeMap(); TopExp.MapShapes_s(res, TopAbs_SHELL, sm)
                raw = ("done", "valid" if is_valid(res) else "invalid", "vol<0" if volume(res) < 0 else ("vol>=in" if volume(res) >= volume(s) else "vol ok"), f"shells={sm.Extent()}")
            thin = thin_pairs(s, o, r["t"])
            kind = re.sub(r"^\S+: shell thickness=[\d.]+mm ", "", r["msg"])
            rows.append((cap, r["id"], kind, raw, bool(thin), thin[:2]))
    c = collections.Counter((k, raw, th) for _, _, k, raw, th, _ in rows)
    for k, v in sorted(c.items(), key=lambda x: -x[1]): print(v, k)
    json.dump(rows, open(f"{HERE}/classified.json", "w"))
