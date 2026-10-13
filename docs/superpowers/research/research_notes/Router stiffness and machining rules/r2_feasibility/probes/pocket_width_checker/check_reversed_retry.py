"""Checker: is a face.Reversed() retry of BRepOffsetAPI_MakeOffset(...).Perform(-t) safe (the pocket_width note's R
cases call every reversed result "done and correct")? Faces with a concentric round hole whose circle runs either way
(gp_Ax2 axis +z or -z, the wire then oriented as a hole by MakeFace.Add), as built and reversed; loops read by radius
and extent. Then aicad's own sections._loops_core (outline in by t, holes out by t) on case F.
Run: cd <worktree> && uv run python "<probes>/pocket_width_checker/check_reversed_retry.py"
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.TopoDS import TopoDS

from check_makeoffset import circle, face, rect, run

t = 0.5
for oname, outer in (("disc r10", lambda: circle(10)), ("square 20", lambda: rect(20, 20))):
    for axis in (+1, -1):
        hole = circle(8, axis=axis)
        try:
            f = face(outer(), hole)
        except AssertionError:
            print(f"{oname}, r8 hole axis {axis:+d}: face invalid")
            continue
        fr = TopoDS.Face(f.Reversed())
        for jn, j in (("Arc", GeomAbs_Arc), ("Int", GeomAbs_Intersection)):
            print(f"{oname}, r8 hole (circle axis {axis:+d}) {jn}: as built {run(f, j, t)}")
            print(f"{'':>30s} reversed {run(fr, j, t)}   truth: outline in by {t}, hole r{8 + t}")

from aicad.kernel import sections  # noqa: E402
from check_makeoffset import face as F  # noqa: E402
f = F(circle(20), rect(4, 4, 3, 2, cw=True))
lc = sections._loops_core(f, 0.5)
print("case F, sections._loops_core:", [(round(a, 3), s) for a, _c, _S, s in lc] if lc else lc,
      "truth 1194.591 - 25 = 1169.591")
