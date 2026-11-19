"""OCCT-058: `BRepOffsetAPI_MakeOffset` is done with no wires past a pinch while material remains.

What: a disc r20 with a square hole of half-side 7 centred at (6, 0), turned 1.5rad, offset inward by t 5.7
(`GeomAbs_Intersection`): the grown hole reaches the shrunk outline on one side only.
Expected: the core, a crescent: the disc r14.3 less the square grown to half-side 12.7, 183.10mm² (by booleans).
Actual: done, no wires, which reads as OCCT-055's "the walls fill it": the whole core lost (-100%).

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-058 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/structure/kernel/sections_solved.py:_core (no "
         "wires on a holed face is refused, read loop by loop) and the catalog entry")


def _square(h, hole=False):
    pts = [(6 + h * math.sqrt(2) * math.cos(1.5 + k * math.pi / 2), h * math.sqrt(2) * math.sin(1.5 + k * math.pi / 2))
           for k in range(4)]
    p = BRepBuilderAPI_MakePolygon()
    for x, y in (pts[::-1] if hole else pts):
        p.Add(gp_Pnt(x, y, 0))
    p.Close()
    return p.Wire()


def _disc(r):
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), r))
                                   .Edge()).Wire()


def test_occt_058_done_with_no_wires_while_a_crescent_remains():
    made = BRepBuilderAPI_MakeFace(gp_Pln(), _disc(20))
    made.Add(_square(7, hole=True))
    assert BRepCheck_Analyzer(made.Face()).IsValid()  # a valid input: the lost crescent is OCCT's
    core = BRepAlgoAPI_Cut(BRepBuilderAPI_MakeFace(gp_Pln(), _disc(14.3), True).Face(),
                           BRepBuilderAPI_MakeFace(gp_Pln(), _square(12.7), True).Face()).Shape()
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(core, g)
    assert abs(g.Mass() - 183.10) < 0.05  # the truth: material remains
    op = BRepOffsetAPI_MakeOffset(made.Face(), GeomAbs_Intersection)
    op.Perform(-5.7)
    assert op.IsDone(), FIXED + " (now not done)"
    assert not TopExp_Explorer(op.Shape(), TopAbs_WIRE).More(), FIXED + " (it now returns wires)"
