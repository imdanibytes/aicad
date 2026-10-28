"""OCCT-350: `BRepOffsetAPI_ThruSections` makes its sections compatible by taking every section's knots.

What: 33 closed periodic B-spline rings (`GeomAPI_Interpolate`, periodic, 48 points each, a fluted column: r 40 to 55
with eight flutes that twist), skinned smooth (`ThruSections(True, False)`, `CheckCompatibility(False)`).
Expected (what aicad's `Skin` wants): a surface about as fine as its rings, about 48 poles round.
Actual: each ring interpolated at its own chord lengths has its own knots, and the skin's surface carries the union
of them: 1331 poles round. Booleans, volumes and offsets on it run 10 to 100 times longer (a `MakeThickSolidByJoin`
of 64 x 17 rings 114s, of 128 x 37 over ten minutes). The same rings interpolated at shared parameters give 49.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRep import BRep_Tool
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge, BRepBuilderAPI_MakeWire
from OCP.BRepOffsetAPI import BRepOffsetAPI_ThruSections
from OCP.GeomAdaptor import GeomAdaptor_Surface
from OCP.GeomAPI import GeomAPI_Interpolate
from OCP.GeomAbs import GeomAbs_BSplineSurface
from OCP.TopAbs import TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.collections import HArray1_double, HArray1_gp_Pnt
from OCP.gp import gp_Pnt

ENTRY = "OCCT-350"
GUARD = "kernel/skins.py `params` (every ring interpolated at the same averaged chord-length parameters)"
N, RINGS = 48, 33


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _ring(s: float, shared: bool):
    arr = HArray1_gp_Pnt(1, N)
    for i in range(N):
        t = 2 * math.pi * i / N
        r = 40 + 15 * math.sin(math.pi * s) + 2 * math.cos(8 * t + 1.5 * s)
        arr.SetValue(i + 1, gp_Pnt(r * math.cos(t), r * math.sin(t), 180 * s))
    if shared:
        par = HArray1_double(1, N + 1)
        for i in range(N + 1):
            par.SetValue(i + 1, i / N)
        curve = GeomAPI_Interpolate(arr, par, True, 1e-7)
    else:
        curve = GeomAPI_Interpolate(arr, True, 1e-7)
    curve.Perform()
    return BRepBuilderAPI_MakeWire(BRepBuilderAPI_MakeEdge(curve.Curve()).Edge()).Wire()


def _side_poles(shared: bool) -> int:
    op = BRepOffsetAPI_ThruSections(True, False)
    op.CheckCompatibility(False)
    for j in range(RINGS):
        op.AddWire(_ring((1 - math.cos(math.pi * j / (RINGS - 1))) / 2, shared))
    op.Build()
    assert op.IsDone()
    explorer = TopExp_Explorer(op.Shape(), TopAbs_FACE)
    while explorer.More():
        surface = GeomAdaptor_Surface(BRep_Tool.Surface_s(TopoDS.Face(explorer.Current())))
        if surface.GetType() == GeomAbs_BSplineSurface:
            return surface.NbUPoles()
        explorer.Next()
    raise AssertionError("no B-spline side")


def test_rings_at_their_own_parameters_skin_a_surface_of_every_rings_knots():
    poles = _side_poles(shared=False)
    if poles < 100:
        pytest.fail(_fixed(f"the side has {poles} poles round"))
    assert poles == 1331


def test_rings_at_shared_parameters_skin_a_surface_as_fine_as_one():
    assert _side_poles(shared=True) <= N + 3
