"""Fillets that heal: a constant-radius G1
`Fillet` OCCT fails on is not given up whole. Its edges are grouped into OCCT's contours (chains of tangent edges);
each contour that rounds is rounded by OCCT, and each inside (concave) edge of a contour that does not is rolled by
aicad: the material a ball of the radius leaves behind when it rolls along the edge on its two faces' surfaces as
extended past where they end, trimmed where the faces' outside (convex) neighbours end them, so it rolls over a
sliver or a step instead of failing on it (#78, #56.1, #65.3, #47.1). An edge neither can round is left sharp and
named, and the feature still builds; only a fillet that rounds nothing fails, with the edge report it always had.

How a roll is made, at concave edge e between faces A and B (`roll`):
1. A box around e (the whole circle or ellipse e lies on, so a box face never cuts the blend's run obliquely), 3r
   out, is split by A's and B's surfaces extended across it (planes, cylinders, cones, spheres, tori); the piece
   holding a point just off e into the free space between A and B is the free wedge.
2. OCCT rounds the wedge's own edge along e, the edge of a two-faced block with nothing near it: the wedge less that
   is the corner a ball of r leaves, all along the surfaces' crossing.
   Where a face beside e is freeform, whose surface has no "extended across the box", the same corner is marched
   (`kernel.marched`).
3. It is trimmed by each outside neighbour C of A or B near e (C meets A or B at a convex edge): kept on C's
   material side, so the blend stops where the body under it ends (a step 0.4mm short of a flange's top keeps the
   blend 0.4mm short of it, over its sliver). Where e meets another edge rolled with it, at a mitre plane: the two
   blends meet there.
4. All the blends join the body in one fuse (`ops.fuse`: coplanar faces merged), each blend face tagged as OCCT's
   own fillet face is (`<feature>.faces`, `<feature>.face[A, B]`), each other face of a blend as the face whose
   surface it lies on. A marched blend is pasted on instead (`kernel.paste`).
   A blend whose box or mitre faces come out on the body's skin (it leaked past where it
   should end) is dropped and its edge left sharp.

Only concave edges roll: a convex blend takes material away and could cut through what it does not reach; so does a
G2 or variable-radius fillet, which keeps failing whole (carry-overs in the spec's Outcome)."""
import math
from collections.abc import Hashable
from dataclasses import dataclass

from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepBuilderAPI import (
    BRepBuilderAPI_MakeEdge,
    BRepBuilderAPI_MakeFace,
    BRepBuilderAPI_MakeVertex,
)
from OCP.BRepClass import BRepClass_FaceClassifier
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepPrimAPI import BRepPrimAPI_MakeBox
from OCP.BRepTools import BRepTools
from OCP.collections import (
    IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap,
)
from OCP.GeomAbs import (
    GeomAbs_Circle,
    GeomAbs_Cone,
    GeomAbs_Cylinder,
    GeomAbs_Ellipse,
    GeomAbs_Plane,
    GeomAbs_Sphere,
    GeomAbs_Torus,
)
from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
from OCP.gp import gp_Dir, gp_Pln, gp_Pnt, gp_Pnt2d, gp_Vec
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_IN, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS

from aicad.core.vec import Vec, add, cross, dot, norm, scale, sub
from aicad.kernel.common import distance
from aicad.kernel.faces import (
    FaceKey,
    bounds,
    edges_of,
    faces_of,
    inner_point_of_face,
    is_valid,
    solids_of, sound_solid,

)
from aicad.kernel.history import shapes_of
from aicad.kernel.marched import marched
from aicad.kernel.nondestructive import BooleanFailed, nd_cut, nd_fuse, nd_split
from aicad.kernel import ops  # the module, read at call time: ops imports blend_ops, which imports this
from aicad.kernel.paste import pasted
from aicad.kernel.tagged import KernelOpError, TaggedShape
from aicad.refs.tags import Tag, TagTable, between

MARGIN = 3.0  # the wedge's box, in radii past the edge's curve
REACH = 1.5  # a neighbour trims a blend when it comes within this many radii of the edge
TOL = 1e-6
LEAK = "heal-leak"  # the role marking a blend's box and mitre faces, which must end up inside the body





def _v(p) -> Vec:
    return (p.X(), p.Y(), p.Z())


