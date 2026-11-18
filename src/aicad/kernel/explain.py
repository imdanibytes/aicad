"""Plain-language causes for kernel failures (spec §5.5).

When an op fails or has no effect, OCCT says nothing useful ("not done").
These heuristics look at the input geometry for the likely reason and
return it as one sentence in the user's terms, naming faces by their most
specific tag and lengths with units; None when they find nothing.

They are best-effort: `cause_of()` runs one and turns any exception inside
it into "no cause", so an explanation can never replace the original error.
"""
import math
from collections.abc import Callable

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Curve2d, BRepAdaptor_Surface
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepBndLib import BRepBndLib
from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Sphere, GeomAbs_Torus
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS

from aicad.kernel.faces import FaceKey, edges_of, faces_of, is_planar, plane_normal
from aicad.kernel.history import shapes_of
from aicad.kernel.sketch import closing_depth
from aicad.refs.tags import Tag, most_specific
from aicad.core.vec import cross as _cross
from aicad.core.vec import dot as _dot
from aicad.core.vec import sub as _sub

_TOL = 1e-6
_SAMPLES = 16  # points per boundary edge when measuring a face's width
_FILLET_ROLES = frozenset({"face", "faces"})  # roles `ops.fillet` gives its faces


def cause_of(explainer: Callable[..., str | None], *args) -> str | None:
    """`explainer(*args)`, or None if it raises: explaining never fails."""
    try:
        return explainer(*args)
    except Exception:
        return None


def mm(x: float) -> str:
    """A length as the user reads it: `3mm`, `2.5mm` (to 0.001mm)."""
    return f"{round(x, 3) + 0.0:g}mm"


def face_name(table, face) -> str | None:
    """The most specific tag on `face`: one naming its sources (a fillet or
    shell face between two faces) over a plain role, then the longest; ties
    broken alphabetically. None for an untagged face."""
    best = most_specific(table.faces.get(FaceKey(face), ()))
    return None if best is None else str(best)


# --- fillet ------------------------------------------------------------------------------------


def _unit(a):
    n = _dot(a, a) ** 0.5
    return None if n < 1e-12 else (a[0] / n, a[1] / n, a[2] / n)


def _edge_direction(edge):
    """Unit tangent at the middle of `edge`."""
    curve = BRepAdaptor_Curve(edge)
    mid = (curve.FirstParameter() + curve.LastParameter()) / 2
    d = curve.DN(mid, 1)
    return _unit((d.X(), d.Y(), d.Z()))


def _boundary_points(face):
    """Points sampled along every edge bounding `face`."""
    for edge in edges_of(face):
        curve = BRepAdaptor_Curve(edge)
        a, b = curve.FirstParameter(), curve.LastParameter()
        for i in range(_SAMPLES + 1):
            p = curve.Value(a + (b - a) * i / _SAMPLES)
            yield (p.X(), p.Y(), p.Z())


def _width_across(face, edge) -> float | None:
    """How wide planar `face` is in its own plane, perpendicular to `edge`
    (one of its boundary edges): the extent of its boundary along that
    direction."""
    t = _edge_direction(edge)
    if t is None:
        return None
    across = _unit(_cross(plane_normal(face), t))
    if across is None:
        return None
    values = [_dot(p, across) for p in _boundary_points(face)]
    return max(values) - min(values)


def explain_fillet(target, edges, r: float, size: str = "radius") -> str | None:
    """The narrowest planar face next to a filleted (or chamfered) edge that
    `r` does not fit in: `adjacent face base.front is only 3mm wide`, with
    `(<size> must be smaller)` when `r` equals the width (`size` is
    "radius" for a fillet, "distance" for a chamfer). None if every adjacent
    face is wider than `r`."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    worst = None  # (width, face)
    for edge in edges:
        if not ancestors.Contains(edge):
            continue
        for shape in shapes_of(ancestors.FindFromKey(edge)):
            face = TopoDS.Face(shape)
            if not is_planar(face):
                continue
            width = _width_across(face, edge)
            if width is not None and r >= width - _TOL and (worst is None or width < worst[0] - _TOL):
                worst = (width, face)
    if worst is None:
        return None
    width, face = worst
    name = face_name(target.table, face) or "(untagged)"
    text = f"adjacent face {name} is only {mm(width)} wide"
    return text + f" ({size} must be smaller)" if abs(r - width) <= 1e-3 else text


# --- shell -------------------------------------------------------------------------------------


def bounds(shape) -> tuple[float, float, float, float, float, float]:
    """Tight axis-aligned bounds (xmin, ymin, zmin, xmax, ymax, zmax), from
    the exact geometry rather than a tolerance-padded box."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


