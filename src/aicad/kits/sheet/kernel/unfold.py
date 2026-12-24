"""The flat pattern of a sheet-metal part (spec 2026-10-27 §3): its body unfolded into the plane of its largest face,
as the laser or the punch cuts it before the press brake bends it.

**What is unfolded.** The part's body as modelled, less its forms: when a part presses `Louvres`, its features are
run again without them (`formless`), and each louvre is laid on the flat afterwards as a mark (`Form`), as a turret
punch's file carries a forming tool's hit. Everything else (holes, cuts, reliefs, flanges) is read off the faces.

**How.** The fixed face is the body's largest plane; its side of the sheet is walked across every edge where two
faces meet smoothly. A plane met across a cylinder (a bend: its axis in the plane it leaves, both its edges there
tangent) is laid back into the plane it came from by turning it about the bend's axis by the bend's angle, then
moving it on, square to the axis, by the bend's developed length (`sheet_rules.developed`: `angle·(r + K·t)`, r the
inside radius, t the thickness, K `[sheet] k_factor` else DIN 6935's). The bend's own faces are developed point by
point: a point at angle α round the axis lands α·(r + K·t) from the bend's start, so a hole that crosses a bend is
where it is. A plane met across a plane in it (a split face) keeps its parent's move.

**Out** (`Flat`): the outline and the holes as 2D lines and arcs in the fixed face's frame (arcs exact, a developed
curve as a polyline), moved so the flat's lower-left corner is at (0, 0); each bend's centre line, zone (its two
tangent lines), direction (up: toward the viewer, who looks at the fixed face's side), angle, inside radius, K and
developed length, and the `Flange` that made it; each louvre's outline and lance line; the thickness, the flat's
size and area, and how much of it overlaps itself (a flange laid onto another).

**Refused** (`NotASheet`, `not-a-sheet`): a face on the walked side that is neither a plane nor a cylinder, a
cylinder that is not a bend (its axis not in the plane it leaves, or two bends with no plane between), and a body
whose walked side does not reach the far face of every bend (two thicknesses)."""
import math
from dataclasses import dataclass, field

import numpy as np
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve, BRepAdaptor_Surface
from OCP.BRepTools import BRepTools, BRepTools_WireExplorer
from OCP.GeomAbs import GeomAbs_Circle, GeomAbs_Cylinder, GeomAbs_Line, GeomAbs_Plane
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE, TopAbs_REVERSED
from OCP.TopExp import TopExp, TopExp_Explorer
from OCP.TopoDS import TopoDS
from OCP.gp import gp_Ax1, gp_Dir, gp_Pnt, gp_Trsf, gp_Vec

from aicad.drawing.model import Arc, Poly, Seg, box_of, moved
from aicad.kits.sheet import sheet_rules as rules
from aicad.errors import AicadError
from aicad.kernel.faces import FaceKey, area, centroid, faces_of, plane_normal
from aicad.kernel.frames import face_frame
from aicad.kernel.common import np_unit as _unit
from aicad.kernel.common import xyz_array as _v
from aicad.kernel.common import wires as _wires

SMOOTH = 1e-5  # rad: two faces whose normals along their edge agree this closely meet smoothly
TOL = 1e-4  # mm
SAMPLES = 24  # points along a curve the development bends (a hole across a bend), or a polygon's circle
ARC_SAMPLES = 72  # points round a full circle, for the area and overlap polygons
GRID = 1e-4  # mm: the area and overlap polygons are snapped to it
OVERLAP = 0.01  # mm²: an overlap under this is the faces' float noise, read as none


class NotASheet(AicadError):
    """The body does not unfold: `face` is the face's place (a 3D point), when one is to blame."""

    code = "not-a-sheet"

    def __init__(self, message: str, face_at=None):
        super().__init__(message)
        self.face_at = face_at


@dataclass(frozen=True)
class FlatBend:
    """One bend of a flat: its `line` (the zone's middle, two 2D points), its `zone` (the two tangent lines), `up`
    (toward the viewer), `angle` (deg), inside `radius`, `k`, `developed` length, its `length` along the axis, the
    `flange` that made it (the `Flange`, or None), and `where`, a 3D point on its axis."""

    line: tuple
    zone: tuple
    up: bool
    angle: float
    radius: float
    k: float
    developed: float
    length: float
    flange: object
    where: tuple


