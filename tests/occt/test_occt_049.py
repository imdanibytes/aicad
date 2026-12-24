"""OCCT-049: `BRepOffsetAPI_MakePipeShell` and `BRepOffsetAPI_MakePipe`, sweeping a circle along a wire with a joint
that is not tangent, return a valid solid that stops at the joint.

What: a circle of radius 3.5 swept along a wire of two 100mm lines meeting at 90deg ((0,0,0) to (100,0,0) to
(100,100,0)), the circle at the wire's start, square to it: `MakePipeShell(wire).Add(profile)` (default transition)
and `MakePipe(wire, face)`.
Expected: a pipe along the whole wire, about πr²·200 (a little less or more at the corner).
Actual: a valid solid (`BRepCheck_Analyzer` passes) of half that volume, the first line's pipe alone: the sweep stops at
the kink and says nothing. With `BRepBuilderAPI_RightCorner` the sweep is whole (planning: 7.3ms against 0.3).

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakeWire,
                                BRepBuilderAPI_RightCorner)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipe, BRepOffsetAPI_MakePipeShell
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-049 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kits/wiring/kernel/solve.py:cable_shape (one MakePipe per piece, the volume checked) and the catalog entry")

R = 3.5
POINTS = [(0, 0, 0), (100, 0, 0), (100, 100, 0)]
FULL = math.pi * R * R * 200


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _wire():
    wire = BRepBuilderAPI_MakeWire()
    for a, b in zip(POINTS, POINTS[1:]):
        wire.Add(BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge())
    return wire.Wire()


def _circle():
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(1, 0, 0)),
                                                                   R)).Edge()).Wire()


def test_a_pipe_shell_along_a_kinked_wire_stops_at_the_kink():
    pipe = BRepOffsetAPI_MakePipeShell(_wire())
    pipe.Add(_circle())
    pipe.Build()
    assert pipe.IsDone() and pipe.MakeSolid()
    shape = pipe.Shape()
    assert BRepCheck_Analyzer(shape).IsValid()
    assert abs(_volume(shape) / FULL - 0.5) < 0.01, FIXED + f" (its share {_volume(shape) / FULL:.3f})"


def test_a_pipe_along_a_kinked_wire_stops_at_the_kink():
    maker = BRepOffsetAPI_MakePipe(_wire(), BRepBuilderAPI_MakeFace(_circle()).Face())
    maker.Build()
    shape = maker.Shape()
    assert BRepCheck_Analyzer(shape).IsValid()
    assert abs(_volume(shape) / FULL - 0.5) < 0.01, FIXED + f" (its share {_volume(shape) / FULL:.3f})"


def test_a_right_corner_transition_sweeps_it_whole():
    """The control: the same wire and profile with `RightCorner` (which aicad does not use: it sweeps each piece)."""
    pipe = BRepOffsetAPI_MakePipeShell(_wire())
    pipe.SetTransitionMode(BRepBuilderAPI_RightCorner)
    pipe.Add(_circle())
    pipe.Build()
    assert pipe.IsDone() and pipe.MakeSolid()
    assert abs(_volume(pipe.Shape()) / FULL - 1.0) < 0.02
