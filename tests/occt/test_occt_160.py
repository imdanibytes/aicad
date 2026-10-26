"""OCCT-160: `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` of a smooth loft through spline sections, opened at
its flat bottom, hands back the solid unhollowed (done, valid, the same volume) or throws; the simple offset of its
open shell (`MakeThickSolidBySimple`) hollows it.

What: a mouse-like body, `BRepOffsetAPI_ThruSections` (smooth, not ruled) through four sections in planes x = 0, 40,
80 and 120, each a closed wire of a straight foot along y on z = 0 and one interpolated B-spline (`GeomAPI_Interpolate`)
over the top back to the foot's start: half widths 18, 31, 30, 12mm and heights 14, 36, 33, 12mm. Its faces: the
flat bottom, one B-spline top and two flat end caps (all B-splines as the loft makes them). The bottom removed, offset -2mm.
Expected: a 2mm hollow, open at the bottom (as the same call does on a box).
Actual: with `GeomAbs_Arc` joins (the default, aicad's), the result is the input solid (the same volume, nothing
removed) or the call throws (`Standard_Failure` from the offset's intersection); with `GeomAbs_Intersection` the same.
Filleting the caps' top edges first (every kept edge tangent; tried on the
mouse probe's 7-section loft) does not help: `BRep_Tool:: no parameter on edge` (Arc) or a bare failure
(Intersection). The simple offset of the open shell (the faces less the
bottom) builds a valid solid at once, its inner faces offset surfaces exactly 2mm from the outer ones and its rim walls
stood on the open edges, the outer faces kept as they were.
The input it was found on: the mouse example's first probe (`examples/mouse`, a 7-section loft), 2026-10-26.

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRep import BRep_Builder
from OCP.Bnd import Bnd_Box
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffset import BRepOffset_Skin
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid, BRepOffsetAPI_ThruSections
from OCP.collections import HArray1_gp_Pnt, List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Arc, GeomAbs_Intersection
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.gp import gp_Pnt
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS, TopoDS_Shell

ENTRY = "OCCT-160"
GUARD = "kernel/ops.py `shell` (falls back to `_smooth_shell`, the simple offset, on a smooth freeform body)"
STATIONS = [(0, 18, 14), (40, 31, 36), (80, 30, 33), (120, 12, 12)]
WALL = 2.0


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _section(x, hw, h):
    pts = [(hw, 0), (hw * 0.97, h * 0.45), (0, h), (-hw * 0.97, h * 0.45), (-hw, 0)]
    arr = HArray1_gp_Pnt(1, len(pts))
    for i, (y, z) in enumerate(pts, 1):
        arr.SetValue(i, gp_Pnt(x, y, z))
    interp = GeomAPI_Interpolate(arr, False, 1e-7)
    interp.Perform()
    top = BRepBuilderAPI_MakeEdge(interp.Curve()).Edge()
    foot = BRepBuilderAPI_MakeEdge(gp_Pnt(x, -hw, 0), gp_Pnt(x, hw, 0)).Edge()
    wire = BRepBuilderAPI_MakeWire(foot, top)
    return wire.Wire()


def _loft():
    op = BRepOffsetAPI_ThruSections(True, False)
    for x, hw, h in STATIONS:
        op.AddWire(_section(x, hw, h))
    op.Build()
    return op.Shape()


def _faces(shape):
    out, ex = [], TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        out.append(TopoDS.Face(ex.Current()))
        ex.Next()
    return out


def _volume(shape) -> float:
    g = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, g)
    return g.Mass()


def _bottom(faces):
    """The bottom: the face lying on z = 0 (the loft makes it a flat B-spline, as it does the caps)."""
    for f in faces:
        box = Bnd_Box()
        BRepBndLib.Add_s(f, box)
        if box.CornerMax().Z() < 1e-3:
            return f
    raise AssertionError("no bottom face")


def _join(solid, opening, join):
    removed = List_TopoDS_Shape()
    removed.Append(opening)
    op = BRepOffsetAPI_MakeThickSolid()
    try:
        op.MakeThickSolidByJoin(solid, removed, -WALL, 1e-3, BRepOffset_Skin, False, False, join)
        op.Build()
    except Exception:
        return None
    return op.Shape() if op.IsDone() else None


def test_the_join_offset_leaves_the_loft_unhollowed_or_throws():
    solid = _loft()
    before = _volume(solid)
    assert before > 1e5
    faces = _faces(solid)
    for join in (GeomAbs_Arc, GeomAbs_Intersection):
        result = _join(solid, _bottom(faces), join)
        hollowed = result is not None and _volume(result) < 0.9 * before
        assert not hollowed, _fixed(f"the join offset ({join.name}) hollowed the loft")


def test_the_simple_offset_of_the_open_shell_hollows_it():
    solid = _loft()
    faces = _faces(solid)
    bottom = _bottom(faces)
    builder, shell = BRep_Builder(), TopoDS_Shell()
    builder.MakeShell(shell)
    for f in faces:
        if not f.IsSame(bottom):
            builder.Add(shell, f)
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidBySimple(shell, -WALL)
    op.Build()
    assert op.IsDone()
    result = op.Shape()
    assert BRepCheck_Analyzer(result).IsValid()
    g = GProp_GProps()
    BRepGProp.SurfaceProperties_s(shell, g)
    area = g.Mass()
    # a thin wall's volume is about its outer area times its thickness (less, as the inner skin is smaller)
    assert 0.8 * area * WALL < _volume(result) < area * WALL
    for f in faces:  # the outer faces are kept; each one's inner offset is Generated from it
        if not f.IsSame(bottom):
            assert op.Generated(f).Size() == 1


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
