"""OCCT-1030: a union with a body that runs through itself loses both bodies and reports success.

What: a pump's volute and neck skinned in one go, so that the neck passes through the volute's own start (its volume
2.66e6mm3 by OCCT, the overlap counted twice), fused with the wheel chamber's disc (1.09e6mm3).
Expected: the skin refused, or a union of at least the larger body.
Actual: the skin is valid, the fuse is done, its result is valid, and its volume is 0.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.collections import HArray1_double, HArray1_gp_Pnt
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps

ENTRY = "OCCT-1030"
GUARD = "kernel/embedded.py `require_apart` (a swept or skinned body that runs through itself), kernel/op_guards.py `_require_sound`"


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
THROAT, OUTLET, LIFT = 26.0, 32.5, 190.0


def test_fuse_with_a_body_through_itself_is_empty():
    rings = _volute(12, THROAT)
    across = BASE + 0.75 * THROAT
    for f in (0.35, 0.7, 1.0):
        rings.append(_ring((across, f * LIFT), (1.0, 0.0), THROAT + (OUTLET - THROAT) * f + WALL))
    skin, disc = _skin(rings), _disc(BASE, 38.0)
    assert BRepCheck_Analyzer(skin).IsValid()
    op = BRepAlgoAPI_Fuse(disc, skin)
    assert op.IsDone() and BRepCheck_Analyzer(op.Shape()).IsValid()
    got, least = _volume(op.Shape()), max(_volume(skin), _volume(disc))
    if got >= least:
        pytest.fail(f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): the union holds {got:.6g}mm3. Re-check the guard at {GUARD} "
                    "and the catalog entry.")
    assert got == pytest.approx(0, abs=1e-6)
