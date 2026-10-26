"""OCCT-140: `BRepFilletAPI_MakeFillet` of a concave edge that ends where a wall rises from it (a vertical concave
corner: a lug's end face meeting a body's side) is done but not a valid solid, or not done.

What: a step's concave edge filleted where it ends on a sharp concave vertical corner. The smallest input: a drag, the
prism of a 40 x 20 rectangle with a 10 x 10 lug out of its -y side in the middle (x 15..25), 10mm deep below z=10, and
a cope, the 40 x 20 rectangle extruded 10mm up from z=10, fused; the one edge where the cope's -y side meets the lug's
top (x 15..25 at y=0, z=10) filleted r1. Each end of that edge is a vertex where the lug's end face (x=15 or 25)
meets the coplanar pieces of the drag's and cope's -y sides. The corner sets it off, not the draft:
square (no draft) and drafted 1.5deg (the drag widening up to z=10, the cope narrowing up from it, as a sand-cast
part's two halves are) fail alike, at r 0.01 to 3, and so does the lug on the +y side.
The input it was found on: a cast vise body (`examples/vise`, an earlier draft): the drag a 240 x 110 rectangle
(x -45..195, y -55..55) with four 34 x 28 lugs flush with its ends (the 12-gon below), convex corners r3, concave
corners sharp, 14mm deep and drafted 1.5deg; the cope the 240 x 110 rectangle, 28mm up, drafted 1.5deg in; the four
edges where the cope's long sides meet the lugs' tops filleted r3 (each from the body's end to a lug's sharp inner
corner).
Expected: a valid solid that adds the fillet's material, 10(1 - pi/4) r^2 = 2.146mm3 for the small one at r1 (as
`ShapeUpgrade_UnifySameDomain` before the fillet gets, square), about 2mm3 drafted; the fillet ends on the corner
(a commercial kernel caps or blends it).
Actual: done, but `BRepCheck_Analyzer` finds the result invalid, and its volume grows
by ~62mm3 (29x; 191mm3 at r3, 0.61 at r0.01: in proportion to r, not r^2). Variants:
- square: merging the coplanar side pieces first (`ShapeUpgrade_UnifySameDomain`) mends it (valid, 2.146mm3);
  drafted, there are no coplanar pieces to merge (the drag's and cope's sides lean apart) and it still fails;
- a lug flush with the body's end (one sharp corner on the edge, its other end running off the body): fails or works
  by the edge's orientation (the small drag drafted, its lug at x 0..10: fails on -y, works on +y); in the vise 2 of the
  4 edges (x -45..-11 at y=-55, x 161..195 at y=+55) are invalid alone (+3472mm3 each, for about 62) and the 2 others
  valid; all 4 together are invalid, at r 3, 1 and 0.01;
- the lugs' concave corners rounded r3 too (each edge then ends where the corner's cylinder runs tangent into the
  lug's top): not done on any edge, alone or together;
- no lugs (the drag a plain 240 x 166 rectangle, the vise's workaround): both full-length edges fillet, valid.

Pure OCP, no aicad import.
"""
import math
from importlib.metadata import PackageNotFoundError, version

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepAlgoAPI import BRepAlgoAPI_Fuse
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeFace, BRepBuilderAPI_MakePolygon
from OCP.BRepCheck import BRepCheck_Analyzer
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet, BRepFilletAPI_MakeFillet2d
from OCP.BRepGProp import BRepGProp
from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle
from OCP.BRepPrimAPI import BRepPrimAPI_MakePrism
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.GeomAbs import GeomAbs_Plane
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Vec
from OCP.GProp import GProp_GProps
from OCP.ShapeUpgrade import ShapeUpgrade_UnifySameDomain
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_VERTEX
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS

ENTRY = "OCCT-140"
GUARD = ("kernel/ops.py `_shape_or_raise` (refuses the invalid result) and kernel/edge_retry.py (names the edges); "
         "the workaround in examples/vise/parts/vise.py (the base flange runs the full length)")
