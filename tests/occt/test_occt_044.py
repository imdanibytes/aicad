"""OCCT-044: `MakePipeShell` sweeps a lone profile from the spine point nearest it, not from the spine's start.

What: a helix spine (radius 5, pitch 4.712, 0 to 30 along +Z, starting at (5, 0, 0)) swept in Frenet mode by
one profile, a radius-0.6 circle in the XZ plane centred at (5, 0, v), added with
`Add(profile, WithContact=False, WithCorrection=False)`.
Expected (as a user reads it): the profile is the first section; the sweep starts where the profile is.
Actual: the profile is placed at the spine point nearest it, and the sweep then runs from the spine's start,
so the first section is the profile moved back down the helix by a whole number of turns: at v = 2 it is the
profile itself (z = 2), at v = 5 it is at z = 0.288 (5 - 4.712), at v = 15 at z = 0.864 (15 - 3 * 4.712).
Documented placement (`BRepFill_SectionPlacement`); a note, not a claimed defect.

Pure OCP; no aicad imports.
"""
import math

import OCP
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepGProp import BRepGProp
from OCP.BRepLib import BRepLib
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.Geom import Geom_CylindricalSurface
from OCP.Geom2d import Geom2d_Line, Geom2d_TrimmedCurve
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Ax2, gp_Ax3, gp_Circ, gp_Dir, gp_Dir2d, gp_Pnt, gp_Pnt2d

OCCT = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-044 appears fixed in this OCCT version ({OCCT}): re-check the guard at "
         "src/aicad/kernel/helix.py:swept_tool (the spine lifted by _centroid) and the catalog entry")

R, PITCH, LENGTH = 5.0, 4.712, 30.0


def _first_section_height(v: float) -> float:
    surface = Geom_CylindricalSurface(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(1, 0, 0)), R)
    line = Geom2d_TrimmedCurve(Geom2d_Line(gp_Pnt2d(0, 0), gp_Dir2d(2 * math.pi, PITCH)), 0.0,
                               math.hypot(2 * math.pi, PITCH) * LENGTH / PITCH, True)
    edge = BRepBuilderAPI_MakeEdge(line, surface).Edge()
    BRepLib.BuildCurves3d_s(edge, 1e-9, MaxSegment=2000)
    circle = gp_Circ(gp_Ax2(gp_Pnt(R, 0, v), gp_Dir(0, 1, 0)), 0.6)
    profile = BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(circle).Edge()).Wire()
    sweep = BRepOffsetAPI_MakePipeShell(BRepBuilderAPI_MakeWire(edge).Wire())
    sweep.SetMode(True)  # Frenet
    sweep.Add(profile, False, False)
    sweep.Build()
    assert sweep.IsDone() and sweep.MakeSolid()
    props = GProp_GProps()
    BRepGProp.LinearProperties_s(sweep.FirstShape(), props)
    return props.CentreOfMass().Z()


def test_a_profile_turns_up_the_helix_is_swept_from_turns_lower():
    # control: within half a pitch of the spine's start, the first section is the profile where it was drawn
    assert abs(_first_section_height(2.0) - 2.0) < 1e-3

    for v, turns in ((5.0, 1), (15.0, 3)):
        z = _first_section_height(v)
        assert abs(z - (v - turns * PITCH)) < 1e-3, FIXED + f" (profile at z = {v}: first section at z = {z:.4f})"
