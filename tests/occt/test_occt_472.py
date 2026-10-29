"""OCCT-472: `IntCurvesFace_ShapeIntersector.Perform` raises `Standard_NullObject` for some lines through a trimmed
B-spline face.

What: the freeform mouse's inner wall (`data/occt_472_face.brep.gz`: a 35 x 28 pole B-spline surface trimmed by the
booleans that cut the shell open and its posts in: an outer wire of 24 edges, one degenerate at the tip, and two
post holes), and a vertical line through it at (8.4139, 0.95415).
Expected: the line's crossings (one: the face lies over the point once).
Actual: `Perform` raises `Standard_NullObject` (as does `IntCurvesFace_Intersector`); the face rebuilt on its outer
wire alone raises too; the untrimmed surface's face gives the one crossing, and `BRepIntCurveSurface_Inter` on the
trimmed face does not raise. About 2 in 3000 random vertical lines over the face raise.

Pure OCP, no aicad import (the face is aicad's, saved by `BRepTools.Write_s`).
"""
import gzip
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest
from OCP.BRep import BRep_Builder, BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace
from OCP.BRepIntCurveSurface import BRepIntCurveSurface_Inter
from OCP.BRepTools import BRepTools
from OCP.IntCurvesFace import IntCurvesFace_ShapeIntersector
from OCP.TopoDS import TopoDS, TopoDS_Shape
from OCP.gp import gp_Dir, gp_Lin, gp_Pnt

ENTRY = "OCCT-472"
GUARD = "kernel/faces.py `Rays` (falls back to `BRepIntCurveSurface_Inter` face by face)"
LINE = gp_Lin(gp_Pnt(8.413940161786279, 0.9541543370977994, 20.083376012734625), gp_Dir(0, 0, -1))


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _face():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "face.brep"
        path.write_bytes(gzip.decompress((Path(__file__).parent / "data" / "occt_472_face.brep.gz").read_bytes()))
        shape = TopoDS_Shape()
        assert BRepTools.Read_s(shape, str(path), BRep_Builder())
    return TopoDS.Face(shape)


def _crossings(face):
    rays = IntCurvesFace_ShapeIntersector()
    rays.Load(face, 1e-6)
    rays.Perform(LINE, 1e-7, 1e9)
    return rays.NbPnt()


def test_a_line_through_the_trimmed_face_raises_null_object():
    face = _face()
    try:
        n = _crossings(face)
    except Exception as err:  # OCP's Standard_NullObject (OCCT-064)
        assert type(err).__name__ == "Standard_NullObject"
        return
    pytest.fail(_fixed(f"the line crosses the face {n} times"))


def test_the_untrimmed_surface_and_the_other_intersector_read_it():
    face = _face()
    assert _crossings(BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(face), 1e-7).Face()) == 1
    inter = BRepIntCurveSurface_Inter()
    inter.Init(face, LINE, 1e-7)  # does not raise
