from common import *
from cand2 import reach
from classify import thin_pairs, bare
from OCP.BRepAdaptor import BRepAdaptor_Surface
want = sys.argv[1]; caps = sys.argv[2:]; k = 0
for cap in caps:
    for r in map(json.loads, open(f"{cap}/log.jsonl")):
        if r["outcome"] != "refused" or not r.get("open") or not bare(r["msg"]) or want not in r["msg"]: continue
        s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
        m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
        t = r["t"]; d = reach(s, o)
        if (d is not None and d < t) or thin_pairs(s, o, t): continue
        k += 1
        if k > 14: break
        types = [str(BRepAdaptor_Surface(f).GetType()).split('_')[-1] for f in faces_of(s)]
        print(r["id"], cap[-4:], r["opening_ref"], "t=%.2f" % t, "reach", d and round(d, 2), "bounds", [round(x, 1) for x in bounds(s)], {x: types.count(x) for x in set(types)})
