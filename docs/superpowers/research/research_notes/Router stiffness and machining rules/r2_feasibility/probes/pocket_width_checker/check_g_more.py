"""Checker (pure OCP): more polygonal holes under GeomAbs_Intersection (pocket_width case G: "not done at any t"):
a hexagonal hole, an L-shaped (non-convex) hole, a tiny 0.5mm square hole, a hole in a hexagonal outline, and a
polygonal hole built from a circle-free outline with one arc edge (a D-shaped hole). t = 0.5.
Run: cd <worktree> && uv run python "<probes>/pocket_width_checker/check_g_more.py"
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import io, contextlib
with contextlib.redirect_stdout(io.StringIO()):
    from check_makeoffset import circle, face, rect, run  # noqa: E402
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.gp import gp_Pnt


def poly(pts, cw=False):
    p = BRepBuilderAPI_MakePolygon()
    for x, y in (pts[::-1] if cw else pts):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return p.Wire()


hexagon = lambda r, cw=False: poly([(r * math.cos(math.radians(60 * k)), r * math.sin(math.radians(60 * k))) for k in range(6)], cw)
L_hole = poly([(0, 0), (6, 0), (6, 2), (2, 2), (2, 6), (0, 6)], cw=True)
# a D-shaped hole: a line and an arc (cw)
a = gp_Pnt(-3, 0, 0); b = gp_Pnt(3, 0, 0); m = gp_Pnt(0, -3, 0)
d_hole = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(a, b).Edge(),
                                 BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(b, m, a).Value()).Edge()).Wire()
cases = {
    "40x30, hexagonal hole r4": face(rect(40, 30), hexagon(4, cw=True)),
    "40x30, L-shaped hole": face(rect(40, 30), L_hole),
    "40x30, 0.5 square hole at (5,5)": face(rect(40, 30), rect(0.5, 0.5, 5, 5, cw=True)),
    "hexagon r20 outline, 4x4 hole": face(hexagon(20), rect(4, 4, 3, 2, cw=True)),
    "40x30, D-shaped hole (line + arc)": face(rect(40, 30), d_hole),
}
for name, f in cases.items():
    print(f"{name:36s} Int: {run(f, GeomAbs_Intersection, 0.5)}")
    print(f"{'':36s} Arc: {run(f, GeomAbs_Arc, 0.5)}")
