"""OCCT-056: `BRepOffsetAPI_MakeOffset` ignores a REVERSED single-circle wire in a FORWARD face: `Perform(+t)`
shrinks it.

What: a clockwise circle wire r9 (its axis -z) made into a face on the +z plane, `BRepBuilderAPI_MakeFace(gp_Pln(),
wire, True)` (OCCT's documented way to lay a wire on a plane). OCCT keeps the face FORWARD and puts the wire into it
REVERSED, so the loop runs counter-clockwise round the face: the face is valid, its area +254.47mm² (a disc), its
centre inside it. Then `MakeOffset(face, join).Perform(+1)`.
Expected: the disc grown to r10, 314.16mm², with either join.
Actual: it shrinks to r8, 201.06mm², with `GeomAbs_Intersection` and with `GeomAbs_Arc`. The same circle drawn
counter-clockwise, the clockwise circle made into a face on its own plane (`MakeFace(wire, True)`), and a clockwise
10mm square on the +z plane all offset correctly (r10, r10, 12 x 12). A slice's hole loop comes out this way: a 20mm
square tube's Ø18 bore grew to Ø15.6 in `_loops_core` (R2 fix C).

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon,
                                BRepBuilderAPI_MakeWire)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeOffset
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FORWARD, TopAbs_REVERSED, TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pln, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-056 appears fixed in this OCCT version ({OCCT}): re-check src/aicad/structure/kernel/sections_solved.py:_loops_core "
         "(a round loop is offset exactly, `_disc`; any other taken only at its exact offset area, `_loop_offset`) "
         "and the catalog entry")


def _area(shape) -> float:
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shape, g)
    return g.Mass()


def _wires(shape) -> list:
    walk, out = TopExp_Explorer(shape, TopAbs_WIRE), []
    while walk.More():
        out.append(TopoDS.Wire(walk.Current()))
        walk.Next()
    return out


def _grown(face, join) -> list:
    op = BRepOffsetAPI_MakeOffset(face, join)
    op.Perform(1.0)
    assert op.IsDone()
    return [abs(_area(BRepBuilderAPI_MakeFace(w, True).Face())) for w in _wires(op.Shape())]


def _circle(clockwise: bool):
    axis = gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, -1 if clockwise else 1))
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(axis, 9)).Edge()).Wire()


def test_occt_056_a_reversed_circle_wire_in_a_forward_face_offsets_inward():
    face = BRepBuilderAPI_MakeFace(gp_Pln(), _circle(clockwise=True), True).Face()
    [wire] = _wires(face)
    assert face.Orientation() == TopAbs_FORWARD and wire.Orientation() == TopAbs_REVERSED
    assert BRepCheck_Analyzer(face).IsValid() and math.isclose(_area(face), math.pi * 81, rel_tol=1e-9)
    for join in (GeomAbs_Intersection, GeomAbs_Arc):
        [grown] = _grown(face, join)
        assert math.isclose(grown, math.pi * 64, rel_tol=1e-6), FIXED + f" (+1 offset reads {grown:.3f})"


def test_the_same_circle_drawn_or_laid_otherwise_and_a_reversed_square_offset_outward():
    ccw = BRepBuilderAPI_MakeFace(gp_Pln(), _circle(clockwise=False), True).Face()
    own = BRepBuilderAPI_MakeFace(_circle(clockwise=True), True).Face()
    for face in (ccw, own):
        assert all(math.isclose(a, math.pi * 100, rel_tol=1e-6) for a in _grown(face, GeomAbs_Intersection))
    square = BRepBuilderAPI_MakePolygon()
    for x, y in ((-5, -5), (-5, 5), (5, 5), (5, -5)):  # clockwise
        square.Add(gp_Pnt(x, y, 0))
    square.Close()
    face = BRepBuilderAPI_MakeFace(gp_Pln(), square.Wire(), True).Face()
    [wire] = _wires(face)
    assert wire.Orientation() == TopAbs_REVERSED
    assert [round(a, 6) for a in _grown(face, GeomAbs_Intersection)] == [144.0]
