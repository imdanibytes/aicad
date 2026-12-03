"""OCCT-800: `BRepFilletAPI_MakeFillet` of a block's root edges is not done where the face beside the end of the edge
(the flange's side) stands less than the radius past the block's side: a step under the radius at the edge's end.

What: a flange 60 x 40 x 10 (x -30..30, y -20..20, z 0..10) and a block 20 x (40 - 2 short) x 30 standing on it
(x -10..10, z 10..40), fused and unified; the four root edges at z = 10 filleted r5.
Expected: done and valid for any `short` (the ball rolls over the flange's top, then over its edge onto its side, as
`BRepFilletAPI_MakeFillet` does where a fillet's face ends past a sharp edge of a face it rolls on, or the fillet
stops at the step).
Actual: not done for any `short` under the radius (0.1 to 5mm), for the two roots along x (whose ends meet the
flange's sides); done and valid at 6mm, and the two roots along y alone always.
Found: the engine's intake manifold, its blocks' roots ending 0.4mm short of the flange's sides (#78), 2026-12-03.

Pure OCP, no aicad import.
"""
from importlib.metadata import PackageNotFoundError, version

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.gp import gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-800"
GUARD = "kernel/fillet_heal.py (the edges rolled) and kernel/blend_ops.py `_healed`"
R = 5.0


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def _root_fillet(short: float, along: str = "xy"):
    """(edges filleted, done, valid): the fillet r5 of the block's root edges (along x, y or both)."""
    flange = BRepPrimAPI_MakeBox(gp_Pnt(-30, -20, 0), 60, 40, 10).Shape()
    block = BRepPrimAPI_MakeBox(gp_Pnt(-10, -20 + short, 10), 20, 40 - 2 * short, 30).Shape()
    unify = ShapeUpgrade_UnifySameDomain(BRepAlgoAPI_Fuse(flange, block).Shape(), True, True, True)
    unify.Build()
    body = unify.Shape()
    fillet, seen, n = BRepFilletAPI_MakeFillet(body), [], 0
    ex = TopExp_Explorer(body, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge(ex.Current())
        ex.Next()
        if any(e.IsSame(o) for o in seen):
            continue
        seen.append(e)
        c = BRepAdaptor_Curve(e)
        p = c.Value((c.FirstParameter() + c.LastParameter()) / 2)
        if abs(p.Z() - 10) < 1e-6 and abs(p.X()) <= 10 + 1e-6 and abs(p.Y()) <= 20 - short + 1e-6:
            axis = "x" if abs(abs(p.Y()) - (20 - short)) < 1e-6 else "y"
            if axis in along:
                fillet.Add(R, e)
                n += 1
    fillet.Build()
    done = fillet.IsDone()
    return n, done, done and BRepCheck_Analyzer(fillet.Shape()).IsValid()


@pytest.mark.parametrize("short", (0.1, 0.4, 3.0, 5.0))
def test_a_root_ending_less_than_the_radius_from_a_step_is_not_done(short):
    n, done, _ = _root_fillet(short)
    assert n == 4
    assert not done, _fixed(f"the roots {short}mm short of the flange's sides fillet r5")
    n, done, _ = _root_fillet(short, "x")
    assert n == 2
    assert not done, _fixed(f"the roots along x alone, {short}mm short, fillet r5")


@pytest.mark.parametrize("short", (0.4, 6.0))
def test_the_roots_clear_of_the_step_fillet(short):
    assert _root_fillet(short, "y") == (2, True, True)
    if short > R:
        assert _root_fillet(short) == (4, True, True)
