from common import *
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.TopAbs import TopAbs_SHELL, TopAbs_SOLID
from aicad.kernel.faces import area
rows = json.load(open(f"{HERE}/classified.json"))
import collections
c = collections.Counter(); n=0
for cap, rid, kind, raw, th, thin in rows:
    if "did not hollow" not in kind or th: continue
    r = [json.loads(l) for l in open(f"{cap}/log.jsonl") if f'"{rid}"' in l][0]
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{rid}.brep", BRep_Builder())
    m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
    op = raw_shell(s, o, r["t"] * 0.1)
    if not isinstance(op, tuple) and op.IsDone() and abs(volume(op.Shape()) - volume(s)) > 1e-3 * volume(s): continue
    types = tuple(sorted(str(BRepAdaptor_Surface(f).GetType()).split('_')[-1] for f in o))
    sh = ShapeMap(); TopExp.MapShapes_s(s, TopAbs_SHELL, sh)
    key = (types, len(o), sh.Extent(), r["opening_ref"].split('.')[-1][:12])
    c[key] += 1; n += 1
    if n <= 8: print(rid, cap[-4:], r["opening_ref"], "t=%.2f"%r["t"], types, "shells", sh.Extent(), "areas", [round(area(f),1) for f in o], "nfaces", len(faces_of(s)))
for k,v in c.most_common(): print(v,k)