def _blend_radius(face) -> float | None:
    """The rounding radius of a fillet face: a cylinder's radius, a torus's
    minor radius (a blend along a curved edge) or a sphere's (a corner)."""
    surface = BRepAdaptor_Surface(face)
    kind = surface.GetType()
    if kind == GeomAbs_Cylinder:
        return surface.Cylinder().Radius()
    if kind == GeomAbs_Torus:
        return surface.Torus().MinorRadius()
    if kind == GeomAbs_Sphere:
        return surface.Sphere().Radius()
    return None


def _is_fillet_face(tags) -> bool:
    return any(isinstance(t, Tag) and t.role in _FILLET_ROLES for t in tags)


def _normal_at(face, edge, t: float):
    """The unit outward normal of `face` at parameter `t` of `edge` (on it)."""
    uv = BRepAdaptor_Curve2d(edge, face).Value(t)
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), uv.X(), uv.Y(), 1, 1e-9)
    if not props.IsNormalDefined():
        return None
    n = props.Normal()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return (sign * n.X(), sign * n.Y(), sign * n.Z())


def _tangent_neighbour(target, openings) -> tuple[str, str] | None:
    """An opening and a face it runs into smoothly (tangent along their
    shared edge, as a fillet's face does), by name, or None. The first
    such pair in face order."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    for opening in openings:
        for edge in edges_of(opening):
            if not ancestors.Contains(edge):
                continue
            curve = BRepAdaptor_Curve(edge)
            t = (curve.FirstParameter() + curve.LastParameter()) / 2
            for other in shapes_of(ancestors.FindFromKey(edge)):
                other = TopoDS.Face(other)
                if other.IsSame(opening) or any(other.IsSame(o) for o in openings):
                    continue
                a, b = _normal_at(opening, edge, t), _normal_at(other, edge, t)
                if a is not None and b is not None and _dot(a, b) > 1 - 1e-6:
                    return face_name(target.table, opening), face_name(target.table, other)
    return None


def explain_shell(target, thickness: float, openings=()) -> str | None:
    """Why hollowing `target` by `thickness`, open at the faces `openings`,
    failed: the body is too thin for two walls, an opening runs smoothly
    into its neighbour (OCCT's thick solid cannot open a face tangent to
    the next, at any thickness: the shell corpus's box rounded on every
    edge, M2 decision 2026-10-01), or a fillet on it has a radius no larger
    than the wall (its inner offset would vanish). Then, measured on the
    ops fuzz's bare refusals (spec §5.5, harden-m2 2026-10-01): an opening
    too narrow for the walls beside it (`_narrow_opening`), an opening with
    a corner of more than three faces (`_crowded_corner`), and walls whose
    offsets collide inside thin material (`_colliding_walls`, friction 20).
    None if none holds."""
    x0, y0, z0, x1, y1, z1 = bounds(target.shape)
    extent, axis = min((x1 - x0, "x"), (y1 - y0, "y"), (z1 - z0, "z"))
    if thickness >= extent / 2 - _TOL:
        return (f"the body is only {mm(extent)} thick along {axis}, so walls of {mm(thickness)} "
                "leave no cavity")
    tangent = _tangent_neighbour(target, openings)
    if tangent is not None:
        opening, other = tangent
        return (f"the opening {opening} runs smoothly into {other} (tangent along their edge), and a shell cannot "
                f"open a face that blends into the next: shell first and round the rim after "
                f"(Fillet(r, edges_of=<shell>.rim)), or leave that edge sharp")
    smallest = None  # (radius, name, what)
    for face in faces_of(target.shape):
        tags = target.table.faces.get(FaceKey(face), ())
        if _is_fillet_face(tags):
            what = "fillet"
        elif _is_convex_round(face):
            what = "round face"  # a post or boss thinner than two walls
        else:
            continue
        radius = _blend_radius(face)
        if radius is None or radius > thickness + _TOL:
            continue
        name = face_name(target.table, face)
        if smallest is None or (radius, name) < smallest[:2]:
            smallest = (radius, name, what)
    if smallest is None:
        return _narrow_opening(target, thickness, openings) or _crowded_corner(target, openings) or \
            _colliding_walls(target, thickness, openings)
    radius, name, what = smallest
    after = ", or round that edge after the shell" if what == "fillet" else ""  # its inner corner is then sharp
    return f"the {what} {name} (r={mm(radius)}) is thinner than the wall; use thickness < {mm(radius)}{after}"


# An opening reaching no further than this many walls past the faces
# beside it is "too narrow" (`_narrow_opening`). Every fuzz shell that built
# reached at least 1.65 walls; it names 36 of the 537 fuzz and hunt refusals
# (docs/superpowers/research/2026-10-01-shell-investigation.md).
_NARROW = 1.05

# Points sampled per face (a grid of N x N over its UV bounds, those inside
# it kept) by the shell causes, and how much `_colliding_walls` may look at
# (spec §5.5): a count of the (sampled point, other face) pairs it tests, not
# seconds, so the same body is always searched as far and explained the same
# on a loaded machine as on an idle one (400,000 is about 2s on a 4-CPU box:
# all of a 156-face body with 30 slots, which needs 370,000).
_GRID = 4
_BUDGET = 400_000


def _text(p) -> str:
    return ", ".join(f"{round(c, 6) + 0.0:.3g}" for c in p)


def _inside_points(face, n: int):
    """(point, unit outward normal) at the points of an n x n grid over
    `face`'s UV bounds that lie inside it."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.BRepTools import BRepTools
    from OCP.gp import gp_Pnt2d
    from OCP.TopAbs import TopAbs_IN

    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRepAdaptor_Surface(face)
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    for i in range(n):
        for j in range(n):
            u, v = u0 + (u1 - u0) * (i + 0.5) / n, v0 + (v1 - v0) * (j + 0.5) / n
            if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() != TopAbs_IN:
                continue
            props = BRepLProp_SLProps(surface, u, v, 1, 1e-9)
            if not props.IsNormalDefined():
                continue
            p, nn = props.Value(), props.Normal()
            yield (p.X(), p.Y(), p.Z()), (sign * nn.X(), sign * nn.Y(), sign * nn.Z())


