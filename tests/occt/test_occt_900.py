"""OCCT-900: a cut in the non-destructive mode misses most of what it should remove from a helical thread, and
reports success.

What: a 5mm rod of radius 4.1 with a 1.5mm-pitch helical tooth fused on, and a ring that bevels its top end at
45deg (a cylinder less a cone), cut from it and intersected with it, on fresh copies each time.
Expected: `SetNonDestructive` changes where the boolean keeps its data, not its result (the default mode removes
0.230mm3).
Actual: with `SetNonDestructive(True)` the cut is done, without an error, and removes 0.032mm3, and the `Common` of the
same two shapes reads that too: a check of the cut by the same mode agrees with it.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Common, BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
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

ENTRY = "OCCT-900"
GUARD = "kernel/nondestructive.py (every boolean runs in the default mode, on copies of its arguments)"

LENGTH, PITCH = 5.0, 1.5
CORE, CREST = 4.1, 4.9          # radii
ROOT_W, CREST_W = 1.2, 0.25     # the tooth's widths


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _boolean(kind, target, tool, non_destructive: bool = False):
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(BRepBuilderAPI_Copy(target).Shape())
    tools.Append(BRepBuilderAPI_Copy(tool).Shape())
    op = kind()
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.SetNonDestructive(non_destructive)
    op.Build()
    assert op.IsDone()
    return op.Shape()


def _tooth():
    start, length = ROOT_W / 2 + 0.05, LENGTH - ROOT_W - 0.12
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(0, 0, start), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), (CORE + CREST) / 2)
    line = Geom2d_TrimmedCurve(Geom2d_Line(gp_Pnt2d(0, 0), gp_Dir2d(2 * math.pi, PITCH)), 0,
                               math.hypot(2 * math.pi, PITCH) * length / PITCH, True)
    helix = BRepBuilderAPI_MakeEdge(line, surface).Edge()
    BRepLib.BuildCurves3d_s(helix, 1e-9, MaxSegment=2000)
    outline = BRepBuilderAPI_MakePolygon()
    for r, z in ((CORE - 0.1, -ROOT_W / 2), (CREST, -CREST_W / 2), (CREST, CREST_W / 2), (CORE - 0.1, ROOT_W / 2)):
        outline.Add(gp_Pnt(r, 0, start + z))
    outline.Close()
    sweep = BRepOffsetAPI_MakePipeShell(BRepBuilderAPI_MakeWire(helix).Wire())
    sweep.SetMode(True)
    sweep.Add(outline.Wire(), False, False)
    sweep.Build()
    assert sweep.MakeSolid()
    return sweep.Shape()


@pytest.fixture(scope="module")
def pair():
    rod = _boolean(BRepAlgoAPI_Fuse, BRepPrimAPI_MakeCylinder(CORE, LENGTH).Shape(), _tooth())
    down, depth = gp_Ax2(gp_Pnt(0, 0, LENGTH + 0.5), gp_Dir(0, 0, -1)), CREST - CORE + 0.05
    ring = _boolean(BRepAlgoAPI_Cut, BRepPrimAPI_MakeCylinder(down, CREST + 0.5, depth + 0.5).Shape(),
                    BRepPrimAPI_MakeCone(down, CORE - 0.55, CORE - 0.05 + depth, depth + 0.5).Shape())
    return rod, ring


def test_the_default_mode_cuts_the_bevel(pair):
    rod, ring = pair
    assert _volume(rod) - _volume(_boolean(BRepAlgoAPI_Cut, rod, ring)) == pytest.approx(0.2304, abs=2e-3)
    assert _volume(_boolean(BRepAlgoAPI_Common, rod, ring)) == pytest.approx(0.2304, abs=2e-3)


def test_the_non_destructive_mode_misses_most_of_it_and_agrees_with_itself(pair):
    rod, ring = pair
    removed = _volume(rod) - _volume(_boolean(BRepAlgoAPI_Cut, rod, ring, non_destructive=True))
    common = _volume(_boolean(BRepAlgoAPI_Common, rod, ring, non_destructive=True))
    assert removed < 0.1 and common < 0.1, (
        f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): the non-destructive mode removes "
        f"{removed:.4f}mm3; re-check the catalog entry and {GUARD}")
