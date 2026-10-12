"""OCCT-043: a multi-turn helical sweep crossing a planar face booleans wrongly by seam phase (upstream #1543).

What: an M10x1.5 thread tooth (a trapezoid in the XZ half-plane, 0.05 into the core) swept two turns along a
helix (radius 4.188, pitch 1.5, built as a line on a `Geom_CylindricalSurface`) with Frenet
`BRepOffsetAPI_MakePipeShell`, so it crosses both planar end faces of a coaxial core cylinder (radius 4.238,
height 3). `BRepAlgoAPI_Fuse(core, tooth rotated by phi about the axis)`.
Expected: the core is a solid of revolution, so the union is the same single solid at every phi: 197.0 mm^3.
Actual: at phi = 0 it is (1 solid, 197.0); at phi = 180 deg the fuse reports done and returns 2 solids,
202.4 mm^3 = vol(core) + vol(tooth): nothing merged, the overlap counted twice. Both results pass BRepCheck.

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import (BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire,
                                BRepBuilderAPI_Transform)
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCylinder
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line, Geom2d_TrimmedCurve
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax1, gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d, gp_Trsf
from OCP.TopAbs import TopAbs_SOLID
from OCP.TopExp import TopExp_Explorer

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-043 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kernel/helix.py:axial_range/swept_tool(per_turn=True)/_check and the catalog entry")

D, P, TURNS = 10.0, 1.5, 2
H = math.sqrt(3) / 2 * P
DEPTH = 5 / 8 * H
R_ROOT = D / 2 - DEPTH
CREST = P / 8
ROOT_W = CREST + 2 * DEPTH * math.tan(math.radians(30))
EXT = 0.05  # the tooth's foot reaches this far into the core


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _solids(shape) -> int:
    n, it = 0, TopExp_Explorer(shape, TopAbs_SOLID)
    while it.More():
        n += 1
        it.Next()
    return n


def _tooth():
    length = TURNS * P
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), R_ROOT)
    line = Geom2d_TrimmedCurve(Geom2d_Line(gp_Pnt2d(0, 0), gp_Dir2d(2 * math.pi, P)), 0.0,
                               math.hypot(2 * math.pi, P) * length / P, True)
    edge = BRepBuilderAPI_MakeEdge(line, surface).Edge()
    BRepLib.BuildCurves3d_s(edge)
    t30 = math.tan(math.radians(30))
    profile = BRepBuilderAPI_MakePolygon()
    for x, z in [(R_ROOT - EXT, -ROOT_W / 2 - EXT * t30), (R_ROOT + DEPTH, -CREST / 2), (R_ROOT + DEPTH, CREST / 2),
                 (R_ROOT - EXT, ROOT_W / 2 + EXT * t30)]:
        profile.Add(gp_Pnt(x, 0, z))
    profile.Close()
    sweep = BRepOffsetAPI_MakePipeShell(BRepBuilderAPI_MakeWire(edge).Wire())
    sweep.SetMode(True)  # Frenet
    sweep.Add(profile.Wire(), False, False)
    sweep.Build()
    assert sweep.IsDone() and sweep.MakeSolid()
    return sweep.Shape(), length


def _turned(shape, degrees):
    trsf = gp_Trsf()
    trsf.SetRotation(gp_Ax1(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), math.radians(degrees))
    return BRepBuilderAPI_Transform(shape, trsf, True).Shape()


def test_the_fuse_of_a_core_and_its_helical_tooth_depends_on_the_tooths_phase():
    tooth, length = _tooth()
    core = BRepPrimAPI_MakeCylinder(R_ROOT + EXT, length).Shape()
    assert BRepCheck_Analyzer(tooth).IsValid()

    # control: phase 0 merges into one solid of the right volume
    right = BRepAlgoAPI_Fuse(core, tooth)
    assert right.IsDone() and _solids(right.Shape()) == 1
    v_right = _volume(right.Shape())
    assert v_right < _volume(core) + _volume(tooth) - 1  # the overlap counted once

    wrong = BRepAlgoAPI_Fuse(core, _turned(tooth, 180))
    assert wrong.IsDone()
    n, v = _solids(wrong.Shape()), _volume(wrong.Shape())
    assert n == 2 and abs(v - v_right) > 1, FIXED + f" (phase 180: {n} solid(s), {v:.2f} mm^3; phase 0: {v_right:.2f})"
