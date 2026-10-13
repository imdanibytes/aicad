"""OCCT-028: split edges are smooth (CN), and a unify merge undoes the split.

A 30 x 20 x 10 box (`BRepPrimAPI_MakeBox`) whose +X face is split at z = 4
by `BRepFeat_SplitShape` (the edge from `BRepAlgoAPI_Section` with the
plane z = 4). The two pieces share one `Geom_Plane`, and SplitShape gives
the edge between them continuity CN (`BRep_Tool::Continuity`) although it
is an edge between two separate faces. `BRepOffsetAPI_DraftAngle` of only
the lower piece (neutral plane z = 4, pull +Z, -2deg) therefore spreads
across that edge: expected the lower piece tilted alone, volume
6000 - 20 * 4^2 / 2 * tan 2deg = 5994.413 (what it gives once the edge is
marked C0); actual the upper piece tilts too (`ConnectedFaces` = 2, the
upper piece reported `Generated`), a valid solid of volume 6006.984.
SplitShape also reports a face it did not touch (-X) `Modified` into itself.

Not tested: `ShapeUpgrade_UnifySameDomain` merging the two pieces back into
one face is that tool's documented purpose (aicad keeps the split edges
with `KeepShape`), not an OCCT defect.

Pure OCP; aicad marks every split edge C0 (`faceops.split_faces`) and keeps
them through `ops.fuse`'s unify.
"""
import math

import OCP
import pytest
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Section
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GeomAbs import GeomAbs_C0, GeomAbs_CN
from OCP.GProp import GProp_GProps
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VERSION = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-028 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/faceops.py:split_faces (the C0 crease; ops.py:fuse KeepShape) and the catalog entry")
Z = gp_Dir(0, 0, 1)
T2 = math.tan(math.radians(2))
LOWER_ONLY = 6000 - 20 * 4**2 / 2 * T2
BOTH_TILTED = LOWER_ONLY + 20 * 6**2 / 2 * T2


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


def x_face(box, far):
    return next(f for f in explore(box, TopAbs_FACE, TopoDS.Face)
                if abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().X()) > 0.9
                and BRepAdaptor_Surface(f).Plane().Location().X() == pytest.approx(far))


def split_x_face_at(z):
    """(SplitShape builder, box, lower piece, upper piece, the edge they share)."""
    box = BRepPrimAPI_MakeBox(30.0, 20.0, 10.0).Shape()
    face = x_face(box, 30)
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
    return split, box, lower, upper, shared[0]


def draft_lower(body, lower):
    op = BRepOffsetAPI_DraftAngle(body)
    op.Add(lower, Z, -math.radians(2), gp_Pln(gp_Pnt(0, 0, 4), Z))
    op.Build()
    assert op.IsDone()
    return op


def test_the_edge_between_two_pieces_of_a_split_face_is_cn():
    _, _, lower, upper, edge = split_x_face_at(4.0)
    assert BRep_Tool.Continuity_s(edge, lower, upper) == GeomAbs_CN, FIXED


def test_drafting_one_piece_tilts_its_sibling_across_the_split_edge():
    split, _, lower, upper, _ = split_x_face_at(4.0)
    op = draft_lower(split.Shape(), lower)
    assert BRepCheck_Analyzer(op.Shape()).IsValid()
    spread = len(op.ConnectedFaces(lower)) == 2 and len(op.Generated(upper)) == 1 \
        and volume(op.Shape()) == pytest.approx(BOTH_TILTED, rel=1e-9)
    assert spread, FIXED


def test_split_shape_reports_an_untouched_face_modified_into_itself():
    split, box, _, _, _ = split_x_face_at(4.0)
    back = x_face(box, 0)
    images = list(split.Modified(back))
    assert len(images) == 1 and images[0].IsSame(back), FIXED


def test_with_the_edge_marked_c0_only_the_lower_piece_tilts():
    """Control: the expected result, once the edge is declared C0."""
    split, _, lower, upper, edge = split_x_face_at(4.0)
    BRep_Builder().Continuity(edge, lower, upper, GeomAbs_C0)
    op = draft_lower(split.Shape(), lower)
    assert len(op.ConnectedFaces(lower)) == 1 and len(op.Generated(upper)) == 0
    assert BRepCheck_Analyzer(op.Shape()).IsValid() and volume(op.Shape()) == pytest.approx(LOWER_ONLY, rel=1e-9)
