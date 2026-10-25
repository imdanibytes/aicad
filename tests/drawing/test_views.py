"""M9 Task 1 (spec §1, §2): `kernel.drawing_views.project`, the exact HLR of a shape in its shop frame into the
drawing model: the line kinds, the views' orientation (ISO 5456-2), tangent edges left out, hidden lines on visible
ones dropped, determinism, and the polygonal fallback labelled."""
import pytest
from OCP.BRepAlgoAPI import BRepAlgoAPI_Cut, BRepAlgoAPI_Fuse
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox, BRepPrimAPI_MakeCylinder
from OCP.gp import gp_Ax2, gp_Dir, gp_Pnt
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad.drawing.model import Arc, Seg
from aicad.kernel.drawing_views import APPROXIMATE, VIEWS, project, project_views


def _plate(block=False):
    """100 x 60 x 10 from the origin, a through hole Ø10 at (30, 20); `block`: a 10 x 10 x 10 block on its top at
    the origin corner, so each view's up and right show."""
    shape = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 100, 60, 10).Shape()
    if block:
        shape = BRepAlgoAPI_Fuse(shape, BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 10), 10, 10, 10).Shape()).Shape()
    hole = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(30, 20, -1), gp_Dir(0, 0, 1)), 5, 12 + 10 * block).Shape()
    return BRepAlgoAPI_Cut(shape, hole).Shape()


def view(shape, name, **kw):
    return project(shape, *VIEWS[name], name=name, **kw)


def test_top_of_a_plate_with_a_through_hole():
    v = view(_plate(), "top")
    segs = [p for p in v.prims if isinstance(p, Seg)]
    arcs = [p for p in v.prims if isinstance(p, Arc)]
    assert {p.kind for p in v.prims} == {"visible"}  # the bottom face's edges and the back circle are dropped
    assert len(segs) == 4 and len(arcs) == 1
    assert (arcs[0].c, arcs[0].r, arcs[0].a0, arcs[0].a1) == ((30.0, 20.0), 5.0, 0.0, 360.0)
    assert v.box == (0.0, 0.0, 100.0, 60.0)


def test_front_shows_the_holes_two_hidden_lines():
    v = view(_plate(), "front")
    hidden = sorted((p.a, p.b) for p in v.prims if p.kind == "hidden")
    assert hidden == [((25.0, 0.0), (25.0, 10.0)), ((35.0, 0.0), (35.0, 10.0))]
    assert len([p for p in v.prims if p.kind == "visible"]) == 4
    assert view(_plate(), "front", hidden=False).of_kind("hidden") == []


@pytest.mark.parametrize("name, box, hole", [
    ("front", (0, 0, 100, 20), 30),     # +X right, +Z up
    ("back", (-100, 0, 0, 20), -30),    # -X right
    ("right", (0, 0, 60, 20), 20),      # looking -X: +Y right, +Z up
    ("left", (-60, 0, 0, 20), -20),     # looking +X: -Y right
])
def test_side_views_orientation(name, box, hole):
    v = view(_plate(block=True), name)
    assert v.box == tuple(float(c) for c in box)
    xs = sorted({p.a[0] for p in v.of_kind("hidden") if isinstance(p, Seg) and p.a[0] == p.b[0]})
    assert xs == [hole - 5, hole + 5]


def test_top_and_bottom_orientation():
    top, bottom = view(_plate(block=True), "top"), view(_plate(block=True), "bottom")
    assert top.box == (0.0, 0.0, 100.0, 60.0) and bottom.box == (0.0, -60.0, 100.0, 0.0)  # bottom: -Y up
    [c] = [p for p in top.prims if isinstance(p, Arc) and p.kind == "visible"]
    [d] = [p for p in bottom.prims if isinstance(p, Arc) and p.kind == "visible"]
    assert c.c == (30.0, 20.0) and d.c == (30.0, -20.0)


def test_a_cylinders_front_has_its_outline():
    # its seam toward the viewer, which HLR leaves out (a seam on the silhouette comes out as a sharp edge there)
    cyl = BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1), gp_Dir(0, -1, 0)), 10, 20).Shape()
    v = view(cyl, "front")
    outline = sorted((p.a, p.b) for p in v.of_kind("outline"))
    assert outline == [((-10.0, 0.0), (-10.0, 20.0)), ((10.0, 0.0), (10.0, 20.0))]
    assert v.box == (-10.0, 0.0, 10.0, 20.0)
    assert not [p for p in v.prims if isinstance(p, Seg) and p.a[0] == p.b[0] and abs(p.a[0]) < 9]
    seam_out = view(BRepPrimAPI_MakeCylinder(gp_Ax2(gp_Pnt(0, 0, 0), gp_Dir(0, 0, 1)), 10, 20).Shape(), "front")
    sides = sorted(p.a[0] for p in seam_out.of_kind("visible", "outline") if isinstance(p, Seg) and p.a[0] == p.b[0])
    assert sides == [-10.0, 10.0]


def test_tangent_edges_are_left_out():
    box = BRepPrimAPI_MakeBox(gp_Pnt(0, 0, 0), 40, 30, 10).Shape()
    fillet = BRepFilletAPI_MakeFillet(box)
    ex = TopExp_Explorer(box, TopAbs_EDGE)
    while ex.More():
        e = TopoDS.Edge(ex.Current())
        from OCP.BRepAdaptor import BRepAdaptor_Curve

        c = BRepAdaptor_Curve(e)
        d = c.Line().Direction()
        if abs(d.Z()) > 0.99:  # the four vertical edges
            fillet.Add(4.0, e)
        ex.Next()
    v = view(fillet.Shape(), "front")
    xs = sorted({round(p.a[0], 6) for p in v.prims if isinstance(p, Seg) and p.a[0] == p.b[0]})
    assert xs == [0.0, 40.0]  # the outline ends, not the fillets' tangent lines at 4 and 36
    top = view(fillet.Shape(), "top")
    assert len([p for p in top.prims if isinstance(p, Arc)]) == 4


def test_iso_and_determinism():
    a, b = view(_plate(block=True), "iso"), view(_plate(block=True), "iso")
    assert a == b and a.prims and not a.approximate


def test_the_polygonal_fallback_is_labelled():
    v = view(_plate(), "top", exact=False)
    assert v.approximate and APPROXIMATE in v.label
    assert v.box == pytest.approx((0, 0, 100, 60), abs=1e-6)
    views = project_views(_plate(), ("front", "top", "iso"), slow=0.0)  # every exact view is "slow"
    assert [views[n].approximate for n in ("front", "top", "iso")] == [False, True, True]
    assert not any(v.approximate for v in project_views(_plate(), ("front", "top")).values())
