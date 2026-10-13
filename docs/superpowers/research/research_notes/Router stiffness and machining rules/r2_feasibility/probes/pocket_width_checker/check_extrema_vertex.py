"""Checker (pure OCP): where does BRepExtrema_DistShapeShape report the minimum between two parallel planar faces, and
between a face and an edge parallel to it? (pocket_width claim: "reports the minimum between two parallel planar
faces at their vertices (SupportType IsVertex, 4 solutions on F01's walls)").
Two opposed 30 x 6 walls 16 apart (F01's long walls), then two offset ones (overlap only part-way), then a face and
a box's vertical edge parallel to it.
Run: cd <worktree> && uv run python "<probes>/pocket_width_checker/check_extrema_vertex.py"
"""
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Pnt


def quad(pts):
    p = BRepBuilderAPI_MakePolygon()
    for q in pts:
        p.Add(gp_Pnt(*q))
    p.Close()
    return BRepBuilderAPI_MakeFace(p.Wire(), True).Face()


def show(name, a, b):
    e = BRepExtrema_DistShapeShape(a, b)
    out = []
    for k in range(1, e.NbSolution() + 1):
        p1, p2 = e.PointOnShape1(k), e.PointOnShape2(k)
        out.append((str(e.SupportTypeShape1(k)).split("_")[-1], str(e.SupportTypeShape2(k)).split("_")[-1],
                    (round(p1.X(), 2), round(p1.Y(), 2), round(p1.Z(), 2))))
    print(f"{name}: done={e.IsDone()} dist={e.Value():.4f} n={e.NbSolution()} {out}")


w1 = quad([(-15, -8, 9), (15, -8, 9), (15, -8, 15), (-15, -8, 15)])
w2 = quad([(-15, 8, 9), (15, 8, 9), (15, 8, 15), (-15, 8, 15)])
show("F01-like parallel walls 16 apart", w1, w2)
w3 = quad([(5, 8, 9), (40, 8, 9), (40, 8, 15), (5, 8, 15)])
show("parallel walls overlapping on x 5..15", w1, w3)
w4 = quad([(-5, 8, 10), (5, 8, 10), (5, 8, 12), (-5, 8, 12)])
show("a small wall facing the middle of a big one (no vertex opposite a vertex)", w1, w4)
box = BRepPrimAPI_MakeBox(gp_Pnt(-5, -5, 0), gp_Pnt(5, 5, 10)).Shape()
plane = quad([(-50, 5.6, -50), (50, 5.6, -50), (50, 5.6, 50), (-50, 5.6, 50)])
show("a box (its +y face) and a parallel face 0.6 away", box, plane)
