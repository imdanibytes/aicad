"""OCCT-1033: `ShapeUpgrade_UnifySameDomain` puts the far edge of two stacked cones out of place on the one it makes.

What: a frustum 20mm high and one 10mm high on top of it, both of one cone, fused and their faces merged.
Expected: one conical face whose three edges lie on their own curves in its parameter plane.
Actual: the far circle's curve on the cone is h/cos(a) - h short of the circle, h the 20mm between the two cones'
origins; the edge's tolerance is widened over it, and `BRepCheck_Analyzer` calls the body valid.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone
from OCP.GeomAbs import GeomAbs_Cone
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-1033"
GUARD = "kernel/tighten.py `seat_on_cones`"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _frustum(z: float, height: float, slope: float):
    return BRepPrimAPI_MakeCone(gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), 40 - z * slope, 40 - (z + height) * slope,
                                height).Shape()


def _each(shape, kind, cast):
    explorer = TopExp_Explorer(shape, kind)
    while explorer.More():
        yield cast(explorer.Current())
        explorer.Next()


@pytest.mark.parametrize("degrees", [5, 20, 40])
def test_the_far_circle_of_two_merged_cones_is_off_its_curve(degrees):
    angle = math.radians(degrees)
    fused = BRepAlgoAPI_Fuse(_frustum(0, 20, math.tan(angle)), _frustum(20, 10, math.tan(angle))).Shape()
    unify = ShapeUpgrade_UnifySameDomain(fused, True, True, True)
    unify.Build()
    merged = unify.Shape()
    [cone] = [f for f in _each(merged, TopAbs_FACE, TopoDS.Face)
              if BRepAdaptor_Surface(f).GetType() == GeomAbs_Cone]
    off = {}
    for edge in _each(cone, TopAbs_EDGE, TopoDS.Edge):
        off[BRep_Tool.Tolerance_s(edge)] = BRepAdaptor_Curve(edge).Value(1.0).Distance(
            BRepAdaptor_Curve(edge, cone).Value(1.0))
    expected = 20 / math.cos(angle) - 20
    assert max(off.values()) == pytest.approx(expected, rel=1e-6), (
        f"{ENTRY} may be fixed in {occt_version()}: retire {GUARD}")
    assert max(off) >= expected - 1e-6  # the tolerance covers it
    assert BRepCheck_Analyzer(merged).IsValid()
