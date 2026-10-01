from common import *
rows = json.load(open(f"{HERE}/classified.json"))
from aicad.kernel.faces import centroid
import collections
c = collections.Counter()
for cap, rid, kind, raw, th, thin in rows:
    if "did not hollow" not in kind: continue
    r = [json.loads(l) for l in open(f"{cap}/log.jsonl") if f'"{rid}"' in l][0]
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{rid}.brep", BRep_Builder())
    m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
    op = raw_shell(s, o, r["t"])
    res = op.Shape()
    gen = sum(1 for f in faces_of(s) for _ in op.Generated(f))
    mod = sum(1 for f in faces_of(s) for _ in op.Modified(f))
    vi, vo = volume(s), volume(res)
    x0,y0,z0,x1,y1,z1 = bounds(s); X0,Y0,Z0,X1,Y1,Z1 = bounds(res)
    grow = max(X1-x1, Y1-y1, Z1-z1, x0-X0, y0-Y0, z0-Z0)
    key = ("gen0" if gen == 0 else "gen>0", "vol>=" if vo >= vi else "vol<", "outward" if grow > 1e-3 else "inside", "nface_in=%d out=%d" % (len(faces_of(s)), len(faces_of(res))) if len(rows) < 0 else "")
    c[key] += 1
    if c[key] <= 2: print(key, rid, cap.split('/')[-1], "t=%.3f vi=%.1f vo=%.1f grow=%.3f gen=%d mod=%d faces %d->%d open=%s" % (r["t"], vi, vo, grow, gen, mod, len(faces_of(s)), len(faces_of(res)), r.get("opening_ref")))
print(c)
