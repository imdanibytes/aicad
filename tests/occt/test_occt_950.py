"""OCCT-950: a cut of a 45deg lead-in from a helical thread removes nothing, at one start radius and not at the next.

What: an M1.6 thread (a 6mm rod of core radius 0.611 with a 0.35mm-pitch helical tooth fused on, its foot 0.05mm under
the core), and a ring that bevels its lower end at 45deg (a cylinder less a cone), cut from it. The ring's cone starts
at the end face 0.05mm or 0.04mm under the core's radius.
Expected: both remove the tooth's corner: 0.0057mm3 for the smaller ring, more for the larger.
Actual: the smaller removes that. The larger removes nothing, and the cut reports success.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_Copy, BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakePolygon, BRepBuilderAPI_MakeWire,
)
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.BRepPrimAPI import BRepPrimAPI_MakeCone, BRepPrimAPI_MakeCylinder
from OCP.collections import List_TopoDS_Shape
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line, Geom2d_TrimmedCurve
from OCP.gp import gp_Ax2, gp_Ax3, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d
from OCP.GProp import GProp_GProps

ENTRY = "OCCT-950"
GUARD = "thread/kernel/threads.py `bevel` (the first of `UNDER` whose cut the guard reads as whole)"

LENGTH, PITCH = 6.0, 0.35                                   # an M1.6 screw's thread
SLOPE = math.tan(math.radians(30))
HEIGHT = PITCH / (2 * SLOPE)                                # the sharp triangle's
CREST = 0.8
CORE, FOOT = CREST - 5 / 8 * HEIGHT, 0.05                   # radii; how far under the core the tooth is sunk


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _boolean(kind, target, tool):
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(BRepBuilderAPI_Copy(target).Shape())
    tools.Append(BRepBuilderAPI_Copy(tool).Shape())
    op = kind()
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.Build()
    assert op.IsDone()
    return op.Shape()


def _tooth():
    def half_width(r: float) -> float:
        return PITCH / 4 - (r - (CREST - 3 / 8 * HEIGHT)) * SLOPE

    foot, crest = half_width(CORE - FOOT), half_width(CREST)
    start, length = 0.01 + foot, LENGTH - 0.02 - 2 * foot
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(0, 0, start), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), (CORE + CREST) / 2)
    line = Geom2d_TrimmedCurve(Geom2d_Line(gp_Pnt2d(0, 0), gp_Dir2d(2 * math.pi, PITCH)), 0,
                               math.hypot(2 * math.pi, PITCH) * length / PITCH, True)
    helix = BRepBuilderAPI_MakeEdge(line, surface).Edge()
    BRepLib.BuildCurves3d_s(helix, 1e-9, MaxSegment=2000)
    outline = BRepBuilderAPI_MakePolygon()
    for r, z in ((CORE - FOOT, -foot), (CREST, -crest), (CREST, crest), (CORE - FOOT, foot)):
        outline.Add(gp_Pnt(r, 0, start + z))
    outline.Close()
    sweep = BRepOffsetAPI_MakePipeShell(BRepBuilderAPI_MakeWire(helix).Wire())
    sweep.SetMode(True)
    sweep.Add(outline.Wire(), False, False)
    sweep.Build()
    assert sweep.MakeSolid()
    return sweep.Shape()


@pytest.fixture(scope="module")
def rod():
    return _boolean(BRepAlgoAPI_Fuse, BRepPrimAPI_MakeCylinder(CORE, LENGTH).Shape(), _tooth())


def _removed(rod, under: float) -> float:
    def up(z: float):
        return gp_Ax2(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1))

    r_in, depth = CORE - under, CREST - CORE + under
    ring = _boolean(BRepAlgoAPI_Cut, BRepPrimAPI_MakeCylinder(up(-0.5), CREST + 0.5, depth + 0.5).Shape(),
                    BRepPrimAPI_MakeCone(up(-0.5), r_in - 0.5, r_in + depth, depth + 0.5).Shape())
    return _volume(rod) - _volume(_boolean(BRepAlgoAPI_Cut, rod, ring))


def test_the_smaller_ring_cuts_the_lead_in(rod):
    assert _removed(rod, 0.04) == pytest.approx(0.0057, abs=3e-4)


def test_the_larger_ring_removes_nothing_and_reports_success(rod):
    removed = _removed(rod, 0.05)
    assert removed < 0.001, (
        f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): the larger ring removes {removed:.4f}mm3; "
        f"re-check the catalog entry and {GUARD}")
