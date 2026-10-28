"""OCCT-470: `BRepOffsetAPI_MakeFilling` takes a G2 edge constraint and then fails on it: "The continuity is not G0
G1 or G2".

What: a filling bounded by a box's top face's four edges, each added as a constraint on that face at `GeomAbs_G2`.
Expected: a plate meeting the face curvature-continuously (here the face itself), or a refusal at `Add`.
Actual: `Add` accepts the G2 constraints and `Build` raises `Standard_Failure` "BRepFill : The continuity is not G0
G1 or G2": `BRepFill_Filling` builds only G0 and G1 edge constraints. The same edges at `GeomAbs_G1` build. (And a
`GeomPlate` built with G2 curve constraints loses them in `GeomPlate_MakeApprox`'s B-spline.)

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeFilling
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.GeomAbs import GeomAbs_G1, GeomAbs_G2
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-470"
GUARD = "kernel/blends.py `_corner_patch` (G1 plate, its curvature jump measured and reported as blend-corner)"


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _filling(order):
    box = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    face = TopoDS.Face(TopExp_Explorer(box, TopAbs_FACE).Current())
    filling = BRepOffsetAPI_MakeFilling()
    explorer = TopExp_Explorer(face, TopAbs_EDGE)
    while explorer.More():
        filling.Add(TopoDS.Edge(explorer.Current()), face, order, True)
        explorer.Next()
    return filling


def test_a_g2_edge_constraint_is_taken_and_then_refused_as_not_g2():
    filling = _filling(GeomAbs_G2)
    try:
        filling.Build()
    except Exception as err:  # OCP's Standard_Failure (OCCT-064)
        assert "continuity is not G0 G1 or G2" in str(err)
        return
    pytest.fail(_fixed(f"a G2 filling built (done: {filling.IsDone()})"))


def test_the_same_edges_at_g1_build():
    filling = _filling(GeomAbs_G1)
    filling.Build()
    assert filling.IsDone()
