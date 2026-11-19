"""OCCT-048: `BRepOffsetAPI_MakeOffset` is not done on a planar face whose hole is concentric with its outline.

What: a planar annulus face in the XY plane, outer circle radius 10, hole a radius-8 circle on the same centre
(`BRepBuilderAPI_MakeFace(plane, outer)` + `Add(reversed hole)`; the face passes BRepCheck), offset inward:
`BRepOffsetAPI_MakeOffset(face, join).Perform(-t)` for t = 0.2, 0.5 and 1.0, with `GeomAbs_Intersection` and
`GeomAbs_Arc`. Also a 20 x 20 square with a concentric 18 x 18 square hole, `GeomAbs_Intersection`. Widened (R2
feasibility study; R2 fix C, T5 m3): with `GeomAbs_Intersection` an all-line outline with an all-line hole, centred
or not (a 40 x 30 rectangle with a 4 x 4 hole at (12, 8)), is not done either; `GeomAbs_Arc` offsets it. (A disc
with an all-line hole is done, with OCCT-053's wrong loop.)
Expected: the offset regions (an annulus between radii 10 - t and 8 + t; a square ring).
Actual: `IsDone()` is False every time. The same face with its radius-3 hole moved 5 off centre offsets, and
each loop alone (a disc, the square) offsets; the square ring does offset with `GeomAbs_Arc`.

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-048 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/structure/kernel/sections_solved.py:region (_annulus_core, _loops_core) and the catalog entry")

DEPTHS = (0.2, 0.5, 1.0)


def _circle(r, cx=0.0, hole=False):
    circle = gp_Circ(gp_Ax2(gp_Pnt(cx, 0, 0), gp_Dir(0, 0, -1 if hole else 1)), r)
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()


def _square(side, hole=False):
    h = side / 2
    corners = [(-h, -h), (h, -h), (h, h), (-h, h)]
    polygon = BRepBuilderAPI_MakePolygon()
    for x, y in corners[::-1] if hole else corners:
        polygon.Add(gp_Pnt(x, y, 0))
    polygon.Close()
    return polygon.Wire()


def _face(outer, hole=None):
    maker = BRepBuilderAPI_MakeFace(gp_Pln(), outer)
    if hole is not None:
        maker.Add(hole)
    face = maker.Face()
    assert BRepCheck_Analyzer(face).IsValid()
    return face


def _offsets(face, join, t) -> bool:
    op = BRepOffsetAPI_MakeOffset(face, join)
    op.Perform(-t)
    return op.IsDone()


def test_a_face_with_a_concentric_hole_is_not_offset():
    annulus = _face(_circle(10), _circle(8, hole=True))
    square_ring = _face(_square(20), _square(18, hole=True))

    # controls: an eccentric hole, each loop alone, and the square ring with arc joins all offset
    for t in DEPTHS:
        for join in (GeomAbs_Intersection, GeomAbs_Arc):
            assert _offsets(_face(_circle(10), _circle(3, cx=5, hole=True)), join, t)
            assert _offsets(_face(_circle(10)), join, t)
            assert _offsets(_face(_circle(8)), join, t)
            assert _offsets(_face(_square(20)), join, t)
        assert _offsets(square_ring, GeomAbs_Arc, t)

    for t in DEPTHS:
        for join, name in ((GeomAbs_Intersection, "Intersection"), (GeomAbs_Arc, "Arc")):
            assert not _offsets(annulus, join, t), FIXED + f" (the annulus offsets by {t} with GeomAbs_{name})"
        assert not _offsets(square_ring, GeomAbs_Intersection, t), \
            FIXED + f" (the square ring offsets by {t} with GeomAbs_Intersection)"


def _rect_with_hole(cx, cy, side):
    outer = BRepBuilderAPI_MakePolygon()
    for x, y in ((-20, -15), (20, -15), (20, 15), (-20, 15)):
        outer.Add(gp_Pnt(x, y, 0))
    outer.Close()
    h = side / 2
    hole = BRepBuilderAPI_MakePolygon()
    for x, y in ((cx - h, cy - h), (cx - h, cy + h), (cx + h, cy + h), (cx + h, cy - h)):  # clockwise: a hole
        hole.Add(gp_Pnt(x, y, 0))
    hole.Close()
    return _face(outer.Wire(), hole.Wire())


def test_an_all_line_face_with_an_all_line_hole_is_not_offset_with_intersection_joins():
    """The widening: centred or off centre, a square hole in a rectangle is refused with GeomAbs_Intersection and
    offset with GeomAbs_Arc."""
    for cx, cy in ((0.0, 0.0), (12.0, 8.0)):
        face = _rect_with_hole(cx, cy, 4.0)
        for t in DEPTHS:
            assert _offsets(face, GeomAbs_Arc, t)
            assert not _offsets(face, GeomAbs_Intersection, t), \
                FIXED + f" (a rectangle with a 4 x 4 hole at ({cx:g}, {cy:g}) offsets by {t}, GeomAbs_Intersection)"
