"""OCCT-016: smooth loft of three or more sections overshoots its sections.

`BRepOffsetAPI_ThruSections(True, False)` (smooth) through three
rectangles centred on the z axis: 2 x 2 at z=0, 2 x 2 at z=2, 2 x 11 at
z=4. Expected: a solid that stays within its sections, or a refusal.
Actual: the interpolating B-spline sides pinch in between the two equal
sections (half-width 0.869 at z=1, where both are 1), run past the last
section (above z=4), and cross each other: `BRepAlgoAPI_Check` reports
`BOPAlgo_SelfIntersect`, while `BRepCheck_Analyzer` says the solid is valid.

Pure OCP; asserts today's behaviour, so it fails once OCCT changes it.
"""
import OCP
import pytest
from OCP.BOPAlgo import BOPAlgo_SelfIntersect
from OCP.BRepAlgoAPI import BRepAlgoAPI_Check, BRepAlgoAPI_Section
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.Bnd import Bnd_Box
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer

FIXED = (f"OCCT-016 appears fixed in this OCCT version ({OCP.__version__}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:_require_uncrossed and the catalog entry")


def rect(dx, dy, z):
    poly = BRepBuilderAPI_MakePolygon()
    for x, y in ((-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2)):
        poly.Add(gp_Pnt(x, y, z))
    poly.Close()
    return poly.Wire()


def cut_at(shape, z):
    """The section of `shape` by the plane at height z."""
    plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)), -20, 20, -20, 20).Face()
    return BRepAlgoAPI_Section(shape, plane).Shape()


def has_edges(shape):
    return TopExp_Explorer(shape, TopAbs_EDGE).More()


def test_a_smooth_loft_through_three_rects_crosses_itself():
    op = BRepOffsetAPI_ThruSections(True, False)
    op.CheckCompatibility(False)
    for wire in (rect(2, 2, 0), rect(2, 2, 2), rect(2, 11, 4)):
        op.AddWire(wire)
    op.Build()
    assert op.IsDone()
    shape = op.Shape()
    assert BRepCheck_Analyzer(shape).IsValid()  # topologically valid: nothing flags it

    check = BRepAlgoAPI_Check(shape)
    # today: the sides self-intersect (expected: they do not)
    assert not check.IsValid(), FIXED
    assert BOPAlgo_SelfIntersect in {r.GetCheckStatus() for r in check.Result()}, FIXED

    # between the two equal 2 x 2 sections the sides pinch in (half-width 1 expected)
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(cut_at(shape, 1.0), box, False, False)
    assert box.CornerMax().Y() == pytest.approx(0.869, abs=1e-3), FIXED
    # and the sides reach past the last section, at z=4
    assert has_edges(cut_at(shape, 4.0001)), FIXED
    assert not has_edges(cut_at(shape, 4.001))