def _distance(point, shape) -> float | None:
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt

    d = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*point)).Vertex(), shape)
    return d.Value() if d.IsDone() and d.NbSolution() > 0 else None


def _is(face, faces) -> bool:
    return any(face.IsSame(f) for f in faces)


def _narrow_opening(target, thickness: float, openings) -> str | None:
    """An opening the walls beside it close off: the thick solid offsets
    each face next to an opening across a convex edge inward and extends it
    to the opening, so the hollow reaches the opening only where a point of
    it lies more than a wall inside every such face. A 45deg chamfer with
    1.5mm legs opened with 1mm walls reaches 0.75mm (OCCT hands the body
    back unhollowed). A planar neighbour is measured to its plane, extended
    (as OCCT extends it); a curved one to the face itself. A neighbour
    across a concave edge bounds nothing and is skipped."""
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    reaches = []  # (reach, opening) for every opening that could be measured
    for opening in openings:
        around = []
        for edge in edges_of(opening):
            if not ancestors.Contains(edge):
                continue
            for other in shapes_of(ancestors.FindFromKey(edge)):
                other = TopoDS.Face(other)
                if _is(other, openings) or _is(other, around):
                    continue
                if is_planar(other) and _signed_depth(other, _centre(opening)) < -_TOL:
                    continue  # across a concave edge: the opening lies outside its plane
                around.append(other)
        if not around:
            continue
        reach = None
        for p, _ in _inside_points(opening, 15):
            depths = [d for d in (_signed_depth(f, p) if is_planar(f) else _distance(p, f) for f in around)
                      if d is not None]
            if depths:
                reach = min(depths) if reach is None else max(reach, min(depths))
        if reach is not None:  # an opening that could not be measured is skipped, not taken as closed
            reaches.append((reach, opening))
    # The rule: the cause fires only when every measured opening is narrow
    # (the hollow can still reach a wider one), and it names the narrowest.
    if not reaches or max(r for r, _ in reaches) > _NARROW * thickness:
        return None
    best, narrowest = min(reaches, key=lambda item: item[0])
    name = face_name(target.table, narrowest) or "(untagged)"
    return (f"the opening {name} is too narrow for walls of {mm(thickness)}: no point of it lies more than "
            f"{mm(best)} inside the faces around it, so their walls close it off: open a wider face, or use a "
            "thinner wall")


