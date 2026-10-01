from common import *
from cand2 import reach
from classify import bare
built, ref = [], []
for cap in sys.argv[1:]:
    for r in map(json.loads, open(f"{cap}/log.jsonl")):
        if not r.get("open"): continue
        s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
        m = face_map(s); o = [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
        d = reach(s, o)
        if d is None: continue
        (built if r["outcome"] == "built" else ref if bare(r["msg"]) else []).append(d / r["t"])
built.sort(); ref.sort()
print("built lowest ratios", [round(x, 3) for x in built[:10]])
for lim in (1.0, 1.05, 1.1, 1.25, 1.5, 2.0):
    print(lim, "built below", sum(x < lim for x in built), "bare refused below", sum(x < lim for x in ref), "of", len(ref))
