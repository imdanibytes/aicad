"""OCCT-007: thick solid leaves a valid solid with a loose edge.

What: `BRepOffsetAPI_MakeThickSolid::MakeThickSolidByJoin` returns a solid
that `BRepCheck_Analyzer` accepts, but one of its edges has a 3D curve whose
parameter range stops about 0.3mm short of the edge's own vertices (the gap
is covered by an inflated edge/vertex tolerance of about 0.34mm).
Input: a 10mm box fused with a 45-degree revolve of a triangle lying in the
box's bottom face (a cone sector lying with one generator on that face);
the box's back face (y = 10) is removed, wall 0.5mm, join, tolerance 1e-3.
Expected: every edge's curve ends at its vertices (within ~1e-3).
Actual: the line edge along the cone's inner offset, where it meets the
rolled face at the cone's foot, ends ~0.32mm from its vertex.

Pure OCP, no aicad imports.
"""
import math

import OCP
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepOffsetAPI import BRepOffsetAPI_MakeThickSolid
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeRevol
from OCP.collections import List_TopoDS_Shape
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED, TopAbs_SOLID
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS

GUARD = "src/aicad/kernel/ops.py:_require_tight (and kernel/tighten.py:tighten_loose_edges)"


def _all(shape, kind):
    out, ex = [], TopExp_Explorer(shape, kind)
    while ex.More():
        out.append(ex.Current())
        ex.Next()
    return out


def _body():
    """A 10mm box plus a cone sector lying on its bottom face."""
    box = BRepPrimAPI_MakeBox(10, 10, 10).Shape()
    triangle = BRepBuilderAPI_MakePolygon(gp_Pnt(1.5, 5, 0), gp_Pnt(5, 5, 0), gp_Pnt(5, 9, 0), True).Wire()
    profile = BRepBuilderAPI_MakeFace(triangle).Face()
    # about the line through the triangle's apex along -x: the profile turns down into z < 0
    cone = BRepPrimAPI_MakeRevol(profile, gp_Ax1(gp_Pnt(1.5, 5, 0), gp_Dir(-1, 0, 0)), math.radians(45)).Shape()
    (solid,) = _all(BRepAlgoAPI_Fuse(box, cone).Shape(), TopAbs_SOLID)
    return solid


def _back_face(shape):
    """The planar face whose outward normal is +y at y = 10."""
    for f in _all(shape, TopAbs_FACE):
        face = TopoDS.Face(f)
        surface = BRepAdaptor_Surface(face)
        if surface.GetType() != GeomAbs_Plane:
            continue
        n = surface.Plane().Axis().Direction()
        if face.Orientation() == TopAbs_REVERSED:
            n = n.Reversed()
        if n.Y() > 0.999 and abs(surface.Plane().Location().Y() - 10) < 1e-9:
            return face
    raise AssertionError("no back face")


def _worst_curve_end_gap(shape):
    """Largest distance from an edge's vertex to its 3D curve's end."""
    worst = 0.0
    for e in _all(shape, TopAbs_EDGE):
        edge = TopoDS.Edge(e)
        if BRep_Tool.Degenerated_s(edge):
            continue
        curve = BRepAdaptor_Curve(edge)
        first, last = TopExp.FirstVertex_s(edge, False), TopExp.LastVertex_s(edge, False)
        worst = max(worst,
                    BRep_Tool.Pnt_s(first).Distance(curve.Value(curve.FirstParameter())),
                    BRep_Tool.Pnt_s(last).Distance(curve.Value(curve.LastParameter())))
    return worst


def test_occt_007_thick_solid_leaves_a_loose_edge():
    body = _body()
    assert _worst_curve_end_gap(body) < 1e-6  # the input is tight
    removed = List_TopoDS_Shape()
    removed.Append(_back_face(body))
    op = BRepOffsetAPI_MakeThickSolid()
    op.MakeThickSolidByJoin(body, removed, -0.5, 1e-3)
    op.Build()
    assert op.IsDone()
    result = op.Shape()
    assert BRepCheck_Analyzer(result).IsValid()
    gap = _worst_curve_end_gap(result)
    assert gap > 1e-2, (
        f"OCCT-007 appears fixed in this OCCT version ({OCP.__version__}): the worst edge curve ends {gap:.2g}mm "
        f"from its vertex; re-check the guard at {GUARD} and the catalog entry")
