"""OCCT-053: `BRepOffsetAPI_MakeOffset(face, GeomAbs_Intersection).Perform(-t)` returns a silently wrong loop.

What: a disc r20 with a 4 x 4 square hole centred at (3, 2), offset inward by t 0.5 with intersection joins.
Expected: the core, the r19.5 disc (1194.59mm²) less the hole grown to 5 x 5 (25mm²): two loops, about 1169.6 net.
Actual: done, one wire (an arc of the outline and five lines cutting across to the hole) of about 391.8mm².

Pure OCP; no aicad imports.
"""
import OCP
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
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
         "src/aicad/kernel/sections.py:_plausible and the catalog entry")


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
    areas = []
    walk = TopExp_Explorer(op.Shape(), TopAbs_WIRE)
    while walk.More():
        g = GProp_GProps()
        BRepGProp.SurfaceProperties_s(BRepBuilderAPI_MakeFace(TopoDS.Wire(walk.Current()), True).Face(), g)
        areas.append(abs(g.Mass()))
        walk.Next()
    assert len(areas) == 1 and abs(areas[0] - 391.79) < 0.5, FIXED + f": {areas}"
