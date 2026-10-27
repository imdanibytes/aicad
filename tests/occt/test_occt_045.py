"""OCCT-045: a reversed (inside-out) solid is a hole in space to `BRepClass3d_SolidClassifier` and to
`BRepExtrema_DistShapeShape`.

What: a 10mm box (`BRepPrimAPI_MakeBox(10, 10, 10).Solid()`) and the same box `Reversed()`; a point 190mm off it,
gp_Pnt(200, 5, 5), classified against each, and each's distance to a 10mm box at x = 200.
Expected (as a user reads it): the point is outside the box and the boxes are 190mm apart, whichever way the box's
faces point.
Actual: the reversed box bounds everything but itself, so the far point classifies IN and the distance reads 0.0;
unreversed, OUT and 190mm. Documented classifier semantics (the solid's orientation says which side is inside), a
note, not a claimed defect: aicad's sweep read two solids 168mm apart as touching through it (R1 batch 9).

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT

OCCT = getattr(OCP, "__version__", "unknown")
CHANGED = (f"OCCT-045 appears fixed in this OCCT version ({OCCT}): re-check the guards at "
           "src/aicad/kernel/measure/distance.py:_Unit (_outward, holds) and the catalog entry")

FAR = gp_Pnt(200, 5, 5)


def _state(solid) -> int:
    classifier = BRepClass3d_SolidClassifier(solid)
    classifier.Perform(FAR, 1e-7)
    return classifier.State()


def _distance(solid) -> float:
    other = BRepPrimAPI_MakeBox(gp_Pnt(200, 0, 0), 10, 10, 10).Solid()
    dist = BRepExtrema_DistShapeShape(solid, other)
    assert dist.IsDone()
    return dist.Value()


def test_a_reversed_box_holds_a_far_point_and_touches_a_far_box():
    box = BRepPrimAPI_MakeBox(10, 10, 10).Solid()
    # control: the box as built, the point outside and the boxes 190mm apart
    assert _state(box) == TopAbs_OUT
    assert abs(_distance(box) - 190.0) < 1e-6

    inside_out = box.Reversed()
    assert _state(inside_out) == TopAbs_IN, CHANGED + f" (state {_state(inside_out)})"
    assert _distance(inside_out) < 1e-6, CHANGED + f" (distance {_distance(inside_out)})"
