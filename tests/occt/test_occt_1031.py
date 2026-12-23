"""OCCT-1031: `MakeFillet` along a spline skin's edge works at one radius in eight, with nothing special about it.

What: ten rings of a pump's volute skinned (`ThruSections`) and fused with the wheel chamber's disc, 42mm thick; the
one edge where the skin crosses the disc's flat top, 415mm long, rounded at 2, 3, 4, 5, 6, 7, 8 and 9mm. The skin's
rings have radii from 26mm up, so a ball of any of these fits.
Expected: all eight.
Actual: 8mm gives a valid body; the others are not done.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.collections import HArray1_double, HArray1_gp_Pnt
from OCP.GeomAbs import GeomAbs_BSplineCurve
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-1031"
GUARD = "kernel/marched.py `marched`, through kernel/fillet_heal.py `roll`"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _ring(centre, out, r) -> list:
    """16 points of a circle of radius `r` about `centre`, in the plane of `out` and z."""
    return [(centre[0] + r * math.cos(t) * out[0], centre[1] + r * math.cos(t) * out[1], r * math.sin(t))
            for t in (2 * math.pi * k / 16 for k in range(16))]


def _volute(turns: int, throat: float) -> list:
    """Rings 30deg apart round a wheel of radius `BASE`, growing toward the throat, `WALL` outside the water."""
    rings = []
    for k in range(turns):
        a, r = math.radians(30 + 30 * k), throat * math.sqrt((k + 4.5) / 15.5)
        at = BASE + 0.75 * r
        rings.append(_ring((at * math.cos(a), at * math.sin(a)), (math.cos(a), math.sin(a)), r + WALL))
    return rings


def _skin(rings: list):
    """A smooth solid through `rings`, each a periodic spline on parameters they share."""
    op = BRepOffsetAPI_ThruSections(True, False)
    op.CheckCompatibility(False)
    for ring in rings:
        points, at = HArray1_gp_Pnt(1, len(ring)), HArray1_double(1, len(ring) + 1)
        for i, p in enumerate(ring):
            points.SetValue(i + 1, gp_Pnt(*p))
        for i in range(len(ring) + 1):
            at.SetValue(i + 1, i / len(ring))
        curve = GeomAPI_Interpolate(points, at, True, 1e-7)
        curve.Perform()
        op.AddWire(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve.Curve()).Edge()).Wire())
    op.Build()
    return op.Shape()


def _disc(r: float, h: float):
    return BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -h / 2), gp_Dir(0, 0, 1)), r, h).Shape()


BASE, WALL = 95.4, 9.0
TOP = 21.0


def _shoulder(shape):
    """The spline edge lying in the disc's flat top."""
    explorer = TopExp_Explorer(shape, TopAbs_EDGE)
    while explorer.More():
        edge = TopoDS.Edge(explorer.Current())
        explorer.Next()
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        if curve.GetType() == GeomAbs_BSplineCurve and \
                all(abs(curve.Value(a + (b - a) * i / 4).Z() - TOP) < 1e-6 for i in range(5)):
            return edge
    raise AssertionError("no shoulder edge")


def _rounds(shape, edge, r: float) -> bool:
    op = BRepFilletAPI_MakeFillet(shape)
    op.Add(r, edge)
    try:
        op.Build()
        return op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid()
    except Exception:
        return False


def test_fillet_along_a_skin_fails_at_most_radii():
    body = BRepAlgoAPI_Fuse(_disc(BASE + WALL, 2 * TOP), _skin(_volute(10, 32.0))).Shape()
    assert BRepCheck_Analyzer(body).IsValid()
    edge = _shoulder(body)
    works = [r for r in range(2, 10) if _rounds(body, edge, float(r))]
    if len(works) == 8:
        pytest.fail(f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): every radius rounds. Re-check the guard at {GUARD} "
                    "and the catalog entry.")
    assert works == [8]