def _unit(a: Vec) -> Vec | None:
    n = norm(a)
    return None if n < 1e-12 else scale(a, 1 / n)


# --- geometry ------------------------------------------------------------------------------------------------------


def _normal(face, point: Vec) -> tuple[Vec, Vec] | None:
    """`face`'s outward normal at the point of its surface nearest `point`, and that point."""
    proj = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face))
    if proj.NbPoints() == 0:
        return None
    u, v = proj.LowerDistanceParameters()
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face, False), u, v, 1, 1e-6)
    if not props.IsNormalDefined():
        return None
    n = _v(props.Normal())
    return (scale(n, -1) if face.Orientation() == TopAbs_REVERSED else n), _v(proj.NearestPoint())


def _frame(edge, t: float = 0.5) -> tuple[Vec, Vec | None]:
    """The point at fraction `t` of `edge`'s parameter and its unit tangent there."""
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.FirstParameter(), curve.LastParameter()
    p, d = gp_Pnt(), gp_Vec()
    curve.D1(a + (b - a) * t, p, d)
    return _v(p), _unit(_v(d))


def _into(face, p: Vec, t: Vec) -> Vec | None:
    """The unit direction in `face` at `p` (on one of its edges, tangent `t`), across the edge, into the face."""
    found = _normal(face, p)
    if found is None:
        return None
    d = _unit(cross(found[0], t))
    if d is None:
        return None
    surface = BRep_Tool.Surface_s(face)
    for step in (1e-3, 1e-2):
        for sign in (1, -1):
            proj = GeomAPI_ProjectPointOnSurf(gp_Pnt(*add(p, scale(d, sign * step))), surface)
            if proj.NbPoints() == 0:
                continue
            u, v = proj.LowerDistanceParameters()
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
                return scale(d, sign)
    return None


def concave(face_a, face_b, edge) -> bool | None:
    """Whether `edge` between `face_a` and `face_b` is an inside corner (the free space between the faces is less
    than a half space); None where it cannot be read (a tangent or degenerate edge)."""
    p, t = _frame(edge)
    if t is None:
        return None
    found, d_b = _normal(face_a, p), _into(face_b, p, t)
    if found is None or d_b is None:
        return None
    s = dot(found[0], d_b)
    return None if abs(s) < 1e-6 else s > 0


def _box(shape, margin: float):
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    lo, hi = (x0 - margin, y0 - margin, z0 - margin), (x1 + margin, y1 + margin, z1 + margin)
    corners = [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    return BRepPrimAPI_MakeBox(gp_Pnt(*lo), gp_Pnt(*hi)).Shape(), corners


def _whole_curve(edge):
    """`edge`, or the whole circle or ellipse it lies on."""
    curve = BRepAdaptor_Curve(edge)
    if curve.GetType() == GeomAbs_Circle:
        return BRepBuilderAPI_MakeEdge(curve.Circle()).Edge()
    if curve.GetType() == GeomAbs_Ellipse:
        return BRepBuilderAPI_MakeEdge(curve.Ellipse()).Edge()
    return edge


def extended(face, corners: list[Vec]):
    """A face on `face`'s surface reaching past the box with `corners`, or None for a surface that is not a plane,
    cylinder, cone, sphere or torus."""
    surface = BRepAdaptor_Surface(face, False)
    kind = surface.GetType()
    if kind == GeomAbs_Plane:
        plane = surface.Plane()
        o = _v(plane.Location())
        xd, yd = _v(plane.XAxis().Direction()), _v(plane.YAxis().Direction())
        us = [dot(sub(q, o), xd) for q in corners]
        vs = [dot(sub(q, o), yd) for q in corners]
        made = BRepBuilderAPI_MakeFace(plane, min(us) - 1, max(us) + 1, min(vs) - 1, max(vs) + 1)
    elif kind in (GeomAbs_Cylinder, GeomAbs_Cone):
        axis = surface.Cylinder().Axis() if kind == GeomAbs_Cylinder else surface.Cone().Axis()
        o, z = _v(axis.Location()), _v(axis.Direction())
        ts = [dot(sub(q, o), z) for q in corners]
        lo, hi = min(ts) - 1, max(ts) + 1
        if kind == GeomAbs_Cone:  # the cone's v runs along its generator, on the face's side of the apex alone
            semi, radius = surface.Cone().SemiAngle(), surface.Cone().RefRadius()
            apex = -radius / math.sin(semi)
            lo, hi = lo / math.cos(semi), hi / math.cos(semi)
            _, _, v0, v1 = BRepTools.UVBounds_s(face)
            lo, hi = (max(lo, apex), hi) if v0 + v1 > 2 * apex else (lo, min(hi, apex))
        made = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(face), 0, 2 * math.pi, lo, hi, 1e-7)
    elif kind in (GeomAbs_Sphere, GeomAbs_Torus):
        made = BRepBuilderAPI_MakeFace(BRep_Tool.Surface_s(face), 1e-7)
    else:
        return None
    return made.Face() if made.IsDone() else None


