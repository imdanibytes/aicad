"""OCCT-035: `BRepExtrema_DistShapeShape` reports an on-edge solution's point as the origin.

What: for touching shapes, one of the closest-point solutions whose support on the
first shape is an edge (`BRepExtrema_IsOnEdge`) comes back with `PointOnShape1` at
(0, 0, 0), a point not on that shape, so the pair is not `Value()` apart.
Input: a 10 x 10 x 2 box at (-18, -20, 0) and the bottom (z = 0) face of a
36 x 40 x 30 box at the same corner (the box stands on the face).
Expected: every solution pair lies on the shapes, `Value()` (0) apart.
Actual: solution 5 of 5 is (0, 0, 0) on the box, (-8, -10, 0) on the face.
"""

from OCP.BRepExtrema import BRepExtrema_DistShapeShape, BRepExtrema_SupportType
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer

BRepExtrema_IsOnEdge = BRepExtrema_SupportType.BRepExtrema_IsOnEdge


def _occt_version():
    try:
        from importlib.metadata import version

        return f"cadquery-ocp {version('cadquery-ocp')}"
    except Exception:  # noqa: BLE001
        return "unknown"


FIXED = ("OCCT-035 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/measure/distance.py:_solutions and the catalog entry")


def _face(shape, index):
    faces = TopExp_Explorer(shape, TopAbs_FACE)
    for _ in range(index):
        faces.Next()
    return faces.Current()


def test_an_on_edge_solution_point_is_the_origin():
    board = BRepPrimAPI_MakeBox(gp_Pnt(-18, -20, 0), 10, 10, 2).Shape()  # x -18..-8, y -20..-10: not the origin
    floor = _face(BRepPrimAPI_MakeBox(gp_Pnt(-18, -20, 0), 36, 40, 30).Shape(), 4)  # its z = 0 face
    dist = BRepExtrema_DistShapeShape(board, floor)
    assert dist.IsDone() and dist.Value() < 1e-9  # the board stands on the floor
    bogus = []
    for i in range(1, dist.NbSolution() + 1):
        p, q = dist.PointOnShape1(i), dist.PointOnShape2(i)
        if abs(p.Distance(q) - dist.Value()) > 1e-7:
            bogus.append((i, (p.X(), p.Y(), p.Z()), dist.SupportTypeShape1(i)))
    # measured: [(5, (0.0, 0.0, 0.0), IsOnEdge)]
    assert any(p == (0.0, 0.0, 0.0) and kind == BRepExtrema_IsOnEdge for _, p, kind in bogus), \
        FIXED.format(_occt_version())
