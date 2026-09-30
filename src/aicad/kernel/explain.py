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
from aicad.kernel.sketch import closing_depth
from aicad.refs.tags import Tag, most_specific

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


def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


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
        for shape in ancestors.FindFromKey(edge):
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
            for other in ancestors.FindFromKey(edge):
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
    than the wall (its inner offset would vanish). None if none holds."""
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
        return None
    radius, name, what = smallest
    after = ", or round that edge after the shell" if what == "fillet" else ""  # its inner corner is then sharp
    return f"the {what} {name} (r={mm(radius)}) is thinner than the wall; use thickness < {mm(radius)}{after}"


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
    Measured (M2b Task 2, fix round 1): a slot whose straight part is under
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
# touch (spec §5.5, M2b Task 4).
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
    from aicad.kernel.history import shapes_of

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
