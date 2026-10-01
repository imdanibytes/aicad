from common import *
from cand2 import reach
from cand3 import many_face_vertex
from classify import thin_pairs, bare
from OCP.BRepAdaptor import BRepAdaptor_Surface
import collections
want = sys.argv[1]; caps = sys.argv[2:]; k = 0; c = collections.Counter()
names = {0:"NoError",1:"Unknown",5:"NotConnectedShell"}
for cap in caps:
    for r in map(json.loads, open(f"{cap}/log.jsonl")):
        if r["outcome"] != "refused" or not r.get("open") or not bare(r["msg"]) or not r["msg"].endswith(want): continue
        s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
        m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
        t = r["t"]; d = reach(s, o)
        if (d is not None and d < t) or thin_pairs(s, o, t) or many_face_vertex(s, o) > 3: continue
        types = [str(BRepAdaptor_Surface(f).GetType()).split('_')[-1] for f in faces_of(s)]
        otypes = tuple(sorted(str(BRepAdaptor_Surface(f).GetType()).split('_')[-1] for f in o))
        op = raw_shell(s, o, t)
        err = "raised" if isinstance(op, tuple) else names.get(int(op.MakeOffset().Error()), "?") if not op.IsDone() else "done"
        key = (err, otypes, tuple(sorted(set(types) - {"Plane"})))
        c[key] += 1
        k += 1
        if k <= 8: print(r["id"], cap[-4:], r["opening_ref"], "t=%.2f" % t, "reach", d and round(d, 2), "bounds", [round(x, 1) for x in bounds(s)], {x: types.count(x) for x in set(types)}, err)
for x, v in c.most_common(): print(v, x)
