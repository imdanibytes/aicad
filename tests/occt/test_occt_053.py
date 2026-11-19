"""OCCT-053: `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` returns a silently wrong loop.

What: a disc r20 with a 4 x 4 square hole centred at (3, 2), offset inward by t 0.5 with intersection joins.
Expected: the core, the r19.5 disc (1194.59mm²) less the hole grown to 5 x 5 (25mm²): two loops, about 1169.6 net.
Actual: done, one wire (an arc of the outline and five lines cutting across to the hole) of about 391.8mm².
Case two (R2 fix C, T5 I1): a disc r20 with an r10 hole 5mm off centre, past its pinch (t 2.6 and 3, the narrowest
wall 5mm): done, ONE wire of 376.31mm² (t 2.6) and one whose face reads -282.94mm² (t 3), where the true crescents
(the outline offset in, less the hole offset out) are 453.5 and 389.6. Each of these wrong loops crosses itself: a
face made from it fails `BRepCheck_Analyzer` (not every wrong offset does: OCCT-057's loops are valid).

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-053 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/structure/kernel/sections_solved.py:_core and region (a holed face read loop by loop first) and the catalog entry")


def _face():
    disc = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 20))
                                   .Edge()).Wire()
    hole = BRepBuilderAPI_MakePolygon()
    for x, y in ((1, 0), (1, 4), (5, 4), (5, 0)):  # clockwise: a hole
        hole.Add(gp_Pnt(x, y, 0))
    hole.Close()
    made = BRepBuilderAPI_MakeFace(gp_Pln(), disc)
    made.Add(hole.Wire())
    return made.Face()


def test_occt_053_an_inward_offset_returns_one_wrong_loop():
    op = BRepOffsetAPI_MakeOffset(_face(), GeomAbs_Intersection)
    op.Perform(-0.5)
    assert op.IsDone(), FIXED
    areas, valid = [], []
    walk = TopExp_Explorer(op.Shape(), TopAbs_WIRE)
    while walk.More():
        g = GProp_GProps()
        face = BRepBuilderAPI_MakeFace(TopoDS.Wire(walk.Current()), True).Face()
        BRepGProp.SurfaceProperties_s(face, g)
        areas.append(abs(g.Mass()))
        valid.append(BRepCheck_Analyzer(face).IsValid())
        walk.Next()
    assert len(areas) == 1 and abs(areas[0] - 391.79) < 0.5, FIXED + f": {areas}"
    # the wrong loop crosses itself: its face is invalid (what aicad's guard reads first)
    assert valid == [False], FIXED + f" (the wrong loop's face now checks valid: re-check _core's guard)"


def _eccentric():
    def circle(r, cx=0.0, hole=False):
        return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(cx, 0, 0),
                                                                             gp_Dir(0, 0, -1 if hole else 1)), r))
                                       .Edge()).Wire()

    made = BRepBuilderAPI_MakeFace(gp_Pln(), circle(20))
    made.Add(circle(10, 5, hole=True))
    return made.Face()


def test_occt_053_past_an_eccentric_holes_pinch_one_wrong_loop():
    for t, wrong in ((2.6, 376.31), (3.0, -282.94)):
        op = BRepOffsetAPI_MakeOffset(_eccentric(), GeomAbs_Intersection)
        op.Perform(-t)
        assert op.IsDone(), FIXED
        areas, valid = [], []
        walk = TopExp_Explorer(op.Shape(), TopAbs_WIRE)
        while walk.More():
            g = GProp_GProps()
            face = BRepBuilderAPI_MakeFace(TopoDS.Wire(walk.Current()), True).Face()
            BRepGProp.SurfaceProperties_s(face, g)
            areas.append(g.Mass())
            valid.append(BRepCheck_Analyzer(face).IsValid())
            walk.Next()
        assert len(areas) == 1 and abs(areas[0] - wrong) < 0.5, FIXED + f" (t {t}: {areas})"
        assert valid == [False], FIXED + f" (t {t}: the wrong loop's face now checks valid: re-check _core's guard)"