@dataclass(frozen=True)
class Form:
    """A form on the flat: its `outline` (2D points, closed), its `lance` line (a louvre's slit, two points; None for
    another form), the `feature` (the `Louvres`, `Embosses` or `ExtrudedHoles`) that pressed it, its `height`,
    `where`, its centre on the part (3D), and its `kind` ("louvre", "emboss" or "collar")."""

    outline: tuple
    lance: tuple | None
    feature: object
    height: float
    where: tuple
    kind: str = "louvre"


@dataclass(frozen=True)
class FlatHole:
    """A hole of a flat: its outline as a `ring` polygon (inscribed: for areas and distances), the `features` whose
    faces wall it, `where`, a 3D point on its wall, and its `width`, the least distance across it (a circle's diameter,
    a slot's width) read from its own lines and arcs (`_width`)."""

    ring: object
    features: tuple
    where: tuple | None
    width: float


@dataclass
class Flat:
    """A sheet-metal part's flat pattern (the module's docstring). `edges` are `aicad.drawing.model` lines (`Seg`,
    `Arc`, `Poly`) of kind `visible`; `polygon` the blank as a shapely geometry (its holes are its interiors);
    `holes` each hole (`FlatHole`); `frame` the fixed face's frame, `shift` the 2D move to (0, 0)."""

    thickness: float
    edges: list
    bends: list
    forms: list
    size: tuple
    area: float
    overlap: float
    overlap_at: tuple | None
    polygon: object
    holes: list = field(default_factory=list)
    frame: object = None
    shift: tuple = (0.0, 0.0)

# --- the formless body ------------------------------------------------------------------------------------------


def formless(node):
    """`(TaggedShape, [(form feature, frame)])`: `node`'s body with its forms left out (`Louvres`, `Embosses`, and
    `ExtrudedHoles`, whose pre-pierced holes are cut in their place: `kernel.sheet.pierce`), and each one's face frame
    (as the timeline reached it). A part with none is its own body."""
    from aicad.kits.sheet.features import Embosses, ExtrudedHoles, Louvres

    part = node.part
    forming = (Louvres, Embosses, ExtrudedHoles)
    if not any(isinstance(f, forming) for f in part.features):
        return node.local_body, []
    from aicad.core.datums import Datum
    from aicad.kernel import evaluate as ev
    from aicad.kernel import feature_apply
    from aicad.kernel.op_guards import tool_boxes
    from aicad.kernel.evaluate import resolved_points

    body, datums, roles, forms = None, {}, {}, []
    token, points_token = tool_boxes.set({}), resolved_points.set({})
    try:
        for feature in part.features:
            if isinstance(feature, Datum):
                frames = ev.datum_frames(
                    feature, lambda ref: feature_apply._local_frame(body, datums, ref, feature, roles))
                datums.update(zip(((feature, i) for i in ev.datum_keys(feature)), frames))
            elif isinstance(feature, forming):
                frame = feature_apply._local_frame(body, datums, feature.face, feature, roles)
                forms.append((feature, frame))
                if isinstance(feature, ExtrudedHoles):
                    from aicad.kits.sheet.kernel.sheet_features import pierce

                    body = pierce(body, frame, feature)
                    feature_apply.record_roles(roles, body, feature)
            else:
                body = feature_apply._apply(feature, body, datums, roles, [], {})
                body = ev.drop_tilted_frames(body, feature_apply._is_draft_tag)
                feature_apply.record_roles(roles, body, feature)
    except AicadError as err:
        raise NotASheet(f"the part does not build without its forms (louvres, embosses, collars), so its blank cannot "
                        f"be read: {err.message}") from err
    finally:
        tool_boxes.reset(token)
        resolved_points.reset(points_token)
    return body, forms


# --- geometry helpers -------------------------------------------------------------------------------------------


def _apply(trsf: gp_Trsf, p) -> np.ndarray:
    return _v(gp_Pnt(*map(float, p)).Transformed(trsf))