def _split(solid, tools: list) -> list:
    """The solids `solid` splits into along the faces `tools`."""
    try:
        return solids_of(nd_split(solid, *tools).Shape())
    except BooleanFailed:
        return []


def _inside(solid, p: Vec) -> bool:
    return BRepClass3d_SolidClassifier(solid, gp_Pnt(*p), 1e-7).State() == TopAbs_IN


def _cut_off(solid, tool, outward) -> list | None:
    """The pieces of `solid` split by face `tool`, less those on its outer side: a piece whose face on `tool` looks
    back against `outward(point)`. A piece the split leaves away from `tool` stays. None if it will not split."""
    kept, pieces = [], _split(solid, [tool])
    for piece in pieces:
        points = [(f, q) for f in faces_of(piece) if (q := inner_point_of_face(f)) is not None]
        looks = [(_normal(f, q), outward(q)) for f, q in points
                 if distance(BRepBuilderAPI_MakeVertex(gp_Pnt(*q)).Vertex(), tool) < 1e-5]
        if all(mine is None or out is None or dot(mine[0], out) > 0 for mine, out in looks):
            kept.append(piece)
    return kept if pieces else None


def _near(edges: list, run: list, r: float) -> list[Vec]:
    """The corners of a box, `MARGIN` radii out, round what `edges` have within reach of an edge of `run`."""
    points = []
    for g in edges:
        curve = BRepAdaptor_Curve(g)
        t0, t1 = curve.FirstParameter(), curve.LastParameter()
        points += [_v(curve.Value(t0 + (t1 - t0) * i / 64)) for i in range(65)]
    close = [p for p in points if min(distance(BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex(), e) for e in run)
             <= (REACH + 1) * r]
    close = close or points
    lo = [min(p[k] for p in close) - MARGIN * r for k in range(3)]
    hi = [max(p[k] for p in close) + MARGIN * r for k in range(3)]
    return [(x, y, z) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]


def _fused(solids: list):
    if not solids:
        return None
    out = solids[0]
    for solid in solids[1:]:
        try:
            out = nd_fuse(out, solid).Shape()
        except BooleanFailed:
            return None
    return out


def _end_dir(edge, vertex) -> Vec | None:
    """`edge`'s unit tangent at its end `vertex`, pointing out past that end."""
    curve = BRepAdaptor_Curve(edge)
    a, b = curve.FirstParameter(), curve.LastParameter()
    at = _v(BRep_Tool.Pnt_s(vertex))
    start = math.dist(at, _v(curve.Value(a))) <= math.dist(at, _v(curve.Value(b)))
    p, d = gp_Pnt(), gp_Vec()
    curve.D1(a if start else b, p, d)
    t = _unit(_v(d))
    return None if t is None else (scale(t, -1) if start else t)


@dataclass
class Rolled:
    """One rolled edge's blend: the solid, the faces it was rolled on and its plane faces that must be buried."""

    solid: object
    faces: tuple  # (A, B)
    blend: object  # the wedge's rounded face, a shape: a blend face lies on it
    trims: tuple = ()  # the outside neighbours it was trimmed by
    freeform: bool = False  # marched along a freeform face: it joins the body by `paste`, never a union


