"""OCCT-025: `DraftAngle` failures give a status code, not a cause.

`BRepOffsetAPI_DraftAngle` on a 30 x 20 x 10 box (`BRepPrimAPI_MakeBox`):

1. `Add` of the top face (parallel to the neutral plane z = 0, pull +Z):
   `AddDone()` is False with `Draft_FaceRecomputation`, a status that
   names no cause (the face cannot be drafted because it is parallel to
   the neutral plane).
2. The +X face, neutral plane z = 10, pull +Z, -75deg: the tilted plane
   would run past the -X face (30 - 10 tan 75deg < 0). Expected a failure
   that says so; actual `IsDone()` False with `Draft_EdgeRecomputation`,
   `ProblematicShape()` an edge, and `Shape()` raises `Standard_Failure`
   with an empty message. At -60 and -70deg the same call builds exactly.

Pure OCP; aicad explains the failure itself (`faceops._cannot_tilt`,
`explain.explain_draft`) and refuses a parallel face before building.
"""
import math
import sys

import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VERSION = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-025 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/faceops.py:_cannot_tilt (and explain.py:explain_draft) and the catalog entry")
Z = gp_Dir(0, 0, 1)


def face_along(shape, axis, far):
    """The planar face of `shape` normal to `axis` (0 x, 2 z) at coordinate `far`."""
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        f = TopoDS.Face(ex.Current())
        plane = BRepAdaptor_Surface(f).Plane()
        if abs(plane.Axis().Direction().Coord(axis + 1)) > 0.9 and plane.Location().Coord(axis + 1) == pytest.approx(far):
            return f
        ex.Next()
    raise LookupError((axis, far))


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def test_a_face_parallel_to_the_neutral_plane_is_refused_with_face_recomputation():
    box = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
    op = BRepOffsetAPI_DraftAngle(box)
    op.Add(face_along(box, 2, 10.0), Z, math.radians(2), gp_Pln(gp_Pnt(0, 0, 0), Z))
    assert not op.AddDone() and op.Status().name == "Draft_FaceRecomputation", FIXED


def steep(degrees):
    box = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
    op = BRepOffsetAPI_DraftAngle(box)
    op.Add(face_along(box, 0, 30.0), Z, -math.radians(degrees), gp_Pln(gp_Pnt(0, 0, 10), Z))
    assert op.AddDone()
    op.Build()
    return op


def test_a_draft_too_steep_for_a_neighbour_fails_with_an_edge_status_and_an_empty_message():
    op = steep(75)
    assert not op.IsDone() and op.Status().name == "Draft_EdgeRecomputation", FIXED
    problem = op.ProblematicShape()
    assert not problem.IsNull() and problem.ShapeType().name == "TopAbs_EDGE", FIXED
    with pytest.raises(Exception) as raised:
        op.Shape()
    # macOS arm64 reports the base class; on Linux x86_64 (OCP 8.0.1) the subclass survives the boundary
    # (neither derives from the other in Python: see OCCT-025's Linux note)
    cls = "Standard_Failure" if sys.platform == "darwin" else "Standard_ConstructionError"
    assert type(raised.value).__name__ == cls and str(raised.value) == "", FIXED


@pytest.mark.parametrize("degrees", [60, 70])
def test_less_steep_drafts_build_exactly(degrees):
    """Control: the foot stays inside the box (30 - 10 tan a > 0)."""
    op = steep(degrees)
    assert op.IsDone()
    assert volume(op.Shape()) == pytest.approx(6000 - 20 * 50 * math.tan(math.radians(degrees)), rel=1e-9)