def _normal_at(face, edge, t: float):
    from aicad.kernel.faces import _normal_along

    return _normal_along(face, edge, t)


def _smooth(a, b, edge) -> bool:
    for t in (0.0, 0.5, 1.0):
        na, nb = _normal_at(a, edge, t), _normal_at(b, edge, t)
        if na is None or nb is None:
            return False
        if math.acos(max(-1.0, min(1.0, float(np.dot(na, nb))))) > SMOOTH:
            return False
    return True


def _face_point(face) -> np.ndarray:
    """A point inside `face` (its UV box's middle, nudged into the face if that misses it)."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN
    from OCP.gp import gp_Pnt2d

    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    surface = BRepAdaptor_Surface(face)
    for fu, fv in ((0.5, 0.5), (0.25, 0.5), (0.75, 0.5), (0.5, 0.25), (0.5, 0.75), (0.1, 0.1), (0.9, 0.9)):
        u, v = u0 + fu * (u1 - u0), v0 + fv * (v1 - v0)
        if BRepClass_FaceClassifier(face, gp_Pnt2d(u, v), 1e-7).State() == TopAbs_IN:
            return _v(surface.Value(u, v))
    return _v(surface.Value((u0 + u1) / 2, (v0 + v1) / 2))


def _outward(face, p) -> np.ndarray:
    """`face`'s outward unit normal at the point `p` on it."""
    from OCP.BRepLProp import BRepLProp_SLProps
    from OCP.GeomAPI import GeomAPI_ProjectPointOnSurf

    surface = BRep_Tool.Surface_s(face)
    proj = GeomAPI_ProjectPointOnSurf(gp_Pnt(*map(float, p)), surface)
    u, v = proj.LowerDistanceParameters()
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), u, v, 1, 1e-9)
    d = props.Normal()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return sign * np.array([d.X(), d.Y(), d.Z()], float)


# --- the walk ---------------------------------------------------------------------------------------------------


@dataclass
class _Bend:
    """A bend met in the walk: the parent plane's move, the axis (`o`, `a`), `u0` (from the axis to the parent's
    tangent line), `t0` (on along the flat, away from the parent), the side's radius `rho`, the inside radius `ri`,
    K, and the bend's faces met so far."""

    trsf: gp_Trsf
    o: np.ndarray
    a: np.ndarray
    u0: np.ndarray
    t0: np.ndarray
    rho: float
    ri: float
    k: float
    up: bool
    faces: list
    angle: float | None = None
    flange: str | None = None

    def develop(self, p) -> np.ndarray:
        """The flat point (in the fixed plane, before the 2D frame) of the point `p` on this bend's side face."""
        w = np.asarray(p, float) - self.o
        z = float(w @ self.a)
        radial = w - z * self.a
        alpha = _past(math.atan2(float(radial @ self.t0), float(radial @ self.u0)), self.rho)
        q = self.o + self.rho * self.u0 + z * self.a + alpha * (self.ri + self.k * self.t) * self.t0
        return _apply(self.trsf, q)

    t: float = 0.0


def _past(angle: float, rho: float) -> float:
    """`angle` (rad, from a bend's start) as its turn on from there, 0 to a full turn: a point a hair (`TOL`, along an
    arc of radius `rho`) short of the start is at it, not a turn round."""
    if angle < 0:
        return 0.0 if -angle * rho <= TOL else angle + 2 * math.pi
    return angle


def _thickness(shape, fixed) -> float:
    """The sheet's thickness at its fixed face: the nearest plane facing the other way, in behind it."""
    n0 = np.asarray(plane_normal(fixed), float)
    p0 = np.asarray(centroid(fixed), float)
    best = None
    for face in faces_of(shape):
        if BRepAdaptor_Surface(face).GetType() != GeomAbs_Plane:
            continue
        n = np.asarray(plane_normal(face), float)
        if float(n @ n0) > -1 + 1e-6:
            continue
        depth = float((p0 - np.asarray(centroid(face), float)) @ n0)
        if depth > TOL and (best is None or depth < best):
            best = depth
    if best is None:
        raise NotASheet("no face of the body lies behind its largest face: it has no thickness to read", p0)
    return best


