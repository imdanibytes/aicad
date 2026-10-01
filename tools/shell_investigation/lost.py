from common import *
import collections
from aicad.kernel import explain
import explain_old
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.faces import FaceKey
from aicad.refs.tags import TagTable, Tag
from OCP.BRepAdaptor import BRepAdaptor_Surface
c = collections.Counter()
for cap in sys.argv[1:]:
    for r in map(json.loads, open(f"{cap}/log.jsonl")):
        if r["outcome"] != "refused" or not r.get("open"): continue
        s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
        m = face_map(s); faces = [TopoDS.Face(m.FindKey(i)) for i in range(1, m.Extent() + 1)]
        target = TaggedShape(s, TagTable(faces={FaceKey(f): frozenset({Tag("base", f"f{i+1}")}) for i, f in enumerate(faces)}))
        opens = [faces[i - 1] for i in r["open"]]
        o = explain_old.cause_of(explain_old._colliding_walls, target, r["t"], opens)
        n = explain.cause_of(explain._colliding_walls, target, r["t"], opens)
        if o and not n:
            c["lost"] += 1
            kinds = collections.Counter(int(BRepAdaptor_Surface(f).GetType()) for f in faces)
            print(r["id"], round(r["t"], 3), o[:150], dict(kinds))
        if n and not o: c["gained"] += 1
print(dict(c))
