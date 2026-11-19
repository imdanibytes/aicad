from common import *
import collections, random, hashlib
from tests.kernel.test_fuzz_ops import REGRESSIONS, apply, planar_tags
from aicad.kernel.op_guards import box
from aicad.kernel.faces import area, centroid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeSphere
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
name, n = sys.argv[1], int(sys.argv[2])
(w,d,h), steps = REGRESSIONS[name]
k = max(i for i, s in enumerate(steps) if s[0] == "shell")
rng = random.Random(2); junk = []
c = collections.Counter()
for _ in range(n):
    for _ in range(rng.randrange(30)):
        junk.append(BRepAlgoAPI_Fuse(BRepPrimAPI_MakeBox(1+rng.random(),2,3).Shape(), BRepPrimAPI_MakeSphere(1.5).Shape()).Shape())
    part = box("base", w, d, h)
    for i, s in enumerate(steps[:k]):
        try: part = apply(part, i, *s)[0] or part
        except Exception: pass
    fp = hashlib.sha1(repr(sorted((round(area(f), 6), tuple(round(x, 6) for x in centroid(f))) for f in faces_of(part.shape))).encode()).hexdigest()[:8]
    tol = max(BRep_Tool.Tolerance_s(TopoDS.Edge(e)) for e in edges_of(part.shape))
    op, u, v, amount, pick = steps[k]
    tag = planar_tags(part)[pick % len(planar_tags(part))]
    faces = [kk.face for kk in part.ref(tag.feature, tag.role, tag.source)]
    c[(fp, round(tol, 9), str(tag), sig(raw_shell(part.shape, faces, amount / 2)))] += 1
for x, m in c.items(): print(m, x)
