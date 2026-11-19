"""usage: acc.py capdir rounds seed [ids...] : run aicad ops.shell on reloaded inputs; report varying outcomes"""
from common import *
import random, collections, hashlib, re
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from aicad.kernel import ops
from aicad.kernel import blend_ops
from aicad.kernel.tagged import TaggedShape, KernelOpError
from aicad.kernel.history import FaceKey
from aicad.kernel.faces import area, centroid
from aicad.refs.tags import TagTable, Tag
from aicad.refs.faceset import FaceSet
cap, rounds, seed = sys.argv[1], int(sys.argv[2]), sys.argv[3]
ids = set(sys.argv[4:])
recs = [json.loads(l) for l in open(f"{cap}/log.jsonl")]
recs = [r for r in recs if r.get("open") and (not ids or r["id"] in ids)]
def load(r):
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
    m = face_map(s)
    faces = [TopoDS.Face(m.FindKey(i)) for i in range(1, m.Extent() + 1)]
    table = TagTable(faces={FaceKey(f): frozenset({Tag("base", f"f{i+1}")}) for i, f in enumerate(faces)})
    keys = tuple(FaceKey(faces[i - 1]) for i in r["open"])
    return TaggedShape(s, table), FaceSet(Tag("base", "open"), keys, None)
def outcome(r):
    t, o = load(r)
    try:
        res = blend_ops.shell(t, o, r["t"], "shell1")
    except KernelOpError as e:
        return ("refused", e.code, re.sub(r"\(-?[\d.]+, -?[\d.]+, -?[\d.]+\)", "(..)", str(e))[:160])
    except Exception as e:
        return ("RAISED", type(e).__name__, str(e)[:100])
    s = res.shape
    fp = sorted((round(area(f), 3), tuple(round(c, 3) for c in centroid(f))) for f in faces_of(s))
    return ("built", round(volume(s), 4), len(fp), hashlib.sha1(repr(fp).encode()).hexdigest()[:10])
rng = random.Random(seed)
junk = []
order = [r for r in recs for _ in range(rounds)]
rng.shuffle(order)
out = collections.defaultdict(list)
for r in order:
    for _ in range(rng.randrange(0, 30)):
        junk.append(BRepAlgoAPI_Fuse(BRepPrimAPI_MakeBox(1+rng.random(), 2, 3).Shape(), BRepPrimAPI_MakeSphere(1.5).Shape()).Shape())
    if len(junk) > 200: junk = junk[rng.randrange(0, 100):]
    out[r["id"]].append(outcome(r))
json.dump(out, open(f"{cap}/acc_{seed}.json", "w"))
var = {k: collections.Counter(v) for k, v in out.items() if len(set(v)) > 1}
crit = [k for k, c in var.items() if len({x for x in c if x[0] == "built"}) > 1]
print(len(out), "cases,", len(var), "vary;", len(crit), "with >1 distinct BUILT result")
for k, c in var.items(): print(("CRIT " if k in crit else "     ") + k, dict(c))
