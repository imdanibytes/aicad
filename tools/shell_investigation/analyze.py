"""usage: analyze.py capdir rounds seed -> writes capdir/sigs_<seed>.json"""
from common import *
import random, collections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
cap, rounds, seed = sys.argv[1], int(sys.argv[2]), sys.argv[3]
recs = [json.loads(l) for l in open(f"{cap}/log.jsonl")]
recs = [r for r in recs if r.get("open")]
def load(r):
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
    m = face_map(s)
    return s, [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
def nshells(s):
    from OCP.TopAbs import TopAbs_SHELL
    m = ShapeMap(); TopExp.MapShapes_s(s, TopAbs_SHELL, m); return m.Extent()
def sig2(op):
    x = sig(op)
    if x[0] == "done": x = x + (nshells(op.Shape()),)
    return x
rng = random.Random(seed)
junk = []
order = [r for r in recs for _ in range(rounds)]
rng.shuffle(order)
out = collections.defaultdict(list)
for r in order:
    # churn the allocator
    for _ in range(rng.randrange(0, 30)):
        junk.append(BRepAlgoAPI_Fuse(BRepPrimAPI_MakeBox(1+rng.random(), 2, 3).Shape(), BRepPrimAPI_MakeSphere(1.5).Shape()).Shape())
    if len(junk) > 200: junk = junk[rng.randrange(0, 100):]
    s, o = load(r)
    out[r["id"]].append(sig2(raw_shell(s, o, r["t"])))
json.dump(out, open(f"{cap}/sigs_{seed}.json", "w"))
var = {k: v for k, v in out.items() if len(set(map(tuple, v))) > 1}
print(len(out), "cases,", len(var), "vary within process")
for k, v in var.items(): print(k, collections.Counter(map(tuple, v)))
