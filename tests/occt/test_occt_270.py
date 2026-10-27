"""OCCT-270: `BRepOffsetAPI_MakePipeShell`'s guide modes throw or misplace the profile on a straight spine and a
simple rail.

What: a 100mm straight spine along z, an r10 circle at its start, a rail through (10, 0, 0), (16, 0, 40) and
(20, 0, 100) (`GeomAPI_Interpolate`), swept with `SetMode(rail, curvilinear, contact)`.
Expected: `BRepFill_ContactOnBorder` scales the circle so the rail bounds the swept surface (a horn from r10 to
r20); `NoContact` keeps the circle unscaled, square to the spine (31416mm³).
Actual: ContactOnBorder throws `gp_Trsf::SetScaleFactor` (without curvilinear equivalence) or fails in `MakeSolid`
(with it); NoContact with curvilinear equivalence builds a valid 27534mm³: the profile tipped off its plane.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFill import BRepFill_ContactOnBorder, BRepFill_NoContact
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakePipeShell
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.GProp import GProp_GProps
from OCP.collections import HArray1_gp_Pnt
from OCP.gp import gp_Ax2, gp_Circ, gp_Dir, gp_Pnt

ENTRY = "OCCT-270"
GUARD = "kernel/evaluate.py `_apply_sweep` (scaled sections at stations, never the guide modes)"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _wire(*edges):
    maker = BRepBuilderAPI_MakeWire()
    for e in edges:
        maker.Add(e)
    return maker.Wire()


def _sweep(contact, curvilinear: bool):
    spine = _wire(BRepBuilderAPI_MakeEdge(gp_Pnt(0, 0, 0), gp_Pnt(0, 0, 100)).Edge())
    pts = HArray1_gp_Pnt(1, 3)
    for i, p in enumerate(((10, 0, 0), (16, 0, 40), (20, 0, 100))):
        pts.SetValue(i + 1, gp_Pnt(*p))
    interp = GeomAPI_Interpolate(pts, False, 1e-7)
    interp.Perform()
    rail = _wire(BRepBuilderAPI_MakeEdge(interp.Curve()).Edge())
    op = BRepOffsetAPI_MakePipeShell(spine)
    op.SetMode(rail, curvilinear, contact)
    circle = _wire(BRepBuilderAPI_MakeEdge(gp_Circ(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 10)).Edge())
    op.Add(circle, contact != BRepFill_NoContact, False)
    op.Build()
    op.MakeSolid()
    return op.Shape()


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def test_contact_on_border_throws():
    for curvilinear in (False, True):
        try:
            _sweep(BRepFill_ContactOnBorder, curvilinear)
        except Exception:
            continue
        pytest.fail(_fixed(f"ContactOnBorder (curvilinear={curvilinear}) built"))


def test_no_contact_tips_the_profile_off_its_plane():
    shape = _sweep(BRepFill_NoContact, True)
    assert BRepCheck_Analyzer(shape).IsValid()
    v = _volume(shape)
    if abs(v - math.pi * 100 * 100) < 1:
        pytest.fail(_fixed("NoContact with curvilinear equivalence keeps the circle square to the spine"))
    assert v == pytest.approx(27534, abs=5)
