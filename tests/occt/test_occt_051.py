"""OCCT-051: `BRepOffsetAPI_MakePipe` along a spine under about 3e-4mm returns an invalid solid, a third of the volume
under about 1e-4mm.

What: a circle of radius 2.75 swept along one straight edge 1e-5mm long (and along an arc of 2.75e-5mm at R27.5), the
circle at the spine's start, square to it: `MakePipe(wire, face)`.
Expected: a valid pipe of πr²L (or a refusal).
Actual: `BRepCheck_Analyzer` rejects it, and its volume is 0.333 of πr²L; at 1e-4mm invalid with the whole volume; at
3e-4mm and over valid and whole. The edge is 100 times `Precision::Confusion()`. W1: acos noise on a straight cable
drew two 1e-6mm arcs, and the guard read their pipes a third short (Task 4 review I1).

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe
from OCP.GC import GC_MakeArcOfCircle
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-051 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kits/wiring/kernel/solve.py:drawn (DRAW_TOL) and the catalog entry")

R = 2.75


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _pipe(edge):
    circle = gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)), R)
    face = BRepBuilderAPI_MakeFace(BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()).Face()
    maker = BRepOffsetAPI_MakePipe(BRepBuilderAPI_MakeWire(edge).Wire(), face)
    maker.Build()
    return maker.Shape()


def _line(length: float):
    return BRepBuilderAPI_MakeEdge(gp_Pnt(0, 0, 0), gp_Pnt(length, 0, 0)).Edge()


def test_a_pipe_along_a_1e_5mm_line_is_invalid_and_a_third():
    shape = _pipe(_line(1e-5))
    share = _volume(shape) / (math.pi * R * R * 1e-5)
    assert not BRepCheck_Analyzer(shape).IsValid(), FIXED + " (the pipe is valid)"
    assert abs(share - 1 / 3) < 0.01, FIXED + f" (its share {share:.3f})"


def test_a_pipe_along_a_short_arc_is_invalid_and_a_third():
    radius, angle = 27.5, 1e-6
    points = [gp_Pnt(radius * math.sin(a), radius - radius * math.cos(a), 0) for a in (0, angle / 2, angle)]
    shape = _pipe(BRepBuilderAPI_MakeEdge(GC_MakeArcOfCircle(*points).Value()).Edge())
    share = _volume(shape) / (math.pi * R * R * radius * angle)
    assert not BRepCheck_Analyzer(shape).IsValid(), FIXED + " (the pipe is valid)"
    assert abs(share - 1 / 3) < 0.01, FIXED + f" (its share {share:.3f})"


def test_a_pipe_along_a_1e_3mm_line_is_whole():
    """The control: at aicad's drawing floor (`DRAW_TOL`, 1e-3mm) the pipe is valid and whole."""
    shape = _pipe(_line(1e-3))
    assert BRepCheck_Analyzer(shape).IsValid()
    assert abs(_volume(shape) / (math.pi * R * R * 1e-3) - 1) < 1e-6
