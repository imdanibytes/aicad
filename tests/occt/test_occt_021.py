"""OCCT-021: a draft angle under 1e-4 rad leaves the face untouched.

`BRepOffsetAPI_DraftAngle` on a 30 x 20 x 10 box (`BRepPrimAPI_MakeBox`):
the +X face, neutral plane z = 0, pull direction +Z, angle 0.5e-4 rad.
Expected: the face tilts by 0.5e-4 rad (its normal gains a Z component of
sin(0.5e-4)) and the volume drops by 20 * 10^2 / 2 * tan(0.5e-4) = 0.05.
Actual: `AddDone()` and `IsDone()` are True and the status is
`Draft_NoError`, but the face has no `Generated` or `Modified` image, the
result's +X face is the input face itself and the volume is unchanged.
Just above the limit (1.01e-4 rad) the same call tilts the face.

Pure OCP; aicad's guard is `sweeps.MIN_TAPER` (a taper at or below 1e-4 rad
is refused, not built straight).
"""
import math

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
FIXED = (f"OCCT-021 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/sweeps.py:tapered_prism (MIN_TAPER) and the catalog entry")


def faces(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        out.append(TopoDS.Face(ex.Current()))
        ex.Next()
    return out


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def x_face(shape):
    """The face of `shape` whose plane's normal is mostly along X and lies at x = 30 at z = 0."""
    for f in faces(shape):
        surface = BRepAdaptor_Surface(f)
        if surface.GetType().name == "GeomAbs_Plane" and abs(surface.Plane().Axis().Direction().X()) > 0.9 \
                and surface.Plane().Location().X() > 1:
            return f
    raise LookupError("no +X face")


def draft_x_face(angle):
    box = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
    face = x_face(box)
    op = BRepOffsetAPI_DraftAngle(box)
    op.Add(face, gp_Dir(0, 0, 1), angle, gp_Pln(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)))
    op.Build()
    return op, face


def test_a_draft_under_1e_4_rad_leaves_the_face_untouched():
    angle = 0.5e-4
    op, face = draft_x_face(angle)
    assert op.AddDone() and op.IsDone() and op.Status().name == "Draft_NoError"
    result = op.Shape()
    tilted = x_face(result)
    untouched = (len(op.Generated(face)) == 0 and len(op.Modified(face)) == 0 and tilted.IsSame(face)
                 and BRepAdaptor_Surface(tilted).Plane().Axis().Direction().Z() == pytest.approx(0, abs=1e-15)
                 and volume(result) == pytest.approx(6000, abs=1e-9))
    # a fix: one Generated image, normal Z = sin(angle), volume 6000 - 20 * 10^2 / 2 * tan(angle)
    assert untouched, FIXED


def test_just_above_the_limit_the_same_draft_tilts_the_face():
    """Control: 1.01e-4 rad builds as expected, so the limit is the angle, not the input."""
    angle = 1.01e-4
    op, face = draft_x_face(angle)
    assert op.IsDone() and len(op.Generated(face)) == 1
    assert 6000 - volume(op.Shape()) == pytest.approx(20 * 10**2 / 2 * math.tan(angle), rel=1e-6)
