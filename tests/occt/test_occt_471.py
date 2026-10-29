"""OCCT-471: `BRepClass3d_SolidClassifier` is slow on a B-spline skin, against counting a line's crossings.

What: a smooth skin (`ThruSections` through 24 periodic B-spline rings, 32 points each) slit by a 1mm box cut, and
points inside it classified.
Expected: a point's classification about as costly as the line it casts.
Actual: 7 to 10ms a point, about 60 times one line's intersection with every face (`IntCurvesFace_ShapeIntersector`,
loaded once); on the freeform mouse's hollow shell, slit by its port, the classifier took 30 to 270ms a point, and a
lint reading thousands of points took minutes. Documented as costly, not a defect: aicad counts crossings instead.

Pure OCP, no aicad import.
"""
import math
import time
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopAbs import TopAbs_IN
from OCP.collections import HArray1_double, HArray1_gp_Pnt
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

ENTRY = "OCCT-471"
GUARD = "kernel/faces.py `ray_inside` (crossings counted on three rays, the classifier only when they disagree)"
N, RINGS, POINTS = 32, 24, 10


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _ring(s: float):
    arr, par = HArray1_gp_Pnt(1, N), HArray1_double(1, N + 1)
    for i in range(N):
        t = 2 * math.pi * i / N
        r = 30 * math.sqrt(max(1 - s * s, 4e-4)) + 2 * math.cos(3 * t)
        arr.SetValue(i + 1, gp_Pnt(1.5 * r * math.cos(t), r * math.sin(t), 35 * s))
    for i in range(N + 1):
        par.SetValue(i + 1, i / N)
    curve = GeomAPI_Interpolate(arr, par, True, 1e-7)
    curve.Perform()
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve.Curve()).Edge()).Wire()


def _slit_skin():
    op = BRepOffsetAPI_ThruSections(True, False)
    op.CheckCompatibility(False)
    for j in range(RINGS):
        op.AddWire(_ring(0.97 * j / (RINGS - 1)))
    op.Build()
    return BRepAlgoAPI_Cut(op.Shape(), BRepPrimAPI_MakeBox(gp_Pnt(-60, -0.5, 5), 120, 1, 40).Shape()).Shape()


def test_classifying_a_point_costs_tens_of_lines():
    shape = _slit_skin()
    points = [gp_Pnt(10 + k, 5, 10) for k in range(POINTS)]
    start = time.perf_counter()
    states = [BRepClass3d_SolidClassifier(shape, p, 1e-6).State() for p in points]
    classify = (time.perf_counter() - start) / POINTS
    assert states == [TopAbs_IN] * POINTS
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(shape, 1e-6)
    start = time.perf_counter()
    for p in points:
        rays.Perform(gp_Lin(p, gp_Dir(0.3, 0.5, 0.8)), -1e9, 1e9)
    ray = (time.perf_counter() - start) / POINTS
    if classify < 5 * ray:
        pytest.fail(_fixed(f"a point classified in {classify * 1e3:.2g}ms, a line in {ray * 1e3:.2g}ms"))
    assert classify > 10 * ray