def _centre(face):
    from aicad.kernel.faces import centroid

    return centroid(face)


def _signed_depth(plane_face, point) -> float:
    """How far `point` lies behind the plane of `plane_face`, into its
    material (negative outside)."""
    n, c = plane_normal(plane_face), _centre(plane_face)
    return -_dot(_sub(point, c), n)


def _crowded_corner(target, openings) -> str | None:
    """An opening with a vertex where more than three faces meet (two
    chamfers or fillets meeting at its corner): OCCT's thick solid hands
    the body back unhollowed, or fails. Measured: 57 of 369 bare fuzz
    refusals open such a face, and none of 297 shells that built does; two
    chamfers meeting at the top's corner refuse a shell open at the top
    and build one open at the bottom."""
    from OCP.BRep import BRep_Tool
    from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
    from OCP.TopAbs import TopAbs_VERTEX

    from aicad.kernel.faces import vertices_of

    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_VERTEX, TopAbs_FACE, ancestors)
    for opening in openings:
        for vertex in vertices_of(opening):
            if not ancestors.Contains(vertex):
                continue
            around = ShapeMap()
            for face in shapes_of(ancestors.FindFromKey(vertex)):
                around.Add(face)
            if around.Extent() <= 3:
                continue
            others = sorted({face_name(target.table, TopoDS.Face(around.FindKey(i))) or "(untagged)"
                             for i in range(1, around.Extent() + 1)
                             if not TopoDS.Face(around.FindKey(i)).IsSame(opening)})
            p = BRep_Tool.Pnt_s(vertex)
            name = face_name(target.table, opening) or "(untagged)"
            return (f"the opening {name} has a corner near ({_text((p.X(), p.Y(), p.Z()))}) where "
                    f"{around.Extent()} faces meet ({', '.join(others)}), and OCCT's shell fails at a corner where "
                    "more than three faces meet: shell first and add the feature that made that corner after, "
                    "or open another face")
    return None


def _colliding_walls(target, thickness: float, openings) -> str | None:
    """Two walls whose inner offsets collide (friction 20: a row of vents
    cut deeper than the wall before the Shell, the web between two vents
    no thicker than two walls). A point a wall's thickness behind a face
    that lies within a wall of a face not touching that face (sharing no
    vertex: neighbours' offsets meet at every convex edge) and facing it
    (the two normals there at more than 120deg: a vent's web is at 180deg,
    a face across a small chamfer at 90deg, whose walls only meet at a
    corner) is where they collide. The closest such point is named, with
    the two faces and the material between them (the sampled point's
    distance to the other face). The search stops once it has tested
    `_BUDGET` (point, other face) pairs."""
    from OCP.BRep import BRep_Builder
    from OCP.collections import IndexedMap_TopoDS_Shape_TopTools_ShapeMapHasher as ShapeMap
    from OCP.TopAbs import TopAbs_VERTEX
    from OCP.TopoDS import TopoDS_Compound

    from aicad.kernel.faces import vertices_of

    work = 0
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_VERTEX, TopAbs_FACE, ancestors)
    faces = [f for f in faces_of(target.shape) if not _is(f, openings)]
    worst = None  # (distance, point, face, others)
    for face in faces:
        if work >= _BUDGET:
            break
        touching = ShapeMap()
        for vertex in vertices_of(face):
            for other in shapes_of(ancestors.FindFromKey(vertex)):
                touching.Add(other)
        others = [f for f in faces if not touching.Contains(f)]
        if not others:
            continue
        compound, builder = TopoDS_Compound(), BRep_Builder()
        builder.MakeCompound(compound)
        for other in others:
            builder.Add(compound, other)
        points = list(_inside_points(face, _GRID))
        work += len(points) * len(others)
        for p, n in points:
            q = tuple(p[k] - thickness * n[k] for k in range(3))
            hit = _facing(q, n, compound, others, thickness)
            if hit is not None and (worst is None or hit[0] < worst[0] - _TOL):
                worst = (hit[0], p, q, face, hit[1])
    if worst is None:
        return None
    _, p, q, face, other = worst
    gap = _distance(p, other)
    a, b = sorted([face_name(target.table, face) or "(untagged)", face_name(target.table, other) or "(untagged)"])
    return (f"the walls offset from {a} and {b} collide near ({_text(q)}): the material between them is only "
            f"{mm(gap)} thick, no thicker than two walls ({mm(2 * thickness)}): if a feature cut before the Shell made "
            f"them, deeper than the wall, cut it after the Shell; or use thickness < {mm(gap / 2)}")


