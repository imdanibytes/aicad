"""OCCT-1032: `BRepAlgoAPI_Splitter` finds nothing where a closed outline lying in a freeform face crosses nothing.

What: a face of a B-spline surface (a pump's volute, `data/occt_1032_face_and_outline.brep.gz`) and an 82.6mm outline of
two edges lying in it, which a cut by that same face made; the face split along the outline.
Expected: two faces, the outline's inside (547mm2) and the rest.
Actual: one face, the operation done. `BRepFeat_SplitShape`, given the same wire, makes the two.

Pure OCP, no aicad import (the shapes are aicad's, saved by `BRepTools.Write_s`).
"""
import gzip
import tempfile
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path

import pytest
from OCP.BRep import BRep_Builder
from OCP.BRepAlgoAPI import BRepAlgoAPI_Splitter
from OCP.BRepFeat import BRepFeat_SplitShape
from OCP.BRepGProp import BRepGProp
from OCP.BRepTools import BRepTools
from OCP.collections import List_TopoDS_Shape
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Iterator, TopoDS_Shape

ENTRY = "OCCT-1032"
GUARD = "kernel/paste.py `_pieces`"
DATA = Path(__file__).parent / "data"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _given():
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "shapes.brep"
        path.write_bytes(gzip.decompress((DATA / "occt_1032_face_and_outline.brep.gz").read_bytes()))
        shape = TopoDS_Shape()
        assert BRepTools.Read_s(shape, str(path), BRep_Builder())
    children = TopoDS_Iterator(shape)
    face = TopoDS.Face(children.Value())
    children.Next()
    return face, TopoDS.Wire(children.Value())


def _areas(shape) -> list[float]:
    out, explorer = [], TopExp_Explorer(shape, TopAbs_FACE)
    while explorer.More():
        props = GProp_GProps()
        BRepGProp.SurfaceProperties_s(explorer.Current(), props, 1e-9)
        out.append(props.Mass())
        explorer.Next()
    return sorted(out)


def test_an_outline_lying_in_a_face_does_not_split_it():
    face, outline = _given()
    op, arguments, tools = BRepAlgoAPI_Splitter(), List_TopoDS_Shape(), List_TopoDS_Shape()
    arguments.Append(face)
    tools.Append(outline)
    op.SetArguments(arguments)
    op.SetTools(tools)
    op.Build()
    assert op.IsDone()
    split = _areas(op.Shape())
    laid = BRepFeat_SplitShape(face)
    laid.Add(outline, face)
    laid.Build()
    assert laid.IsDone()
    assert _areas(laid.Shape())[0] == pytest.approx(547, abs=0.5)
    if len(split) != 1:
        pytest.fail(f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): the splitter makes {len(split)} "
                    f"faces. Re-check the guard at {GUARD} and the catalog entry.")
