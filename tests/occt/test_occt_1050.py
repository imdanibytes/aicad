"""OCCT-1050: `BRepMesh_IncrementalMesh` draws no triangle on a valid cylindrical face whose thin triangular hole touches
the face's edge at a corner, though it draws the same face with no hole.

What: a face of an r 40mm cylinder (`data/occt_1050_face.brep.gz`), bounded by two ellipse arcs that meet in a corner and a
circle, with one hole of three edges, 0.23mm wide and 3mm long, one corner of it that same corner; `BRepCheck` valid.
Expected: triangles, as without the hole.
Actual: none, at every deflection tried; `GetStatusFlags` is 6 (a self-intersecting wire, a failure), and a caller that
reads only the triangulation gets a body with that face missing.
The input it was found on: the engine example's cylinder head as cast, 5 of whose 976 faces are left undrawn.

Pure OCP, no aicad import (the face is aicad's, saved by `BRepTools.Write_s`)."""
import gzip
import tempfile
from pathlib import Path

import pytest
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepMesh import BRepMesh_IncrementalMesh
from OCP.BRepTools import BRepTools
from OCP.TopAbs import TopAbs_WIRE
from OCP.TopExp import TopExp_Explorer
from OCP.TopLoc import TopLoc_Location
from OCP.TopoDS import TopoDS, TopoDS_Shape

DATA = Path(__file__).parent / "data"


def _face(holes: bool):
    """The saved face, with its hole or bounded by its outer wire alone."""
    builder, shape = BRep_Builder(), TopoDS_Shape()
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "face.brep"
        path.write_bytes(gzip.decompress((DATA / "occt_1050_face.brep.gz").read_bytes()))
        assert BRepTools.Read_s(shape, str(path), builder)
    face = TopoDS.Face(shape)
    if holes:
        return face
    plain = TopoDS.Face(face.EmptyCopied())
    builder.Add(plain, TopExp_Explorer(face, TopAbs_WIRE).Current())
    return plain


def _triangles(face, deflection: float) -> int:
    BRepTools.Clean_s(face)
    BRepMesh_IncrementalMesh(face, deflection, False, 0.3, False)
    drawn = BRep_Tool.Triangulation_s(face, TopLoc_Location())
    return 0 if drawn is None else drawn.NbTriangles()


@pytest.mark.parametrize("deflection", [0.01, 0.1, 1.0])
def test_the_face_is_valid_and_is_not_drawn(deflection):
    face = _face(True)
    assert BRepCheck_Analyzer(face).IsValid()
    assert _triangles(_face(False), deflection) > 0
    assert _triangles(face, deflection) == 0, (
        "OCCT-1050 appears fixed in this OCCT version: the face is drawn; re-check the catalog entry and "
        "kits/solid/kernel/mesher.py `_closed`")
