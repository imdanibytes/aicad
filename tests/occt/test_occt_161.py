"""OCCT-161: `BRepOffsetAPI_DraftAngle::Add` refuses the side of a prism swept from a B-spline (a surface of linear
extrusion of an interpolated curve): `AddDone()` False with `Draft_FaceRecomputation`, though the face is upright and
the neutral plane crosses it at its foot, as a plane's would.

What: a closed outline in z = 0, a straight edge from (0, -10) to (0, 10) and one interpolated B-spline
(`GeomAPI_Interpolate`) from (0, 10) through (20, 15), (40, 12), (45, 0), (40, -12) and (20, -15) to (0, -10) (the
mouse base's foot, made smaller), extruded 5mm along +z (`BRepPrimAPI_MakePrism`). Its spline side drafted 1.5deg about z = 0, pulled +z.
Expected: the side tilted 1.5deg, as the straight side is.
Actual: `Add` on the spline side is not done, `Draft_FaceRecomputation`; the straight side (a plane) drafts.
The input it was found on: the mouse example's base plate (`examples/mouse`, `Base.plate`), 2026-10-26.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.collections import HArray1_gp_Pnt
from OCP.Draft import Draft_ErrorStatus
from OCP.GeomAbs import GeomAbs_Plane, GeomAbs_SurfaceOfExtrusion
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Vec
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-161"
GUARD = ("kernel/sweeps.py `tapered_prism` (names OCCT-161 and the loft to an inset outline); the mouse's base is "
         "such a loft")
TAPER = 1.5


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _prism():
    pts = [(0, 10), (20, 15), (40, 12), (45, 0), (40, -12), (20, -15), (0, -10)]
    arr = HArray1_gp_Pnt(1, len(pts))
    for i, (x, y) in enumerate(pts, 1):
        arr.SetValue(i, gp_Pnt(x, y, 0))
    interp = GeomAPI_Interpolate(arr, False, 1e-7)
    interp.Perform()
    spline = BRepBuilderAPI_MakeEdge(interp.Curve()).Edge()
    line = BRepBuilderAPI_MakeEdge(gp_Pnt(0, -10, 0), gp_Pnt(0, 10, 0)).Edge()
    face = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(line, spline).Wire()).Face()
    return BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, 5)).Shape()


def _side(prism, kind):
    ex = TopExp_Explorer(prism, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        s = BRepAdaptor_Surface(f)
        if s.GetType() == kind and (kind != GeomAbs_Plane or abs(s.Plane().Axis().Direction().Z()) < 0.5):
            return f
        ex.Next()
    raise AssertionError("no such side")


def _add(prism, face):
    op = BRepOffsetAPI_DraftAngle(prism)
    op.Add(face, gp_Dir(0, 0, 1), math.radians(TAPER), gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))
    return op


def test_the_spline_side_cannot_be_drafted():
    prism = _prism()
    op = _add(prism, _side(prism, GeomAbs_SurfaceOfExtrusion))
    assert not op.AddDone(), _fixed("DraftAngle added the spline side")
    assert op.Status() == Draft_ErrorStatus.Draft_FaceRecomputation


def test_the_straight_side_drafts():
    prism = _prism()
    op = _add(prism, _side(prism, GeomAbs_Plane))
    assert op.AddDone()
    op.Build()
    assert op.IsDone()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
