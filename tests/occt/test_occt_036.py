"""OCCT-036: `BRepOffsetAPI_MakeOffset` cannot mitre some outlines.

What: the mitred (`GeomAbs_Intersection`) inward 2D offset of a planar face
shaped like a dumbbell is never done, at any distance, so a caller cannot
tell an edge collapsing from a pinch.
Input: the 12-point polygon (-20,-8) (-6,-8) (-6,-1) (6,-1) (6,-8) (20,-8)
(20,8) (6,8) (6,1) (-6,1) (-6,8) (-20,8): two 14 x 16 lobes joined by a 2mm
neck, as a face; `Perform(-t)` for t = 0.1 to 3.
Expected: done (sharp corners), at least below t = 1 where the neck stays open.
Actual: `IsDone()` False at every t; `GeomAbs_Arc` offsets it, and an L
outline offsets with either join.
"""
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.gp import gp_Pnt


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = ("OCCT-036 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/sketch.py:_offset_keeps_its_shape (and _wires_and_edges) and the catalog entry")

DUMBBELL = [(-20, -8), (-6, -8), (-6, -1), (6, -1), (6, -8), (20, -8), (20, 8), (6, 8), (6, 1), (-6, 1), (-6, 8),
            (-20, 8)]
L_SHAPE = [(0, 0), (20, 0), (20, 4), (4, 4), (4, 20), (0, 20)]
DISTANCES = (0.1, 0.3, 0.5, 0.9, 1.5, 3.0)


def face(points):
    poly = BRepBuilderAPI_MakePolygon()
    for u, v in points:
        poly.Add(gp_Pnt(u, v, 0))
    poly.Close()
    return BRepBuilderAPI_MakeFace(poly.Wire()).Face()


def offset_done(points, join, t) -> bool:
    op = BRepOffsetAPI_MakeOffset(face(points), join)
    op.Perform(-t)
    return op.IsDone()


@pytest.mark.parametrize("t", DISTANCES)
def test_the_dumbbells_mitred_offset_is_not_done(t):
    assert offset_done(DUMBBELL, GeomAbs_Arc, t)  # round corners: done
    assert offset_done(L_SHAPE, GeomAbs_Intersection, t)  # another concave outline mitres
    assert not offset_done(DUMBBELL, GeomAbs_Intersection, t), FIXED.format(occt_version())