DRAFT = math.radians(1.5)
SMALL = [(0, 0), (15, 0), (15, -10), (25, -10), (25, 0), (40, 0), (40, 20), (0, 20)]  # the lug: x 15..25, y -10..0
VISE = [(-45, -83), (-11, -83), (-11, -55), (161, -55), (161, -83), (195, -83), (195, 83), (161, 83), (161, 55),
        (-11, 55), (-11, 83), (-45, 83)]  # the drag's outline at the parting line (z 14)
VISE_CONCAVE = {(-11, -55), (161, -55), (161, 55), (-11, 55)}


def occt_version() -> str:
    try:
        return f"cadquery-ocp {version('cadquery-ocp')}"
    except PackageNotFoundError:
        return "unknown"


def _faces(shape):
    ex = TopExp_Explorer(shape, TopAbs_FACE)
    while ex.More():
        yield TopoDS.Face(ex.Current())
        ex.Next()


def _horizontal(face) -> bool:
    s = BRepAdaptor_Surface(face)
    return s.GetType() == GeomAbs_Plane and abs(abs(s.Plane().Axis().Direction().Z()) - 1) < 1e-9


def _outline(points, z: float, radii: dict | None = None):
    """A planar face through (x, y) points at height z, the corners in `radii` rounded."""
    poly = BRepBuilderAPI_MakePolygon()
    for x, y in points:
        poly.Add(gp_Pnt(x, y, z))
    poly.Close()
    face = BRepBuilderAPI_MakeFace(poly.Wire()).Face()
    if not radii:
        return face
    rounded = BRepFilletAPI_MakeFillet2d(face)
    ex, done = TopExp_Explorer(face, TopAbs_VERTEX), set()
    while ex.More():
        p = BRep_Tool.Pnt_s(TopoDS.Vertex(ex.Current()))
        key = (round(p.X()), round(p.Y()))
        if key in radii and key not in done:
            done.add(key)
            rounded.AddFillet(TopoDS.Vertex(ex.Current()), radii[key])
        ex.Next()
    rounded.Build()
    assert rounded.IsDone()
    return TopoDS.Face(rounded.Shape())


def _block(face, z: float, h: float, *, down: bool, draft: bool):
    """`face` (at height z) extruded h down or up, its sides drafted so the block is widest at z."""
    prism = BRepPrimAPI_MakePrism(face, gp_Vec(0, 0, -h if down else h)).Shape()
    if not draft:
        return prism
    op = BRepOffsetAPI_DraftAngle(prism)
    for f in _faces(prism):
        if not _horizontal(f):
            op.Add(f, gp_Dir(0, 0, 1), -DRAFT if down else DRAFT, gp_Pln(gp_Pnt(0, 0, z), gp_Dir(0, 0, 1)))
            assert op.AddDone()
    op.Build()
    assert op.IsDone()
    return op.Shape()