def _flange_of(tags):
    from aicad.kits.sheet.features import Flange

    for tag in tags or ():
        if isinstance(tag.feature, Flange) and tag.role == "bend":
            return tag.feature
    return None


def unfold(node, profile) -> Flat:
    """`node`'s flat pattern (the module's docstring)."""
    import shapely
    from shapely.geometry import Polygon

    tagged, louvres = formless(node)
    shape = tagged.shape
    tags = tagged.table.faces
    planes = [f for f in faces_of(shape) if BRepAdaptor_Surface(f).GetType() == GeomAbs_Plane]
    if not planes:
        raise NotASheet("the body has no planar face to lay flat")
    biggest = max(area(f) for f in planes)
    # the largest face; of two the same (a plain sheet's two sides), the one facing up (+z, then +y, then +x)
    fixed = max((f for f in planes if area(f) > biggest * (1 - 1e-6)),
                key=lambda f: tuple(round(c, 6) for c in reversed(plane_normal(f))))
    t = _thickness(shape, fixed)
    frame = face_frame(fixed)

    from OCP.collections import IndexedDataMap_TopoDS_Shape_List_TopoDS_Shape_TopTools_ShapeMapHasher as AncestorMap

    from aicad.kernel.history import shapes_of

    ancestors = AncestorMap()
    TopExp.MapShapesAndAncestors_s(shape, TopAbs_EDGE, TopAbs_FACE, ancestors)

    def neighbours(face):
        out = []
        explorer = TopExp_Explorer(face, TopAbs_EDGE)
        while explorer.More():
            edge = TopoDS.Edge(explorer.Current())
            explorer.Next()
            if BRep_Tool.Degenerated_s(edge) or not ancestors.Contains(edge):
                continue
            for other in shapes_of(ancestors.FindFromKey(edge)):
                other = TopoDS.Face(other)
                if not other.IsSame(face):
                    out.append((edge, other))
        return out

    moves: dict = {FaceKey(fixed): ("plane", gp_Trsf())}
    side: dict = {FaceKey(fixed): fixed}
    bends: list[_Bend] = []
    queue = [fixed]
    while queue:
        face = queue.pop(0)
        kind, move = moves[FaceKey(face)]
        for edge, other in neighbours(face):
            key = FaceKey(other)
            if key in moves or not _smooth(face, other, edge):
                continue
            surface = BRepAdaptor_Surface(other)
            stype = surface.GetType()
            if kind == "plane" and stype == GeomAbs_Plane:  # a split face: the same move
                moves[key] = ("plane", move)
            elif kind == "plane" and stype == GeomAbs_Cylinder:
                bend = _start_bend(face, other, move, t, profile, surface)
                bend.flange = _flange_of(tags.get(key))
                bend.t = t
                bends.append(bend)
                moves[key] = ("bend", bend)
            elif kind == "bend" and stype == GeomAbs_Cylinder:
                c = surface.Cylinder()
                same = (abs(c.Radius() - move.rho) < TOL and abs(abs(float(_v(c.Axis().Direction()) @ move.a)) - 1) < 1e-6
                        and np.linalg.norm(np.cross(_v(c.Location()) - move.o, move.a)) < TOL)
                if not same:
                    raise NotASheet("two bends meet with no flat between them; give each flange a straight leg",
                                    _face_point(other))
                moves[key] = ("bend", move)
            elif kind == "bend" and stype == GeomAbs_Plane:
                moves[key] = ("plane", _end_bend(move, other))
            else:
                raise NotASheet(f"a {stype.name.removeprefix('GeomAbs_').lower()} face meets the sheet smoothly; "
                                f"only planes and bends unfold", _face_point(other))
            side[key] = other
            queue.append(other)

    for bend in bends:
        if bend.angle is None:
            raise NotASheet("a bend leads to no flat face beyond it (a flange with no leg)", bend.o)

    origin, u, v = (np.asarray(x, float) for x in (frame.origin, frame.u, frame.v))

    def to2d(p) -> tuple:
        w = np.asarray(p, float) - origin
        return (float(w @ u), float(w @ v))

    def mapped(face, p) -> tuple:
        kind, move = moves[FaceKey(face)]
        q = _apply(move, p) if kind == "plane" else move.develop(p)
        return to2d(q)

    edges, polys, hole_walls = [], [], []
    for key, face in side.items():
        loops = []
        for wire in _wires(face):
            loop = []
            for edge in _ordered(wire, face):
                pts = _edge_points(edge, ARC_SAMPLES)
                loop += [mapped(face, p) for p in pts[:-1]]
                shared = ancestors.Contains(edge) and any(
                    FaceKey(TopoDS.Face(f)) in side and not TopoDS.Face(f).IsSame(face)
                    for f in shapes_of(ancestors.FindFromKey(edge)))
                if shared:
                    continue
                prim = _prim(edge, face, mapped, moves[key][0] == "plane")
                walls, at = _wall_features(edge, face, ancestors, shapes_of, tags)
                edges.append(prim)
                hole_walls.append((prim, walls, at))
            loops.append(loop)
        if loops and len(loops[0]) >= 3:
            outer = BRepTools.OuterWire_s(face)
            ordered = sorted(range(len(loops)), key=lambda i: 0 if _wires(face)[i].IsSame(outer) else 1)
            poly = Polygon(loops[ordered[0]], [loops[i] for i in ordered[1:] if len(loops[i]) >= 3]).buffer(0)
            polys.append(poly)
    # snapped to a 0.1µm grid first, so the faces' shared edges (equal to float noise) join without a sliver
    polys = [shapely.set_precision(p, GRID) for p in polys]
    union = shapely.unary_union(polys)
    overlap = sum(p.area for p in polys) - union.area
    overlap = overlap if overlap > OVERLAP else 0.0
    overlap_at = None
    if overlap:
        worst = None
        for i in range(len(polys)):
            for j in range(i + 1, len(polys)):
                shared = polys[i].intersection(polys[j])
                if shared.area > (worst.area if worst is not None else 0.0):
                    worst = shared
        if worst is not None:
            c = worst.centroid
            overlap_at = (c.x, c.y)
    x0, y0, x1, y1 = box_of(edges)  # the cut's own extremes, not the snapped polygons'
    shift = (-x0, -y0)

    edges = [moved(e, shift[0], shift[1]) for e in edges]
    hole_walls = [(moved(p, shift[0], shift[1]), w, at) for p, w, at in hole_walls]
    union = shapely.affinity.translate(union, *shift)
    out_bends = []
    for bend in bends:
        out_bends.append(_flat_bend(bend, side, moves, to2d, shift, t))
    forms = [_form(f, fr, side, moves, to2d, shift, t) for f, fr in louvres]
    holes = _holes(union, hole_walls)
    if overlap_at is not None:
        overlap_at = (overlap_at[0] + shift[0], overlap_at[1] + shift[1])
    return Flat(t, edges, out_bends, [f for fs in forms for f in fs], (x1 - x0, y1 - y0), union.area, overlap,
                overlap_at, union, holes, frame, shift)


