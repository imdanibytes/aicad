from common import *
import re, collections, time
from aicad.kernel import ops
from aicad.kernel import blend_ops
from aicad.kernel.tagged import TaggedShape, KernelOpError
from aicad.kernel.faces import FaceKey
from aicad.refs.tags import TagTable, Tag
from aicad.refs.faceset import FaceSet
from classify import bare
c = collections.Counter(); before = collections.Counter(); secs = []
for cap in sys.argv[1:]:
    for r in map(json.loads, open(f"{cap}/log.jsonl")):
        if r["outcome"] != "refused" or not r.get("open"): continue
        s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
        m = face_map(s); faces = [TopoDS.Face(m.FindKey(i)) for i in range(1, m.Extent() + 1)]
        table = TagTable(faces={FaceKey(f): frozenset({Tag("base", f"f{i+1}")}) for i, f in enumerate(faces)})
        t0 = time.time()
        try:
            blend_ops.shell(TaggedShape(s, table), FaceSet(Tag("base", "open"), tuple(FaceKey(faces[i-1]) for i in r["open"]), None), r["t"], "shell1")
            c["BUILT now"] += 1; print("BUILT NOW", cap, r["id"], r["msg"][:150]); continue
        except KernelOpError as e:
            msg = str(e); st = getattr(e, "builder_status", None)
        secs.append(time.time() - t0)
        before["bare" if bare(r["msg"]) else "caused"] += 1
        k = re.sub(r"^\S+: shell thickness=[\d.]+mm ", "", msg)
        k = "BARE " + k + " | " + str(st).split(": ")[-1] if bare(msg) else re.sub(r"[\d.]+mm", "N", re.sub(r"base\.f\d+", "F", re.sub(r"\(.*", "", k)))[:45]
        c[k] += 1
print("before", dict(before))
for k, v in c.most_common(): print(v, k)
secs.sort(); print("refusal secs median %.3f p95 %.3f max %.3f" % (secs[len(secs)//2], secs[int(.95*len(secs))], secs[-1]))
print("total", sum(c.values()))
