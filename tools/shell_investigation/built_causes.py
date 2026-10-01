from common import *
import collections, time
from aicad.kernel import explain
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.faces import FaceKey
from aicad.refs.tags import TagTable, Tag
c = collections.Counter(); secs = []
for cap in sys.argv[1:]:
    for r in map(json.loads, open(f"{cap}/log.jsonl")):
        if r["outcome"] != "built" or not r.get("open"): continue
        s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
        m = face_map(s); faces = [TopoDS.Face(m.FindKey(i)) for i in range(1, m.Extent() + 1)]
        target = TaggedShape(s, TagTable(faces={FaceKey(f): frozenset({Tag("base", f"f{i+1}")}) for i, f in enumerate(faces)}))
        opens = [faces[i - 1] for i in r["open"]]
        c["built"] += 1
        for name in ("_narrow_opening", "_colliding_walls"):
            t0 = time.time()
            if explain.cause_of(getattr(explain, name), target, r["t"], opens): c[name] += 1; print(name, cap, r["id"])
            if name == "_colliding_walls": secs.append(time.time() - t0)
        if explain.cause_of(explain._crowded_corner, target, opens): c["_crowded_corner"] += 1
print(dict(c)); secs.sort(); print("collide secs median %.3f max %.3f" % (secs[len(secs)//2], secs[-1]))