def _start_bend(plane, cylinder, move: gp_Trsf, t: float, profile, surface) -> _Bend:
    """The bend `cylinder` starts, leaving `plane` (laid by `move`)."""
    c = surface.Cylinder()
    a = _v(c.Axis().Direction())
    o = _v(c.Location())
    rho = c.Radius()
    n = np.asarray(plane_normal(plane), float)
    if abs(float(n @ a)) > 1e-6:
        raise NotASheet("a cylinder meets the sheet smoothly but its axis is not in the sheet's plane: not a bend",
                        _face_point(cylinder))
    p = np.asarray(centroid(plane), float)
    u0 = n if float((p - o) @ n) > 0 else -n
    t0 = _unit(np.cross(a, u0))
    q = _face_point(cylinder)
    w = q - o
    w = w - float(w @ a) * a
    if math.atan2(float(w @ t0), float(w @ u0)) < 0:
        t0 = -t0
    inner = float(_outward(cylinder, q) @ (o - q)) > 0  # its outward normal toward the axis: the bend's inside
    ri = rho if inner else rho - t
    if ri <= -TOL:
        raise NotASheet(f"a bend's radius ({rho:.3g}mm) is under the sheet's thickness ({t:.3g}mm) on its outside: "
                        f"the body is not one thickness", q)
    ri = max(ri, 0.0)
    k = rules.k_factor(ri, t, profile)
    up = float(u0 @ n) < 0  # the axis on the outward side of the walked face: the sheet bends toward the viewer
    return _Bend(move, o, a, u0, t0, rho, ri, k, up, [cylinder])


