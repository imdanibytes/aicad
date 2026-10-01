from common import *
import collections
from aicad.kernel import explain
import explain_old
from aicad.kernel.tagged import TaggedShape
from aicad.kernel.faces import FaceKey
from aicad.refs.tags import TagTable, Tag
best = {}
orig = explain._facing
def spy(q, n, compound, others, thickness):
    global cur
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    ext = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*q)).Vertex(), compound)
    if ext.IsDone() and ext.NbSolution() and ext.Value() <= thickness + 1e-6:
        for k in range(1, ext.NbSolution()+1):
            sup = ext.SupportOnShape2(k); at = ext.PointOnShape2(k); pt = (at.X(), at.Y(), at.Z())
            for f in others:
                subs = [f] if sup.ShapeType() == 4 else (explain.edges_of(f) if sup.ShapeType() == 6 else explain.vertices_of(f) if False else __import__("aicad.kernel.faces", fromlist=["x"]).vertices_of(f))
                if any(s.IsSame(sup) for s in subs):
                    try: d = explain._dot(n, explain._normal_of(f, pt))
                    except Exception: continue
                    best[cur] = min(best.get(cur, 9), d)
    return orig(q, n, compound, others, thickness)
explain._facing = spy
ids = set(sys.argv[2:])
cap = sys.argv[1]
for r in map(json.loads, open(f"{cap}/log.jsonl")):
    if r["id"] not in ids: continue
    s = TopoDS_Shape(); BRepTools.Read_s(s, f"{cap}/{r['id']}.brep", BRep_Builder())
    m = face_map(s); faces = [TopoDS.Face(m.FindKey(i)) for i in range(1, m.Extent() + 1)]
    target = TaggedShape(s, TagTable(faces={FaceKey(f): frozenset({Tag("base", f"f{i+1}")}) for i, f in enumerate(faces)}))
    cur = r["id"]
    explain._colliding_walls(target, r["t"], [faces[i - 1] for i in r["open"]])
print(sorted((round(v, 2), k) for k, v in best.items()))