def roll(shape, edge, r: float, rolled_with: list) -> tuple[Rolled | None, str]:
    """The blend a ball of radius `r` leaves at concave `edge` of `shape` (see the module docstring), or None and
    why not. `rolled_with`: the other edges rolled in the same fillet, which meet this one at mitre planes."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    if not ancestors.Contains(edge):
        return None, "the edge is not on the body"
    faces = [TopoDS.Face(f) for f in shapes_of(ancestors.FindFromKey(edge))]
    if len(faces) != 2:
        return None, "the edge does not join two faces"
    a, b = faces
    p, t = _frame(edge)
    if t is None:
        return None, "the edge has no direction"
    d_a, d_b = _into(a, p, t), _into(b, p, t)
    if d_a is None or d_b is None:
        return None, "its faces' directions across it cannot be read"
    if not concave(a, b, edge):
        return None, "it is an outside (convex) corner, which aicad does not roll"
    box, corners = _box(_whole_curve(edge), MARGIN * r)
    ext_a, ext_b = extended(a, corners), extended(b, corners)
    if ext_a is None or ext_b is None:
        made, why = marched(edge, a, b, r, REACH * r)
        if made is None:
            return None, why
        return _ended(shape, ancestors, edge, (a, b), r, rolled_with, made.solid, made.blend, freeform=True)
    probe = add(p, scale(_unit(add(d_a, d_b)), 0.2 * r))
    wedges = [w for w in _split(box, [ext_a, ext_b]) if _inside(w, probe)]
    if len(wedges) != 1:
        return None, "its faces' surfaces do not close a wedge round it"
    wedge = wedges[0]
    point = BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex()
    run = next((e for e in edges_of(wedge) if distance(point, e) < 1e-4), None)
    if run is None:
        return None, "its faces' surfaces do not cross along it"
    op = BRepFilletAPI_MakeFillet(wedge)
    op.Add(r, run)
    try:
        op.Build()
        if not op.IsDone():
            return None, "a ball of the radius does not fit between its faces' surfaces"
        rounded = op.Shape()
        blend = next((f for f in shapes_of(op.Generated(run)) if f.ShapeType() == TopAbs_FACE), None)
        solid = nd_cut(wedge, rounded).Shape()
    except BooleanFailed:
        return None, "the blend could not be cut from its wedge"
    except Exception:  # an OCCT exception from the wedge's own fillet or cut
        return None, "the blend could not be built"
    if blend is None:
        return None, "the blend could not be built"
    return _ended(shape, ancestors, edge, (a, b), r, rolled_with, solid, blend)


def _ended(shape, ancestors, edge, pair, r: float, rolled_with: list, solid, blend,
           freeform: bool = False) -> tuple[Rolled | None, str]:
    """`solid`, the blend along `edge` between the faces `pair`, trimmed where the faces' outside neighbours end it
    and at the mitres with the other edges `rolled_with` it. A `freeform` one is pasted on, so it also stops at the
    inside neighbours it runs up against, where a union would bury it."""
    a, b = pair
    trims = []
    # the edges rolled along the same two faces are trimmed alike, so their blends meet flush at their mitres
    alike = [edge] + [o for o in rolled_with if not o.IsSame(edge) and ancestors.Contains(o)
                      and {FaceKey(TopoDS.Face(f)) for f in shapes_of(ancestors.FindFromKey(o))} == {FaceKey(a), FaceKey(b)}]
    for c, met, outside in _neighbours(shape, ancestors, alike, (a, b), r):
        ext = extended(c, _near(met, alike, r)) if outside or freeform else None
        if ext is None:
            continue
        trims.append(c)

        def outward(q: Vec, c=c, way=1 if outside else -1) -> Vec | None:
            found = _normal(c, q)
            return None if found is None else scale(found[0], way)
        kept = _cut_off(solid, ext, outward)
        if not kept:
            return None, "the faces round it end before the blend can start"
        solid = _fused(kept)
        if solid is None:
            return None, "the blend could not be trimmed"
    for other in rolled_with:
        if other.IsSame(edge):
            continue
        solid = _mitre(solid, edge, other, r)
        if solid is None:
            return None, "the blend could not be mitred to its neighbour's"
    if not solids_of(solid):
        return None, "the blend is trimmed away"
    return Rolled(solid, (a, b), blend, tuple(trims), freeform), ""


def _neighbours(shape, ancestors, run: list, pair, r: float) -> list:
    """The faces meeting `pair`'s faces within `REACH` radii of an edge of `run` (not `pair`): (the face, the edges
    they meet at, whether at a convex edge), a face that meets them both ways taken as outside."""
    out: list = []
    for face in pair:
        for g in edges_of(face):
            if any(g.IsSame(e) for e in run) or not ancestors.Contains(g):
                continue
            if min(distance(g, e) for e in run) > REACH * r:
                continue
            for c in (TopoDS.Face(f) for f in shapes_of(ancestors.FindFromKey(g))):
                if any(c.IsSame(x) for x in pair) or (inside := concave(face, c, g)) is None:
                    continue
                seen = next((n for n in out if n[0].IsSame(c)), None)
                if seen is None:
                    out.append([c, [g], not inside])
                elif seen[2] == (not inside):
                    seen[1].append(g)
                elif not inside:
                    seen[1:] = [[g], True]
    return out


def _mitre(solid, edge, other, r: float):
    """`solid` (`edge`'s blend) trimmed at the mitre plane through the vertex `edge` shares with `other`, if any."""
    for vertex in (TopExp.FirstVertex_s(edge), TopExp.LastVertex_s(edge)):
        if not any(w.IsSame(vertex) for w in (TopExp.FirstVertex_s(other), TopExp.LastVertex_s(other))):
            continue
        out, back = _end_dir(edge, vertex), _end_dir(other, vertex)
        if out is None or back is None:
            continue
        n = _unit(sub(out, back))
        if n is None:
            continue
        at = _v(BRep_Tool.Pnt_s(vertex))
        wide = MARGIN * r / max(0.05, abs(dot(n, out)))  # a mitre at a sharp angle runs long
        plane = BRepBuilderAPI_MakeFace(gp_Pln(gp_Pnt(*at), gp_Dir(*n)), -wide, wide, -wide, wide).Face()
        kept = _cut_off(solid, plane, lambda q, n=n: n)
        if not kept:
            return None
        solid = _fused(kept)
        if solid is None:
            return None
    return solid


# --- the tags and the heal ----------------------------------------------------------------------------------------


def _blend_table(solid, group: list, table: TagTable, feature: Hashable, index: int) -> TagTable:
    """Tags for the faces of `solid`, the blends of `group` (Rolls) joined: a face on a blend's rounded surface as
    the fillet's own (`faces`, `face[A, B]`), one on A's, B's or a trimming face's surface as that face (by its
    tags in `table`), any other (a box's or a mitre's) `Tag(feature, LEAK, index=index)`."""
    rounded, owners = [], []
    for made in group:
        a, b = made.faces
        tags_a, tags_b = table.faces.get(FaceKey(a), frozenset()), table.faces.get(FaceKey(b), frozenset())
        sources = {between(x, y) for x in tags_a for y in tags_b}
        rounded.append((made.blend, frozenset({Tag(feature, "faces")} | {Tag(feature, "face", s) for s in sources})))
        owners += [(face, table.faces.get(FaceKey(face), frozenset())) for face in (a, b, *made.trims)]
    leak = frozenset({Tag(feature, LEAK, index=index)})
    faces: dict = {}
    for face in faces_of(solid):
        q = inner_point_of_face(face)
        if q is None:
            faces[FaceKey(face)] = leak
            continue
        vertex = BRepBuilderAPI_MakeVertex(gp_Pnt(*q)).Vertex()
        tags = next((tags for blend, tags in rounded if distance(vertex, blend) < 1e-5), None)
        if tags is None:
            tags = next((tags for f, tags in owners if _on_surface(f, q)), None)
        faces[FaceKey(face)] = leak if tags is None else tags
    return TagTable(faces)


def _on_surface(face, q: Vec) -> bool:
    proj = GeomAPI_ProjectPointOnSurf(gp_Pnt(*q), BRep_Tool.Surface_s(face))
    return proj.NbPoints() > 0 and proj.LowerDistance() < 1e-5


@dataclass
class Healed:
    """What `heal` made: the body, the edges OCCT rounded, the edges aicad rolled, and those left sharp with why
    (edges of the body the fillet was given)."""

    body: TaggedShape
    rounded: list
    rolled: list
    sharp: list  # (edge, why)
    works: float | None = None  # the largest radius OCCT rounds the sharp edges with, on their own (0.01mm grid)


def contours(shape, edges: list, r: float) -> list[list]:
    """`edges` grouped as OCCT rounds them: each contour, a chain of tangent edges, with every edge of it (OCCT adds
    the edges a given edge runs on into tangentially); one list per edge OCCT will not take."""
    op = BRepFilletAPI_MakeFillet(shape)
    lone: list = []
    for edge in edges:
        if op.Contour(edge) != 0:
            continue
        try:
            op.Add(r, edge)
        except Exception:
            lone.append([edge])
            continue
        if op.Contour(edge) == 0:
            lone.append([edge])
    chains = [[TopoDS.Edge(op.Edge(ic, j)) for j in range(1, op.NbEdges(ic) + 1)]
              for ic in range(1, op.NbContours() + 1)]
    return chains + lone


def _rounds(shape, edges: list, r: float) -> bool:
    op = BRepFilletAPI_MakeFillet(shape)
    try:
        for edge in edges:
            op.Add(r, edge)
        op.Build()
        return op.IsDone() and is_valid(op.Shape())
    except Exception:
        return False


def _largest(shape, edges: list, r: float, tries: int = 8, grid: float = 0.01) -> float | None:
    """The largest radius under `r`, on a `grid`, that OCCT rounds `edges` of `shape` with, by bisection in at most
    `tries` builds (as `edge_retry` finds it for a failure); None for no edges or none found."""
    if not edges:
        return None
    lo, hi, best = 0.0, r, None
    for _ in range(tries):
        mid = round(math.floor((lo + hi) / 2 / grid + 1e-9) * grid, 6)
        if mid <= lo + 1e-9:
            break
        if _rounds(shape, edges, mid):
            lo = best = mid
        else:
            hi = mid
    return best


def images(edge, shape) -> list:
    """The edges of `shape` lying along `edge` (it, or what is left of it after other edges were rounded)."""
    samples = []
    for t in (0.1, 0.3, 0.5, 0.7, 0.9):
        p, _ = _frame(edge, t)
        samples.append(BRepBuilderAPI_MakeVertex(gp_Pnt(*p)).Vertex())
    x0, y0, z0, x1, y1, z1 = bounds(edge)
    found = []
    for e in edges_of(shape):
        ex0, ey0, ez0, ex1, ey1, ez1 = bounds(e)
        if ex0 > x1 + 1e-4 or ey0 > y1 + 1e-4 or ez0 > z1 + 1e-4 or ex1 < x0 - 1e-4 or ey1 < y0 - 1e-4 or ez1 < z0 - 1e-4:
            continue
        hits = [s for s in samples if distance(s, e) < 1e-5]
        if not hits:
            continue
        mid = BRepBuilderAPI_MakeVertex(gp_Pnt(*_frame(e)[0])).Vertex()
        if distance(mid, edge) < 1e-5:
            found.append(e)
    return found


def heal(target: TaggedShape, edges: list, r: float, feature: Hashable, round_edges) -> Healed | None:
    """Round what OCCT rounds and roll the rest (see the module docstring); `round_edges(body, edges)` is the
    fillet's own build of OCCT's part (`blend_ops.fillet`, tags and all). None when nothing could be rounded."""

    chains = contours(target.shape, edges, r)
    good = [c for c in chains if _rounds(target.shape, c, r)]
    alone = list(good)  # each rounds on its own
    while good and not _rounds(target.shape, [e for c in good for e in c], r):
        good.pop()  # the last that fails together with the others: rolled with the rest instead
    rounded = [e for c in good for e in c]
    given = {_key(e) for e in edges}
    # only the edges the fillet was given roll: OCCT's contour also runs on into edges tangent to them (where a
    # root meets an earlier round), which are no corner of the fillet's to blend
    failing = [e for c in chains if not any(c is g for g in good) for e in c if _key(e) in given]
    body = target if not rounded else round_edges(target, rounded)
    if body is None:
        return None
    pieces = [(e, image) for e in failing for image in images(e, body.shape)]
    rolled_with = [image for _, image in pieces]
    rolls: list = []
    sharp: dict = {}
    for e, image in pieces:
        made, why = roll(body.shape, image, r, rolled_with)
        if made is None:
            sharp.setdefault(_key(e), (e, why))
        else:
            rolls.append((e, made, image))
    for e in failing:
        if not any(x is e for x, _ in pieces):
            sharp.setdefault(_key(e), (e, "the edges rounded beside it took it"))
    body, dropped = _join(body, rolls, feature)
    for e in dropped:
        sharp.setdefault(_key(e), (e, "its blend would not join the body (OCCT's fuse failed or it ran out past the "
                                      "faces round it)"))
    rolls = [item for item in rolls if not any(item[0] is d for d in dropped)]
    rolled_edges = _unique([e for e, _, _ in rolls])
    rolled_keys = {_key(e) for e in rolled_edges}
    left = [v for k, v in sharp.items() if k not in rolled_keys]
    if not rounded and not rolled_edges:
        return None
    # an edge OCCT rounds alone, left sharp only because it fails beside the others, is no edge to give up on: which
    # of them to keep would be a guess, so the fillet fails whole, with its report (the radius that works on all)
    together = {_key(e) for c in alone if not any(c is g for g in good) for e in c}
    if any(_key(e) in together for e, _ in left):
        return None
    return Healed(body, rounded, rolled_edges, left, _largest(target.shape, [e for e, _ in left], r))


def _groups(rolls: list) -> list[list]:
    """`rolls` ((edge, Rolled), ...) in groups whose rolled edges meet end to end (their blends meet at mitres)."""
    groups: list[list] = []
    for item in rolls:
        ends = {FaceKey(v) for v in (TopExp.FirstVertex_s(item[2]), TopExp.LastVertex_s(item[2]))}
        joined = [g for g in groups if any(FaceKey(v) in ends for other in g
                                           for v in (TopExp.FirstVertex_s(other[2]), TopExp.LastVertex_s(other[2])))]
        merged = [item] + [x for g in joined for x in g]
        groups = [g for g in groups if not any(g is j for j in joined)] + [merged]
    return groups


def _join(body: TaggedShape, rolls: list, feature: Hashable) -> tuple[TaggedShape, list]:
    """`body` with the blends of `rolls` ((edge, Rolled, image), ...) joined: each group of blends meeting at mitres
    as one tool, in one fuse; if that fails, group by group, keeping those that join. A group lying wholly inside
    the body already (a blend over a sliver another feature covers) joins as nothing. A group fails when OCCT's
    fuse does, or when a box or mitre face of it is left on the skin (it ran out past where it should end). The
    body and the edges whose blends were dropped."""

    def tool(group: list, index: int) -> TaggedShape | None:
        solid = group[0][1].solid
        for _, made, _ in group[1:]:
            solid = nd_fuse(solid, made.solid).Shape()
        return TaggedShape(solid, _blend_table(solid, [m for _, m, _ in group], body.table, feature, index), {})

    def joined(body: TaggedShape, groups: list) -> TaggedShape | None:
        tools = [tool(g, i) for i, g in enumerate(groups)]
        if any(t is None for t in tools):
            return None
        for i, group in reversed(list(enumerate(groups))):
            if any(m.freeform for _, m, _ in group):
                body = pasted(body, tools.pop(i), feature)
                if body is None:
                    return None
                body = ops.merge_faces(body, feature) or body
        if not tools:
            return checked(body)
        one = tools[0] if len(tools) == 1 else ops.compound(tools)  # one tool: no per-tool guard of its own
        try:
            out = ops.fuse(body, one, feature)
        except KernelOpError as err:
            if err.code == "no-effect" and len(tools) == 1:
                return body  # inside the body already
            return None
        return checked(out)

    def checked(out: TaggedShape) -> TaggedShape | None:
        if any(t.feature == feature and t.role == LEAK for tags in out.table.faces.values() for t in tags):
            return None
        if not sound_solid(out.shape):
            return None
        return TaggedShape(out.shape, _without_leaks(out.table, feature), out.frames)

    groups = _groups(rolls)
    whole = joined(body, groups) if groups else body
    if whole is not None:
        return whole, []
    dropped = []
    for group in groups:
        one = joined(body, [group])
        if one is None:
            dropped += [e for e, _, _ in group]
        else:
            body = one
    return body, dropped


def _without_leaks(table: TagTable, feature: Hashable) -> TagTable:
    return TagTable({face: frozenset(t for t in tags if not (t.feature == feature and t.role == LEAK))
                     for face, tags in table.faces.items()}, table.last_change, table.history)


def _key(edge) -> FaceKey:
    return FaceKey(edge)  # any shape's identity: its hash, then IsSame


def _unique(edges: list) -> list:
    seen, out = set(), []
    for e in edges:
        k = _key(e)
        if k not in seen:
            seen.add(k)
            out.append(e)
    return out