def _end_bend(bend: _Bend, plane) -> gp_Trsf:
    """The move that lays `plane`, beyond `bend`, back into the bend's parent plane; the bend's angle set."""
    n = np.asarray(plane_normal(plane), float)
    p = np.asarray(centroid(plane), float)
    u1 = n if float((p - bend.o) @ n) > 0 else -n
    angle = math.atan2(float(u1 @ bend.t0), float(u1 @ bend.u0))
    if angle <= 1e-9:
        angle += 2 * math.pi
    bend.angle = math.degrees(angle)
    axis = _unit(np.cross(bend.u0, bend.t0))
    turn = gp_Trsf()
    turn.SetRotation(gp_Ax1(gp_Pnt(*map(float, bend.o)), gp_Dir(*map(float, axis))), -angle)
    slide = gp_Trsf()
    slide.SetTranslation(gp_Vec(*map(float, angle * (bend.ri + bend.k * bend.t) * bend.t0)))
    return bend.trsf.Multiplied(slide).Multiplied(turn)  # turned, then slid, then as the parent


def _ordered(wire, face) -> list:
    out = []
    explorer = BRepTools_WireExplorer(wire, face)
    while explorer.More():
        out.append(explorer.Current())
        explorer.Next()
    return out


def _edge_points(edge, n_full: int) -> list:
    """Points along `edge` in its direction on the face (its orientation), ends included: a line's two ends, a
    circle's points by its sweep, any other curve's `SAMPLES`."""
    curve = BRepAdaptor_Curve(edge)
    first, last = curve.FirstParameter(), curve.LastParameter()
    kind = curve.GetType()
    if kind == GeomAbs_Line:
        n = 1
    elif kind == GeomAbs_Circle:
        n = 2 * max(1, math.ceil(abs(last - first) / (4 * math.pi) * n_full))  # even: its middle is one (`_mid`)
    else:
        n = SAMPLES
    params = [first + (last - first) * i / n for i in range(n + 1)]
    if edge.Orientation() == TopAbs_REVERSED:
        params.reverse()
    return [_v(curve.Value(s)) for s in params]


def _prim(edge, face, mapped, exact: bool):
    """`edge` on the flat: a `Seg` or an `Arc` where it maps exactly (a planar face's line or circle), else a `Poly`
    (a `Seg` when it develops straight: a bend's edges)."""
    curve = BRepAdaptor_Curve(edge)
    kind = curve.GetType()
    first, last = curve.FirstParameter(), curve.LastParameter()
    if exact and kind == GeomAbs_Line:
        return Seg(mapped(face, _v(curve.Value(first))), mapped(face, _v(curve.Value(last))))
    if exact and kind == GeomAbs_Circle:
        circle = curve.Circle()
        c = mapped(face, _v(circle.Location()))
        r = circle.Radius()
        if abs(last - first) >= 2 * math.pi - 1e-9:
            return Arc(c, r, 0.0, 360.0)
        pa, pm, pb = (mapped(face, _v(curve.Value(s))) for s in (first, (first + last) / 2, last))
        a0, am, a1 = (math.degrees(math.atan2(p[1] - c[1], p[0] - c[0])) % 360 for p in (pa, pm, pb))
        sweep = (a1 - a0) % 360
        if (am - a0) % 360 <= sweep:
            return Arc(c, r, a0, a0 + sweep)
        return Arc(c, r, a1, a1 + (360 - sweep))
    pts = [mapped(face, p) for p in _edge_points(edge, SAMPLES)]
    if len(pts) == 2 or _straight(pts):
        return Seg(pts[0], pts[-1])
    return Poly(tuple(pts))


def _straight(pts) -> bool:
    a, b = np.asarray(pts[0]), np.asarray(pts[-1])
    span = float(np.linalg.norm(b - a))
    if span < TOL:
        return False
    d = (b - a) / span
    return all(abs(float(d[0] * (p[1] - a[1]) - d[1] * (p[0] - a[0]))) < 1e-4 for p in pts)