_FACING = -0.5  # two walls face each other when their normals' dot product is below this


def _facing(q, n, compound, others, thickness: float):
    """(distance, face): the face of `others` (gathered in `compound`)
    closest to `q`, a point a wall behind a face whose outward normal is
    `n`, when it lies within a wall of `q` and faces that face (its normal
    at the closest point against `n`); None otherwise. A closest point on
    an edge or a vertex counts for every face of `others` bounding it."""
    from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeVertex
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape
    from OCP.gp import gp_Pnt
    from OCP.TopAbs import TopAbs_FACE as FACE

    from aicad.kernel.faces import vertices_of

    ext = BRepExtrema_DistShapeShape(BRepBuilderAPI_MakeVertex(gp_Pnt(*q)).Vertex(), compound)
    # a web of exactly two walls fails too (7mm-pitch vents 3mm deep, 2mm
    # walls), so a wall's reach counts: d <= t, not d < t
    if not ext.IsDone() or ext.NbSolution() == 0 or ext.Value() > thickness + _TOL:
        return None
    for k in range(1, ext.NbSolution() + 1):
        support = ext.SupportOnShape2(k)
        at = ext.PointOnShape2(k)
        point = (at.X(), at.Y(), at.Z())
        if support.ShapeType() == FACE:
            candidates = [f for f in others if f.IsSame(support)]
        else:
            subs = edges_of if support.ShapeType() == TopAbs_EDGE else vertices_of
            candidates = [f for f in others if any(s.IsSame(support) for s in subs(f))]
        for other in candidates:
            if _dot(n, _normal_of(other, point)) < _FACING:
                return ext.Value(), other
    return None


def _normal_of(face, point):
    """`face`'s unit outward normal at `point` (on it)."""
    from OCP.BRep import BRep_Tool
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf
    from OCP.gp import gp_Pnt

    projection = GeomAPI_ProjectPointOnSurf(gp_Pnt(*point), BRep_Tool.Surface_s(face))
    u, v = projection.LowerDistanceParameters()
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), u, v, 1, 1e-9)
    nn = props.Normal()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return (sign * nn.X(), sign * nn.Y(), sign * nn.Z())


def _is_convex_round(face) -> bool:
    """`face` is a cylinder or sphere bulging outward (the material on its
    axis's side), whose inner offset vanishes once the wall reaches its
    radius: a post, a boss, a rod."""
    surface = BRepAdaptor_Surface(face)
    if surface.GetType() not in (GeomAbs_Cylinder, GeomAbs_Sphere):
        return False
    # the surface's own normal points away from its axis or centre: the face
    # is convex when it keeps that orientation
    return face.Orientation() != TopAbs_REVERSED


# --- cut and fuse ------------------------------------------------------------------------------


def _bounds_text(shape) -> str:
    x0, y0, z0, x1, y1, z1 = bounds(shape)
    lo, hi = (x0, y0, z0), (x1, y1, z1)
    ranges = ", ".join(f"{axis} {mm(a)[:-2]}..{mm(b)}" for axis, a, b in zip("xyz", lo, hi))
    return f"bounds {ranges}"


def explain_no_effect(body, tool, kind: str) -> str | None:
    """Where the tool of a `cut` or `fuse` that changed nothing lies,
    relative to the body: a cut's tool does not reach it; a fuse's lies
    inside it."""
    where = "does not reach" if kind == "cut" else "lies inside"
    return f"the tool ({_bounds_text(tool)}) {where} the body ({_bounds_text(body)})"


# --- taper -------------------------------------------------------------------------------------


