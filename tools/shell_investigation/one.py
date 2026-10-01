from common import *
import collections, random
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
cap, rid, n, mode = sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4]
r = [json.loads(l) for l in open(f"{cap}/log.jsonl") if f'"{rid}"' in l][0]
def load():
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{rid}.brep", BRep_Builder())
    m = face_map(s); return s, [TopoDS.Face(m.FindKey(i)) for i in r["open"]]
c = collections.Counter(); seq = []
s, o = load()
junk = []
rng = random.Random(1)
for i in range(n):
    if mode == "reload": s, o = load()
    if mode == "churn":
        for _ in range(rng.randrange(50)): junk.append(BRepPrimAPI_MakeBox(1,2,3).Shape())
        s, o = load()
    x = sig(raw_shell(s, o, r["t"]))
    c[x] += 1; seq.append(list(c).index(x))
print(mode, dict(c)); print("".join(map(str, seq)))
