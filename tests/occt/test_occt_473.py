"""OCCT-473: `BRepFill.Face_s` between an edge and one on its `Geom_OffsetCurve` converts the offset loosely.

What: an open interpolated spline with a tight nose (radius 0.31mm) and its copy 20mm up offset 0.70mm outward
(`Geom_OffsetCurve`, a 2deg draft), the ruled face between them (`BRepFill.Face_s`).
Expected: the ruled face runs through the offset curve, to about 1e-6mm.
Actual: at the nose the offset curve is up to 0.067mm off the face (0.19deg of draft over the 20mm): the face's
B-spline is fitted to the offset curve loosely. Fitted first to 1e-7mm (`GeomConvert_ApproxCurve`, C2), the face
runs through it to 1e-5mm.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepFill import BRepFill
from OCP.Geom import Geom_OffsetCurve, Geom_TrimmedCurve
from OCP.GeomAbs import GeomAbs_C2
from OCP.GeomAPI import GeomAPI_Interpolate, GeomAPI_ProjectPointOnSurf
from OCP.GeomConvert import GeomConvert_ApproxCurve
from OCP.collections import HArray1_gp_Pnt
from OCP.gp import gp_Dir, gp_Pnt, gp_Vec

ENTRY = "OCCT-473"
GUARD = "kernel/ruled_draft.py `_offset_edge` (the offset fitted to 1e-7mm before the ruled face)"
POINTS = [(0, 30), (30, 26), (50, 15), (59, 1), (60, 0), (59, -1), (50, -15), (30, -26), (0, -30)]
H, D = 20.0, -20.0 * math.tan(math.radians(2.0))  # negative: outward round this curve


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _off_face(fitted: bool) -> float:
    arr = HArray1_gp_Pnt(1, len(POINTS))
    for i, (x, y) in enumerate(POINTS):
        arr.SetValue(i + 1, gp_Pnt(x, y, 0))
    interpolate = GeomAPI_Interpolate(arr, False, 1e-7)
    interpolate.Perform()
    base = interpolate.Curve()
    first, last = base.FirstParameter(), base.LastParameter()
    offset = Geom_OffsetCurve(Geom_TrimmedCurve(base.Translated(gp_Vec(0, 0, H)), first, last), D, gp_Dir(0, 0, 1))
    far = offset
    if fitted:
        approx = GeomConvert_ApproxCurve(offset, 1e-7, GeomAbs_C2, 400, 9)
        assert approx.IsDone() and approx.MaxError() <= 1e-7
        far = approx.Curve()
    face = BRepFill.Face_s(BRepBuilderAPI_MakeEdge(base, first, last).Edge(),
                           BRepBuilderAPI_MakeEdge(far, far.FirstParameter(), far.LastParameter()).Edge())
    surface = BRep_Tool.Surface_s(face)
    return max(GeomAPI_ProjectPointOnSurf(offset.Value(first + (last - first) * k / 2000), surface).LowerDistance()
               for k in range(2001))


def test_the_ruled_face_misses_the_offset_curve_at_a_tight_nose():
    gap = _off_face(fitted=False)
    if gap < 1e-4:
        pytest.fail(_fixed(f"the offset is {gap:.2g}mm off the ruled face"))
    assert gap > 0.03


def test_the_offset_fitted_first_is_on_the_face():
    assert _off_face(fitted=True) < 1e-4
