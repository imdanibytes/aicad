"""OCCT-1010: `BRepOffset_MakeOffset` rewrites the face it is given to thicken, and so the body that holds it.

What: a block with an 80mm bore that two leaning 27mm holes cross. A small box is joined onto the block's far side
before and after the leaning holes' walls are thickened by 3mm, each time on a fresh copy of the block.
Expected: thickening reads the face; the same join adds the box's 500mm3 outside the block both times.
Actual: the join after it adds 596mm3 and its result is not valid. Copies of the walls thickened, nothing changes.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_Copy
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffset import BRepOffset_MakeOffset, BRepOffset_Skin
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Intersection
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-1010"
GUARD = "kernel/steps.py `_layer` (thickens a copy of the face)"

BORE, HOLE, LEAN = 40.0, 13.5, math.radians(20)


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _block():
    body = BRepPrimAPI_MakeBox(gp_Pnt(-60, -50, 0), 120, 100, 60).Shape()
    tools = [BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, -1), gp_Dir(0, 0, 1)), BORE, 13).Shape()]
    tools += [BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, side * 26, -5), gp_Dir(0, side * math.sin(LEAN), math.cos(LEAN))),
                                       HOLE, 40).Shape() for side in (1, -1)]
    for tool in tools:
        body = BRepAlgoAPI_Cut(body, tool).Shape()
    return body


def _hole_walls(body) -> list:
    found, faces = [], TopExp_Explorer(body, TopAbs_FACE)
    while faces.More():
        face = TopoDS.Face(faces.Current())
        s = BRepAdaptor_Surface(face)
        if s.GetType() == GeomAbs_Cylinder and abs(s.Cylinder().Radius() - HOLE) < 1e-9:
            found.append(face)
        faces.Next()
    return found


def _thicken(face) -> None:
    op = BRepOffset_MakeOffset()
    op.Initialize(face, 3.0, 1e-4, BRepOffset_Skin, False, False, GeomAbs_Intersection, True, False)
    op.MakeOffsetShape()
    assert op.IsDone()


def _joined(body) -> tuple[float, bool]:
    """What joining the box onto a copy of `body` adds, and whether the result is valid."""
    box = BRepPrimAPI_MakeBox(gp_Pnt(55, -10, 20), 10, 10, 10).Shape()
    result = BRepAlgoAPI_Fuse(BRepBuilderAPI_Copy(body).Shape(), box).Shape()
    return _volume(result) - _volume(body), BRepCheck_Analyzer(result).IsValid()


def test_thickening_a_face_changes_the_body_that_holds_it():
    body = _block()
    added, valid = _joined(body)
    assert valid and added == pytest.approx(500, abs=0.1)
    for wall in _hole_walls(body):
        _thicken(wall)
    added, valid = _joined(body)
    assert not valid and added > 550, f"{ENTRY} is fixed in {occt_version()}: drop the guard, {GUARD}"


def test_thickening_a_copy_of_the_face_leaves_the_body():
    body = _block()
    for wall in _hole_walls(body):
        _thicken(BRepBuilderAPI_Copy(wall).Shape())
    added, valid = _joined(body)
    assert valid and added == pytest.approx(500, abs=0.1)
