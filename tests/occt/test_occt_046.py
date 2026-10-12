"""OCCT-046: `ShapeUpgrade_UnifySameDomain` changes the shape it merges in place (a D on a round end of its diameter).

What: a radius-3 cylinder 6 tall (`BRepPrimAPI_MakeCylinder`) fused with a D-section prism on its top face: the
same radius-3 circle cut by a flat at y = 1.5 (arc + segment), extruded 10 from z = 6. The union is valid.
Then `ShapeUpgrade_UnifySameDomain(union, UnifyEdges=True, UnifyFaces=True, ConcatBSplines=True).Build()`.
Expected: the merge returns a valid shape (the D's arc face and the cylinder's side are one cylinder), and
in any case leaves its input as it was.
Actual: the merged shape fails BRepCheck, and the input union, valid before, now fails BRepCheck too (one
face): the algorithm modified sub-shapes it shares with its input. A `BRepBuilderAPI_Copy` taken before the
merge stays valid. UnifyFaces is the trigger (UnifyEdges alone leaves both valid).

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import (BRepBuilderAPI_Copy, BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder, BRepPrimAPI_MakePrism
from OCP.GC import GC_MakeArcOfCircle, GC_MakeSegment
from OCP.gp import gp_Pnt, gp_Vec
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-046 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kernel/ops.py:fuse (the merge runs on a BRepBuilderAPI_Copy) and the catalog entry")


def _d_prism(r=3.0, flat_y=1.5, z=6.0, height=10.0):
    x = math.sqrt(r * r - flat_y * flat_y)
    a, b = gp_Pnt(x, flat_y, z), gp_Pnt(-x, flat_y, z)
    wire = BRepBuilderAPI_MakeWire()
    wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(b, gp_Pnt(0, -r, z), a).Value()).Edge())
    wire.Add(BRepBuilderAPI_MakeEdge(GC_MakeSegment(a, b).Value()).Edge())
    return BRepPrimAPI_MakePrism(BRepBuilderAPI_MakeFace(wire.Wire()).Face(), gp_Vec(0, 0, height)).Shape()


def _valid(shape) -> bool:
    return BRepCheck_Analyzer(shape).IsValid()


def test_unify_same_domain_leaves_its_input_invalid():
    union = BRepAlgoAPI_Fuse(BRepPrimAPI_MakeCylinder(3, 6).Shape(), _d_prism()).Shape()
    assert _valid(union)
    copy = BRepBuilderAPI_Copy(union, False, False).Shape()

    unify = ShapeUpgrade_UnifySameDomain(union, True, True, True)
    unify.Build()
    merged_valid, input_valid = _valid(unify.Shape()), _valid(union)

    assert _valid(copy)  # control: a copy taken before the merge is untouched
    assert not merged_valid and not input_valid, FIXED + f" (merged valid {merged_valid}, input still valid " \
                                                         f"{input_valid})"
