"""OCCT-1220: `BRepFilletAPI_MakeFillet` round a foot fails where the ball is the size of a fillet already there.

What: two overlapping cylinders R18 on a plate, the two valleys between them filleted r, then their foot at the same r.
Expected: a valid body, as with a ball 1e-7mm larger.
Actual: at r = 2 and 3 the fillet fails. The input it was found on: the engine block's siamese barrels (GitHub #8).

Pure OCP, no aicad import.
"""
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-1220"
GUARD = "kernel/blend_ops.py `_healed`"
TOP = 10.0  # the plate's top


def _points(edge):
    c = BRepAdaptor_Curve(edge)
    a, b = c.FirstParameter(), c.LastParameter()
    return [c.Value(a + (b - a) * k / 3) for k in range(4)]


def _filleted(shape, r, picked):
    """`shape` with the edges whose points `picked` takes rounded, or None where that fails."""
    edges = ShapeMap()
    TopExp.MapShapes_s(shape, TopAbs_EDGE, edges)
    op = BRepFilletAPI_MakeFillet(shape)
    for k in range(1, edges.Extent() + 1):
        edge = TopoDS.Edge(edges.FindKey(k))
        if picked(_points(edge)):
            op.Add(r, edge)
    try:
        op.Build()
    except Exception:  # a Standard_Failure, whichever this OCCT raises
        return None
    return op.Shape() if op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid() else None


def _foot(valley, r):
    body = BRepPrimAPI_MakeBox(gp_Pnt(-60, -40, 0), 120.0, 80.0, TOP).Shape()
    for x in (-16, 16):
        body = BRepAlgoAPI_Fuse(body, BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(x, 0, TOP), gp_Dir(0, 0, 1)), 18.0, 40.0).Shape()).Shape()
    body = _filleted(body, valley, lambda ps: all(abs(p.X()) < 1e-6 for p in ps) and abs(ps[0].Z() - ps[-1].Z()) > 30)
    assert body is not None
    on_top = lambda p: abs(p.Z() - TOP) < 1e-6 and max(abs(p.X()) - 59, abs(p.Y()) - 39) < 0  # noqa: E731
    return _filleted(body, r, lambda ps: all(on_top(p) for p in ps))


@pytest.mark.parametrize("r", [2.0, 3.0])
def test_a_foot_round_as_big_as_the_valleys_fails_and_a_hair_bigger_does_not(r):
    assert _foot(r, r) is None, f"{ENTRY} appears fixed in this OCCT version: re-check the entry and {GUARD}"
    assert _foot(r, r + 1e-7) is not None
    assert _foot(r, r - 0.1) is not None
