"""OCCT-027: `BRepAlgoAPI_Splitter` maps a face to a compound, can return a compound, and breaks the solid on a coplanar plane.

The OCCT-level part, reproduced: `BRepAlgoAPI_Splitter` with one argument,
the +X face of a 30 x 20 x 10 box (`BRepPrimAPI_MakeBox` at (-15, -10, 0)),
and one tool, a large planar face lying in that face's own plane (x = 15).
The face is not split. Expected: its history is empty (as it is for a tool
that misses the face, and for the edges a crossing tool does not cut).
Actual: `Modified(face)` returns the face itself, and `Modified(edge)` of
each of its 4 edges returns that edge (`IsSame` and `IsEqual` the input).
Following that history literally (`BRepTools_ReShape`, replacing each
modified shape with its images) is how aicad's spike got an invalid solid
that lost volume (spike section 4).

Not reproduced at OCCT level (aicad's own route): the face-to-compound
history was `BRepTools_ReShape` replacing the face with a compound of its
pieces, and the COMPOUND result came from a `BRepAlgoAPI_Cut` result (a
compound) as input; on a solid the same split gives a valid solid.

Pure OCP; aicad splits with `BRepFeat_SplitShape` instead (`faceops.split_faces`).
"""
import OCP
import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.collections import List_TopoDS_Shape
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

VERSION = getattr(OCP, "__version__", "unknown")
FIXED = (f"OCCT-027 appears fixed in this OCCT version (OCP {VERSION}): re-check the guard at "
         "src/aicad/kernel/faceops.py:split_faces (the route: BRepFeat_SplitShape, not BRepAlgoAPI_Splitter) "
         "and the catalog entry")


def explore(shape, kind, cast):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(cast(ex.Current()))
        ex.Next()
    return out


def x_face():
    box = BRepPrimAPI_MakeBox(gp_Pnt(-15, -10, 0), 30.0, 20.0, 10.0).Shape()
    return next(f for f in explore(box, TopAbs_FACE, TopoDS.Face)
                if abs(BRepAdaptor_Surface(f).Plane().Axis().Direction().X()) > 0.9
                and BRepAdaptor_Surface(f).Plane().Location().X() == pytest.approx(15))


def split(face, plane):
    tool = BRepBuilderAPI_MakeFace(plane, -100, 100, -100, 100).Face()
    op = BRepAlgoAPI_Splitter()
    arguments, tools = List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(face)
    tools.Append(tool)
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.Build()
    assert op.IsDone()
    return op


def test_a_coplanar_tool_reports_the_unsplit_face_and_its_edges_modified_into_themselves():
    face = x_face()
    op = split(face, gp_Pln(gp_Pnt(15, 0, 5), gp_Dir(1, 0, 0)))
    images = list(op.Modified(face))
    assert op.Shape().IsSame(face)  # not split: the result is the face itself
    self_modified = len(images) == 1 and images[0].IsEqual(face)
    for edge in explore(face, TopAbs_EDGE, TopoDS.Edge):
        edge_images = list(op.Modified(edge))
        self_modified = self_modified and len(edge_images) == 1 and edge_images[0].IsEqual(edge)
    assert self_modified, FIXED


def test_a_tool_that_misses_or_crosses_reports_no_unchanged_shape_modified():
    """Control: the history this case should have."""
    face = x_face()
    misses = split(face, gp_Pln(gp_Pnt(0, 0, 40), gp_Dir(0, 0, 1)))
    assert len(misses.Modified(face)) == 0
    assert all(len(misses.Modified(e)) == 0 for e in explore(face, TopAbs_EDGE, TopoDS.Edge))
    crosses = split(face, gp_Pln(gp_Pnt(0, 0, 4), gp_Dir(0, 0, 1)))
    assert len(crosses.Modified(face)) == 2
    # the top and bottom edges are not cut, and are not reported
    assert sorted(len(crosses.Modified(e)) for e in explore(face, TopAbs_EDGE, TopoDS.Edge)) == [0, 0, 2, 2]
