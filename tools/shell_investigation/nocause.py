from common import *
import re
from cand import narrow
from classify import thin_pairs, bare
from OCP.BRepAdaptor import BRepAdaptor_Surface
from aicad.kernel.faces import area, centroid, is_planar, plane_normal
want = sys.argv[1]; caps = sys.argv[2:]
k = 0
for cap in caps:
    for r in map(json.loads, open(f"{cap}/log.jsonl")):
        if r["outcome"] != "refused" or not r.get("open") or not bare(r["msg"]) or want not in r["msg"]: continue
        s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
        m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
        t = r["t"]
        if narrow(s, o, t) < t or thin_pairs(s, o, t): continue
        k += 1
        if k > 10: break
        types = [str(BRepAdaptor_Surface(f).GetType()).split('_')[-1] for f in faces_of(s)]
        print(r["id"], cap[-4:], r["opening_ref"], "t=%.2f" % t, "bounds", [round(x, 1) for x in bounds(s)], "faces", len(types), {x: types.count(x) for x in set(types)}, "narrow=%.2f" % narrow(s, o, t), "feature", r["feature"])
