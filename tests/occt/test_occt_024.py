"""OCCT-024: `DraftAngle` cannot follow a neighbour in the drafted face's plane.

A 30 x 20 x 10 box (`BRepPrimAPI_MakeBox`) whose +X face is split at z = 3
by `BRepFeat_SplitShape` (the edge from `BRepAlgoAPI_Section` with the
plane z = 3) into a lower and an upper piece in one plane; their shared
edge is marked C0 (`BRep_Builder::Continuity`) so the draft does not spread
across it (OCCT-028). `BRepOffsetAPI_DraftAngle`, neutral plane z = 0,
pull +Z, 2deg:

1. the lower piece alone: expected a refusal (its tilted plane no longer
   meets the upright upper piece at z = 3); actual `IsDone()` with
   `Draft_NoError` and an invalid solid.
2. both pieces: expected the same solid as drafting the unsplit face (one
   plane through x = 30, z = 0; volume 6000 - 20 * 10^2 / 2 * tan 2deg);
   actual not done, `Draft_EdgeRecomputation`, and `Shape()` raises.

Pure OCP; aicad refuses both before building (`faceops._require_siblings_follow`).
"""
import math

import OCP
import pytest
from OCP.BRep import BRep_Builder
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GeomAbs import GeomAbs_C0
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VERSION = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-024 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/faceops.py:_require_siblings_follow and the catalog entry")
Z = gp_Dir(0, 0, 1)
NEUTRAL = gp_Pln(gp_Pnt(0, 0, 0), Z)


def explore(shape, kind, cast):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(cast(ex.Current()))
        ex.Next()
    return out


def centroid_z(face):
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props)
    return props.CentreOfMass().Z()


def volume(shape):
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def split_x_face_at(z):
    """(body, lower piece, upper piece): the box with its +X face split at `z`, the split edge creased C0."""
    box = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
    face = next(f for f in explore(box, TopAbs_FACE, TopoDS.Face)
                if abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().X()) > 0.9
                and BRepAdaptor_Surface(f).Plane().Location().X() > 1)
    section = BRepAlgoAPI_Section(face, gp_Pln(gp_Pnt(0, 0, z), Z), False)
    section.Build()
    split = BRepFeat_SplitShape(box)
    for edge in section.Generated(face):
        split.Add(TopoDS.Edge(edge), face)
    split.Build()
    lower, upper = sorted((TopoDS.Face(s) for s in split.Modified(face)), key=centroid_z)
    upper_edges = explore(upper, TopAbs_EDGE, TopoDS.Edge)
    shared = [e for e in explore(lower, TopAbs_EDGE, TopoDS.Edge) if any(e.IsSame(x) for x in upper_edges)]
    assert len(shared) == 1
    BRep_Builder().Continuity(shared[0], lower, upper, GeomAbs_C0)
    return split.Shape(), lower, upper


def test_drafting_one_piece_beside_its_coplanar_sibling_builds_an_invalid_solid():
    body, lower, _ = split_x_face_at(3.0)
    op = BRepOffsetAPI_DraftAngle(body)
    op.Add(lower, Z, math.radians(2), NEUTRAL)
    op.Build()
    silent = op.AddDone() and op.IsDone() and op.Status().name == "Draft_NoError"
    assert silent and not BRepCheck_Analyzer(op.Shape()).IsValid(), FIXED


def test_drafting_both_coplanar_pieces_about_one_plane_cannot_build():
    body, lower, upper = split_x_face_at(3.0)
    op = BRepOffsetAPI_DraftAngle(body)
    for piece in (lower, upper):
        op.Add(piece, Z, math.radians(2), NEUTRAL)
        assert op.AddDone()
    op.Build()
    assert not op.IsDone() and op.Status().name == "Draft_EdgeRecomputation", FIXED
    with pytest.raises(Exception):
        op.Shape()


def test_the_unsplit_face_drafts_to_the_expected_solid():
    """Control: what drafting both pieces should give."""
    box = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
    face = next(f for f in explore(box, TopAbs_FACE, TopoDS.Face)
                if abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().X()) > 0.9
                and BRepAdaptor_Surface(f).Plane().Location().X() > 1)
    op = BRepOffsetAPI_DraftAngle(box)
    op.Add(face, Z, math.radians(2), NEUTRAL)
    op.Build()
    assert BRepCheck_Analyzer(op.Shape()).IsValid()
    assert volume(op.Shape()) == pytest.approx(6000 - 20 * 10**2 / 2 * math.tan(math.radians(2)), rel=1e-9)