def _length(x: float) -> str:
    """A length as a taper cause shows it: 4 significant digits (`113.4mm`)."""
    return f"{x:.4g}mm"


def explain_taper(sf, depth: float, taper: float, *, through: bool = False) -> str | None:
    """Why an extrude of the section `sf`, `taper` degrees, cannot reach
    `depth` (mm): its taper closes the section first (spec §5.5):
    `taper 10deg closes a 40mm section 113.4mm from its start; depth is
    150mm`. The section is named by its width at closing, twice its
    inradius; a path whose smallest convex fillet or arc vanishes first
    names it instead (`taper 2deg: the 3mm fillet at toe closes at
    85.91mm from its start; depth is 90mm`). With `through`, `depth` is
    how far a through cut must reach (the far side of the body): `...; a
    through cut needs 26mm`. None when the taper does not close within
    `depth`."""
    closes = closing_depth(sf, taper)
    if closes is None or depth < closes:
        return None
    need = f"a through cut needs {_length(depth)}" if through else f"depth is {_length(depth)}"
    arc = sf.closing_arc
    if arc is not None:  # a path closes where its smallest convex fillet or arc shrinks to a point
        key, radius, noun = arc
        at = f"at {key}" if noun == "fillet" else str(key)
        return f"taper {taper:g}deg: the {radius:g}mm {noun} {at} closes at {_length(closes)} from its start; {need}"
    return f"taper {taper:g}deg closes a {_length(2 * sf.inradius)} section {_length(closes)} from its start; {need}"


def explain_narrow(sf, depth: float, taper: float, through: bool = False) -> str | None:
    """Why a tapered extrude that does not close still failed to build: it
    changes its section's width more than OCCT's `DraftAngle` could follow.
    Measured (fix round 1): a slot whose straight part is under
    about 0.15 of its width (nearly a circle) fails once its end narrows
    below 1/21 of its start, as DraftAngle's circle did (circles are now
    cones and build to where they close; other slots, rects, polygons and
    D shapes did too); a 4 x 2mm or 6 x 4mm slot add fails once widened to
    21 times its width (a 20 x 2mm slot builds to 100 times), D shapes at
    about 34 to 36 times; rects and regular polygons built to 100 times. So
    a failure of a section narrowed to a tenth, or widened tenfold, is put
    down to that: `taper 10deg narrows a 2mm section to 0.09524mm at
    5.4mm from its start, too close to where it closes (5.671mm)`; `taper
    -15deg widens a 2mm section to 42.04mm (21 times) at 74.71mm from its
    start: the kernel's draft could not follow it`. None otherwise
    (something else failed). With `through` (a through cut, whose tool
    length the user never wrote) no length is named."""
    start = 2 * sf.inradius
    end = start - 2 * depth * math.tan(math.radians(taper))
    closes = closing_depth(sf, taper)
    if closes is not None and end <= start / 10:
        if through:
            return (f"taper {taper:g}deg narrows a {_length(start)} section too close to where it closes "
                    f"({_length(closes)}) to reach through the body")
        return (f"taper {taper:g}deg narrows a {_length(start)} section to {_length(max(end, 0.0))} at "
                f"{_length(depth)} from its start, too close to where it closes ({_length(closes)})")
    if end < 10 * start:
        return None
    if through:
        return (f"taper {taper:g}deg widens a {_length(start)} section {end / start:.3g} times through the body: "
                "the kernel's draft could not follow it")
    return (f"taper {taper:g}deg widens a {_length(start)} section to {_length(end)} ({end / start:.3g} times) "
            f"at {_length(depth)} from its start: the kernel's draft could not follow it")


# --- loft --------------------------------------------------------------------------------------

# How close (mm) two loft sections may come: closer, they share a plane (their normals parallel) or
# touch (spec §5.5).
LOFT_GAP = 1e-6