def _body(drag_points, cope_box, z: float, drag_h: float, cope_h: float, *, draft: bool, radii=None, unify=False):
    x0, x1, y0, y1 = cope_box
    drag = _block(_outline(drag_points, z, radii), z, drag_h, down=True, draft=draft)
    cope = _block(_outline([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z), z, cope_h, down=False, draft=draft)
    body = BRepAlgoAPI_Fuse(drag, cope).Shape()
    if unify:
        merge = ShapeUpgrade_UnifySameDomain(body, True, True, False)
        merge.Build()
        body = merge.Shape()
    assert BRepCheck_Analyzer(body).IsValid()
    return body


def _parting_edges(body, z: float, ys) -> list:
    """The edges at height z along y in `ys` with a horizontal face (a lug's top) on one side, by their start x."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(body, TopAbs_EDGE, TopAbs_FACE, ancestors)
    out = []
    for i in range(1, ancestors.Extent() + 1):
        edge = TopoDS.Edge(ancestors.FindKey(i))
        c = BRepAdaptor_Curve(edge)
        ends = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
        if (all(abs(p.Z() - z) < 1e-6 for p in ends) and any(all(abs(p.Y() - y) < 1e-6 for p in ends) for y in ys)
                and any(_horizontal(TopoDS.Face(f)) for f in ancestors.FindFromIndex(i))):
            out.append(((round(ends[0].X(), 3), round(ends[0].Y(), 3), round(ends[1].X(), 3)), edge))
    return [edge for _, edge in sorted(out, key=lambda item: item[0])]


def _volume(shape) -> float:
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return props.Mass()


def _fillet(body, edges, r: float):
    """(done, valid, volume added) of filleting `edges` r."""
    op = BRepFilletAPI_MakeFillet(body)
    for edge in edges:
        op.Add(r, edge)
    op.Build()  # a failure here is not done; never ask StripeStatus (OCCT-002)
    if not op.IsDone():
        return False, None, None
    return True, BRepCheck_Analyzer(op.Shape()).IsValid(), _volume(op.Shape()) - _volume(body)


def _small(*, draft: bool, unify: bool = False):
    body = _body(SMALL, (0, 40, 0, 20), 10, 10, 10, draft=draft, unify=unify)
    edges = _parting_edges(body, 10, [0])
    assert len(edges) == 1
    return body, edges


def _vise(*, rounded_ears: bool = False):
    radii = {p: 3 for p in VISE if rounded_ears or p not in VISE_CONCAVE}
    body = _body(VISE, (-45, 195, -55, 55), 14, 14, 28, draft=True, radii=radii)
    edges = _parting_edges(body, 14, [-55, 55])
    assert len(edges) == 4
    return body, edges


def _fixed(what: str) -> str:
    return (f"{ENTRY} appears fixed in this OCCT version ({occt_version()}): {what}; re-check the catalog entry and "
            f"{GUARD}")


def test_a_fillet_ending_on_a_sharp_concave_corner_is_not_a_valid_solid():
    expected = 10 * (1 - math.pi / 4)  # r1 along the 10mm lug, square
    for draft in (False, True):
        body, edges = _small(draft=draft)
        for r in (1.0, 0.01):
            done, valid, added = _fillet(body, edges, r)
            assert done and not valid, _fixed(f"the lug's fillet (draft={draft}, r{r}) is a valid solid")
            assert added > 10 * expected * r * r  # ~62mm3 at r1, 0.61 at r0.01: it grows as r, not r^2


def test_merging_coplanar_sides_mends_the_square_lug_only():
    body, edges = _small(draft=False, unify=True)
    done, valid, added = _fillet(body, edges, 1.0)
    assert done and valid and abs(added - 10 * (1 - math.pi / 4)) < 1e-3
    body, edges = _small(draft=True, unify=True)
    done, valid, _ = _fillet(body, edges, 1.0)
    assert done and not valid, _fixed("the drafted lug's fillet is a valid solid")


def test_the_vise_parting_fillet_fails_on_two_of_its_four_edges():
    body, edges = _vise()
    done, valid, added = _fillet(body, edges, 3.0)
    assert done and not valid, _fixed("the vise's parting fillet (4 edges, r3) is a valid solid")
    alone = [_fillet(body, [edge], 3.0) for edge in edges]
    assert [a[1] for a in alone].count(False) == 2, _fixed(f"the edges alone read {alone}")
    assert all(a[0] for a in alone)
    good = [a[2] for a in alone if a[1]]
    assert all(50 < g < 66 for g in good)  # 34(1 - pi/4)9 = 65.7 less the drafted ends
    assert all(a[2] > 1000 for a in alone if not a[1])


def test_with_the_ears_concave_corners_rounded_no_edge_is_done():
    body, edges = _vise(rounded_ears=True)
    assert not _fillet(body, edges, 3.0)[0], _fixed("the vise's parting fillet with rounded ear corners is done")
    assert not any(_fillet(body, [edge], 3.0)[0] for edge in edges), _fixed("an edge alone is done")