def _wall_features(edge, face, ancestors, shapes_of, tags) -> tuple:
    """`(features, point)`: the features whose tags the face beyond `edge` (from `face`: a hole's or a cut's wall)
    carries, and the 3D middle of the edge."""
    out = {}
    for f in shapes_of(ancestors.FindFromKey(edge)):
        f = TopoDS.Face(f)
        if f.IsSame(face):
            continue
        for tag in tags.get(FaceKey(f), ()):
            out[id(tag.feature)] = tag.feature
    curve = BRepAdaptor_Curve(edge)
    mid = _v(curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2))
    return tuple(sorted(out.values(), key=str)), tuple(float(c) for c in mid)


def _holes(union, hole_walls) -> list:
    """Each hole of the flat (`FlatHole`)."""
    from shapely.geometry import Point, Polygon

    from shapely.strtree import STRtree

    out = []
    geoms = list(union.geoms) if hasattr(union, "geoms") else [union]
    mids = [Point(_mid(prim)) for prim, _, _ in hole_walls]
    tree = STRtree(mids) if mids else None  # round two: a perforation's thousands of holes, each matched by its box
    for g in geoms:
        for ring in g.interiors:
            poly = Polygon(ring)
            features, points, prims = {}, [], []
            near = tree.query(poly.buffer(1e-3)) if tree is not None else []
            for i in sorted(int(j) for j in near):
                prim, walls, at = hole_walls[i]
                if ring.distance(mids[i]) < 1e-3:
                    features.update((id(w), w) for w in walls)
                    points.append(at)
                    prims.append(prim)
            where = tuple(float(c) for c in np.mean(points, axis=0)) if points else None
            out.append(FlatHole(poly, tuple(sorted(features.values(), key=str)), where, _width(poly, prims)))
    return out


def _width(poly, prims) -> float:
    """The least distance between two parallel lines a hole lies between, read square to each side of its convex hull
    (one of them holds it for an outline of straight sides and round ones alike) from its own `prims`: `poly`, its
    polygon, cuts an arc's crowns off."""
    hull = np.asarray(poly.convex_hull.exterior.coords, float)
    sides = np.diff(hull, axis=0)
    lengths = np.linalg.norm(sides, axis=1)
    normals = np.stack((sides[:, 1], -sides[:, 0]), axis=1)[lengths > TOL] / lengths[lengths > TOL, None]
    return min((_reach(prims, hull, n) + _reach(prims, hull, -n) for n in normals), default=0.0)


def _reach(prims, hull, n) -> float:
    """How far a hole reaches along the unit `n`: its polygon's corners, and each arc's crown where the arc has one
    that way."""

    turn = math.degrees(math.atan2(n[1], n[0]))
    crowns = [float(np.dot(p.c, n)) + p.r for p in prims if isinstance(p, Arc) and (turn - p.a0) % 360 <= p.a1 - p.a0]
    return max(float((hull @ n).max()), *crowns) if crowns else float((hull @ n).max())