def explain_loft(sections) -> str | None:
    """Why a loft through the sections `sf` (`SketchFace`s, in order)
    cannot be built, naming the first pair at fault (spec §5.5): two
    neighbours in one plane (parallel normals, their origins under
    `LOFT_GAP` apart along the normal): `loft sections 0 and 1 share a
    plane` (sections further apart may: an arch's ends, 100mm apart on the
    floor; M2b Task 4 fix round 1); any two whose faces
    touch or cross (`BRepExtrema_DistShapeShape` under `LOFT_GAP`): `loft
    sections 1 and 2 cross`; a pair whose distance OCCT cannot measure is
    named as such (refused, not guessed). None when no pair does."""
    from OCP.BRepExtrema import BRepExtrema_DistShapeShape

    for i, a in enumerate(sections):
        for j in range(i + 1, len(sections)):
            b = sections[j]
            n = a.frame.n
            parallel = _dot(_cross(n, b.frame.n), _cross(n, b.frame.n)) ** 0.5 < 1e-9
            if j == i + 1 and parallel and abs(_dot(_sub(b.frame.origin, a.frame.origin), n)) < LOFT_GAP:
                return f"loft sections {i} and {j} share a plane"
            dist = BRepExtrema_DistShapeShape(a.face, b.face)
            if not dist.IsDone():  # refused, not guessed
                return f"the distance between loft sections {i} and {j} could not be measured"
            if dist.Value() < LOFT_GAP:
                return f"loft sections {i} and {j} cross"
    return None


# --- split -------------------------------------------------------------------------------------


def explain_split_miss(face, plane) -> str:
    """Where `face` lies against a split's `plane` (a `Frame`) that does not
    cross it, as the parenthesis of the `no-effect` naming it (spec §5.5):
    `the face lies 6mm above the plane` (the nearest point's distance
    along the plane's n; `below` on the -n side), `the face lies in the
    plane`, or `the face lies above the plane, touching it`."""
    from aicad.kernel.faces import extent_along

    lo, hi = extent_along(face, plane.origin, plane.n)
    if abs(lo) <= _TOL and abs(hi) <= _TOL:
        return "the face lies in the plane"
    if lo >= -_TOL:
        return "the face lies above the plane, touching it" if lo <= _TOL else f"the face lies {mm(lo)} above the plane"
    return "the face lies below the plane, touching it" if hi >= -_TOL else f"the face lies {mm(-hi)} below the plane"


# --- draft -------------------------------------------------------------------------------------


def explain_draft(target, face, neutral, angle: float) -> str | None:
    """Why drafting planar `face` of `target` by `angle` degrees about the
    plane `neutral` (a `Frame`) cannot be built (spec §5.5): the tilted
    plane would cut away the whole of a neighbouring face,
    `its neighbour post.stock.end would have to shrink past zero`. The
    tilted plane is worked out here from the rule (spec §3.4): it holds
    the line where `face` meets the neutral plane and stands `angle` from
    the pull direction n, narrowing away from the neutral plane on the
    face's side of it. None when every neighbour keeps some of itself."""
    from OCP.BRep import BRep_Tool

    from aicad.kernel.faces import centroid, extent_along, vertices_of

    n = tuple(float(c) for c in neutral.n)
    n0 = plane_normal(face)
    lo, hi = extent_along(face, neutral.origin, n)
    side = 1.0 if hi > _TOL else -1.0
    h = _unit(_sub(n0, tuple(_dot(n0, n) * c for c in n)))
    d = _unit(_sub(n, tuple(_dot(n, n0) * c for c in n0)))
    if h is None or d is None:
        return None
    a = math.radians(angle)
    m = tuple(side * math.sin(a) * x + math.cos(a) * y for x, y in zip(n, h))
    c = centroid(face)
    t = -_dot(_sub(c, neutral.origin), n) / _dot(d, n)
    on_axis = tuple(p + t * x for p, x in zip(c, d))
    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(target.shape, TopAbs_EDGE, TopAbs_FACE, ancestors)
    named = []
    for edge in edges_of(face):
        if not ancestors.Contains(edge):
            continue
        for shape in shapes_of(ancestors.FindFromKey(edge)):
            other = TopoDS.Face(shape)
            if other.IsSame(face):
                continue
            beyond = []
            for v in vertices_of(other):
                p = BRep_Tool.Pnt_s(v)
                beyond.append(_dot(_sub((p.X(), p.Y(), p.Z()), on_axis), m))
            if beyond and all(x >= -_TOL for x in beyond) and any(x > _TOL for x in beyond):
                named.append(face_name(target.table, other) or "(untagged)")
    if not named:
        return None
    return f"its neighbour {sorted(set(named))[0]} would have to shrink past zero"
