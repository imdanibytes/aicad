from common import *
rows = json.load(open(f"{HERE}/classified.json"))
import collections
c = collections.Counter(); seen=set()
for cap, rid, kind, raw, th, thin in rows:
    if "did not hollow" not in kind: continue
    r = [json.loads(l) for l in open(f"{cap}/log.jsonl") if f'"{rid}"' in l][0]
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{rid}.brep", BRep_Builder())
    m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
    op = raw_shell(s, o, r["t"])
    err = int(op.MakeOffset().Error())
    small = []
    for f in (0.5, 0.25, 0.1):
        op2 = raw_shell(s, o, r["t"] * f)
        ok = not isinstance(op2, tuple) and op2.IsDone() and abs(volume(op2.Shape()) - volume(s)) > 1e-3 * volume(s)
        small.append(ok)
    k = (err, tuple(small), th)
    c[k] += 1
print(c)
