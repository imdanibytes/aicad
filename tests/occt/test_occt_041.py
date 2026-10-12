"""OCCT-041: `BRepFilletAPI_MakeChamfer` reports no failing edge, and fails at a size just above ones that work.

What: a failed chamfer is `IsDone()` False and nothing else: unlike
`BRepFilletAPI_MakeFillet`, the chamfer builder has no `NbFaultyContours`,
`FaultyContour`, `StripeStatus` or `HasResult`. And whether an edge fails
depends on the edges chamfered with it, so it cannot be found edge by edge.
Input: a 30 x 20 x 10 ring (2mm walls, open top and bottom) with two r2
cylinder bosses fused inside one end wall, each leaving a 0.3mm stretch of
the wall's inner edge to the corner; the top face's 12 edges chamfered.
Expected: a failure that names its edge; an edge that chamfers in a set also
chamfers alone.
Actual: each boss's arc alone fails at every size tried (0.2mm up), while all
12 edges together chamfer at 0.4 and 0.47mm; at 0.5mm all 12 fail, with no way
to ask which edge.
"""
import math
from importlib.metadata import PackageNotFoundError, version

from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeChamfer, BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.GeomAbs import GeomAbs_Circle
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


FIXED = ("OCCT-041 appears fixed in this OCCT version ({}): re-check the guard at "
         "src/aicad/kernel/edge_retry.py:edge_report and the catalog entry")
FAULT_API = ("NbFaultyContours", "FaultyContour", "StripeStatus", "HasResult")


def ring_with_bosses():
    body = BRepPrimAPI_MakeBox(30, 20, 10).Shape()
    body = BRepAlgoAPI_Cut(body, BRepPrimAPI_MakeBox(gp_Pnt(2, 2, -1), 26, 16, 12).Shape()).Shape()
    r, a, gap = 2.0, 1.0, 0.3  # boss radius, its centre 1mm in from the wall, 0.3mm of wall left to the corner
    cy = 2 + gap + math.sqrt(r * r - a * a)
    for y in (cy, 20 - cy):
        boss = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(2 + a, y, 0), gp_Dir(0, 0, 1)), r, 10).Shape()
        body = BRepAlgoAPI_Fuse(body, boss).Shape()
    unify = ShapeUpgrade_UnifySameDomain(body, True, True, True)
    unify.Build()
    return unify.Shape()


def top_edges(shape, z=10.0):
    out, ex = [], TopExp_Explorer(shape, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge(ex.Current())
        c = BRepAdaptor_Curve(e)
        ends = (c.Value(c.FirstParameter()), c.Value(c.LastParameter()))
        if all(abs(p.Z() - z) < 1e-6 for p in ends) and not any(e.IsSame(o) for o in out):
            out.append(e)
        ex.Next()
    return out


def chamfered(shape, edges, d) -> bool:
    op = BRepFilletAPI_MakeChamfer(shape)
    for e in edges:
        op.Add(d, e)
    op.Build()
    return op.IsDone()


def test_the_chamfer_builder_has_no_faulty_edge_api():
    assert all(hasattr(BRepFilletAPI_MakeFillet, name) for name in FAULT_API)
    present = [name for name in FAULT_API if hasattr(BRepFilletAPI_MakeChamfer, name)]
    assert not present, FIXED.format(occt_version()) + f" (MakeChamfer now has {present})"


def test_a_boss_arc_fails_alone_but_chamfers_with_the_rest():
    body = ring_with_bosses()
    edges = top_edges(body)
    assert len(edges) == 12
    arcs = [e for e in edges if BRepAdaptor_Curve(e).GetType() == GeomAbs_Circle]
    assert len(arcs) == 2
    assert chamfered(body, edges, 0.4) and chamfered(body, edges, 0.47)  # all 12 together
    assert not chamfered(body, edges, 0.5)  # just above: all fail, and nothing says which edge
    # each arc alone, at a size all 12 take together
    alone = [chamfered(body, [arc], d) for arc in arcs for d in (0.2, 0.4)]
    assert not any(alone), FIXED.format(occt_version()) + f" (an arc alone now chamfers: {alone})"