def _mid(prim) -> tuple:
    if isinstance(prim, Seg):
        return ((prim.a[0] + prim.b[0]) / 2, (prim.a[1] + prim.b[1]) / 2)
    if isinstance(prim, Arc):
        return prim.point((prim.a0 + prim.a1) / 2)
    if isinstance(prim, Poly):
        return prim.points[len(prim.points) // 2]
    raise TypeError(prim)  # builtin-ok: the kernel's own misuse


def _flat_bend(bend: _Bend, side, moves, to2d, shift, t: float) -> FlatBend:
    """A walked bend as the flat shows it."""
    zs = []
    for key, face in side.items():
        kind, move = moves[key]
        if kind == "bend" and move is bend:
            for p in _face_box_points(face):
                zs.append(float((p - bend.o) @ bend.a))
    z0, z1 = min(zs), max(zs)
    length = math.radians(bend.angle) * (bend.ri + bend.k * t)

    def at(s, z):
        q = bend.o + bend.rho * bend.u0 + z * bend.a + s * bend.t0
        x, y = to2d(_apply(bend.trsf, q))
        return (x + shift[0], y + shift[1])

    line = (at(length / 2, z0), at(length / 2, z1))
    zone = ((at(0, z0), at(0, z1)), (at(length, z0), at(length, z1)))
    return FlatBend(line, zone, bend.up, bend.angle, bend.ri, bend.k, length, z1 - z0, bend.flange,
                tuple(float(c) for c in bend.o + (z0 + z1) / 2 * bend.a))


def _face_box_points(face) -> list:
    from aicad.kernel.faces import vertices_of

    return [_v(BRep_Tool.Pnt_s(v)) for v in vertices_of(face)]


def _form_shapes(feature, frame, t: float) -> list:
    """`(centre, z, outline corners (3D), lance (two indices into them) or None, a point on the sheet under it, kind)`
    of each form of `feature` on the face `frame` is on: a louvre's box and slit, an emboss's base (a circle as a
    polygon, or its rectangle), a collar's outside circle."""
    from aicad.kits.sheet.features import Embosses, Louvres
    from aicad.kits.sheet.kernel.sheet_features import _louvre_frame, _offsets, collar_sizes, rounded_rect

    out = []
    if isinstance(feature, Louvres):
        w, length = feature.width, feature.length
        for du, dv in _offsets(feature, frame):
            o, x, y, z = _louvre_frame(frame, feature.opening, du, dv)
            corners = [o + sx * w / 2 * x + sy * length / 2 * y for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
            out.append((o, z, corners, (1, 2), o, "louvre"))
        return out
    u, v, z = (np.asarray(c, float) for c in (frame.u, frame.v, frame.n))
    for du, dv in _offsets(feature, frame):
        o = np.asarray(frame.point(du, dv), float)
        if isinstance(feature, Embosses) and feature.size is not None:
            corners = [o + a * u + b * v for p, _, mid in rounded_rect(*feature.size, feature.radius or 0.0)
                       for a, b in (p, *(() if mid is None else (mid,)))]
            out.append((o, z, corners, None, o, "emboss"))
            continue
        if isinstance(feature, Embosses):
            r, probe, kind = feature.d / 2, o, "emboss"
        else:
            _, _, d0 = collar_sizes(feature, t)
            r, kind = feature.d / 2 + t, "collar"
            probe = o + (d0 / 2 + r) / 2 * u
        corners = [o + r * (math.cos(a) * u + math.sin(a) * v)
                   for a in (2 * math.pi * k / SAMPLES for k in range(SAMPLES))]
        out.append((o, z, corners, None, probe, kind))
    return out


def _form(feature, frame, side, moves, to2d, shift, t: float) -> list:
    """Each form of `feature` (pressed on the face `frame` is on) as a `Form`: its outline (and a louvre's lance
    line), laid by the move of the walked face under it (through the sheet, when it is pressed from the other side)."""
    from OCP.BRepClass import BRepClass_FaceClassifier
    from OCP.TopAbs import TopAbs_IN, TopAbs_ON

    out = []
    for i, (o, z, corners, lance, probe, kind) in enumerate(_form_shapes(feature, frame, t)):
        home = None
        for key, face in side.items():
            mode, move = moves[key]
            if mode != "plane":
                continue
            n = np.asarray(plane_normal(face), float)
            for shift_in in (0.0, t):
                p = probe - shift_in * z
                if abs(float((p - np.asarray(centroid(face), float)) @ n)) > 10 * TOL:
                    continue
                state = BRepClass_FaceClassifier(face, gp_Pnt(*map(float, p)), 1e-4).State()
                if state in (TopAbs_IN, TopAbs_ON):
                    home = (move, shift_in)
                    break
            if home is not None:
                break
        if home is None:
            raise NotASheet(f"{feature}'s {kind} {i} lies on no face of the flat", tuple(o))
        move, depth = home

        def flat(p):
            x2, y2 = to2d(_apply(move, p - depth * z))
            return (x2 + shift[0], y2 + shift[1])

        outline = tuple(flat(c) for c in corners)
        line = None if lance is None else (outline[lance[0]], outline[lance[1]])
        out.append(Form(outline + (outline[0],), line, feature, feature.height, tuple(float(c) for c in o), kind))
    return out
