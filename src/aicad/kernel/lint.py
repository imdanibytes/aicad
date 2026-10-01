"""Geometric lints (spec §4.2): heuristic manufacturability checks over
every body in an evaluated part tree, returned as `Diagnostic`s.

v1 lints: `thin-wall`, `potential-overhang`, `exceeds-build-volume` (all
warnings, FDM only) and `unused-port` (info, every process). Each part's
body gets the body lints of its own effective process
(`aicad.process.process_of`): `PROCESSES[kind].lints` names them and
`BODY_LINTS` runs them, so a part whose process is `"none"`, `"sls"` or
`"cnc"` gets none yet, while an FDM sibling of the same shape gets all
three. A body lint's `path` is the part that
owns the body. Its `source` is the line that created the feature behind the
flagged face(s), e.g. `self.lip = Box(...)`: of every tag on those faces, the
feature latest in the part's timeline (so a shell's thin walls point at the
shell). Without a tagged face (`exceeds-build-volume`) it is the part's
class. An `unused-port` diagnostic points at the port itself (`part.port`
and the line of its `self.port(...)` call).

There is no `fragile-reference` lint yet: it flags query selectors used
where a tagged reference exists, and query selectors don't exist yet.

Printed as modelled: every part is printed in the pose its own `build()`
modelled it in, never in the pose a mate puts it in. So the body lints run
on each part's `local_body`, before any mate moved it: a lid mated upside
down onto its case is checked for overhangs the way it was modelled (and
printed), and `exceeds-build-volume` measures that same body. Only
`location`s are mapped into world coordinates, for highlighting in the
assembly.

All lengths are in mm, all reported points in world coordinates."""
import math
from bisect import bisect_left, bisect_right
from dataclasses import dataclass, replace
from typing import NamedTuple

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepTools import BRepTools
from OCP.GeomAbs import GeomAbs_Cone, GeomAbs_Cylinder, GeomAbs_Sphere, GeomAbs_Torus
from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Pnt2d, gp_Trsf, gp_Vec
from OCP.IntTools import IntTools_FClass2d
from OCP.TopAbs import TopAbs_IN, TopAbs_OUT, TopAbs_REVERSED
from OCP.TopLoc import TopLoc_Location

from aicad.core.datums import Datum
from aicad.core.graph import Ref
from aicad.core.part import Part, Port
from aicad.core.units import Bound, Quantity, deg, mm
from aicad.diagnostics import INFO, WARNING, Diagnostic
from aicad.errors import AicadError
from aicad.kernel.evaluate import Built, port_frame
from aicad.kernel.faces import FaceKey, area, centroid, faces_of, is_planar, plane_normal
from aicad.process import PROCESSES, process_of
from aicad.profile import Profile
from aicad.refs.tags import face_label

Vec = tuple[float, float, float]

_EPS = 1e-6  # mm: separations, overlaps and "on the plate" heights below this are zero
_ANGLE_EPS = 1e-6  # deg: a face exactly at max_overhang is not flagged
_OPPOSITE_BINS = 1e4  # normals are grouped after rounding to 1e-4


def lint(built: Built, profile: Profile) -> list[Diagnostic]:
    """Run every v1 lint over `built` and its children, in tree order: each
    body gets its own process's body lints (`BODY_LINTS`), and the whole
    tree the process-independent ones (`unused-port`). Each body is linted
    as modelled (`local_body`); locations are world points. A part with an
    unknown process raises `unknown-process`."""
    diags: list[Diagnostic] = []
    for node in _walk(built):
        if node.local_body is None:
            continue
        codes = PROCESSES[process_of(node.part, profile).value].lints
        if not codes:
            continue
        shape, part = node.local_body.shape, node.part
        names, sources = _face_names(node), _face_sources(node)
        found = [d for code in codes for d in BODY_LINTS[code](shape, part, names, sources, profile)]
        diags += [_placed(d, node) for d in found]
    diags += _unused_ports(built)
    diags += _evaluation_notes(built)
    return diags


def _evaluation_notes(built: Built) -> list[Diagnostic]:
    """The warnings evaluation found (`Built.notes`: a `draft-reduces`, M2b
    Task 6 fix round 1), each at its feature's path and line, in tree order."""
    return [Diagnostic(WARNING, code, str(feature), message, source=getattr(feature, "_source", None))
            for node in _walk(built) for feature, code, message in node.notes]


def _placed(d: Diagnostic, node: Built) -> Diagnostic:
    """`d` with its (local) location mapped into world coordinates."""
    return d if d.location is None else replace(d, location=node.to_world(d.location))


def _walk(built: Built):
    yield built
    for child in built.children.values():
        yield from _walk(child)


def _face_names(built: Built):
    """`face -> display name` from the body's tag table ("deck.bottom")."""
    table = built.local_body.table.faces

    def name(face) -> str:
        return face_label(table.get(FaceKey(face), ())) or "a face"

    return name


def _face_sources(built: Built):
    """`(*faces) -> source`: the `_source` of the feature, among every tag
    on `faces`, that comes latest in the part's timeline; the part's own
    source if none of the tags is one of its features."""
    table = built.local_body.table.faces
    order = {id(f): i for i, f in enumerate(built.part.features)}

    def source(*faces) -> str | None:
        best: tuple[int, str] | None = None
        for face in faces:
            for tag in table.get(FaceKey(face), ()):
                i, src = order.get(id(tag.feature)), getattr(tag.feature, "_source", None)
                if i is not None and src and (best is None or i > best[0]):
                    best = (i, src)
        return best[1] if best is not None else built.part._source

    return source


def _diag(level: str, code: str, part: Part, message: str, source: str | None = None, **kw) -> Diagnostic:
    return Diagnostic(level, code, part.path, message, source=source or part._source, **kw)


# --- vector helpers ----------------------------------------------------------


def _dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def _cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _unit(a) -> Vec:
    n = math.sqrt(sum(float(x) * float(x) for x in a))
    if n == 0:
        raise AicadError("print_direction must be a non-zero vector", code="bad-profile")
    return tuple(float(x) / n for x in a)


def _basis(axis: Vec) -> tuple[Vec, Vec]:
    """(u, v) with u, v, axis right-handed and orthonormal."""
    up = (0.0, 1.0, 0.0) if abs(axis[2]) > 0.9 else (0.0, 0.0, 1.0)
    u = _unit(_cross(up, axis))
    return u, _cross(axis, u)


def _to_local(axis: Vec, u: Vec) -> TopLoc_Location:
    """Location that re-expresses world coordinates in the frame (u, axis x u,
    axis) at the world origin: local x = p.u, y = p.v, z = p.axis."""
    trsf = gp_Trsf()
    trsf.SetTransformation(gp_Ax3(gp_Pnt(0, 0, 0), gp_Dir(*axis), gp_Dir(*u)))
    return TopLoc_Location(trsf)


def _tight_bounds(shape, loc: TopLoc_Location | None = None):
    """Tight bounds (no tolerance gap, no triangulation) of `shape`, optionally
    after moving it by `loc`: (xmin, ymin, zmin, xmax, ymax, zmax)."""
    box = Bnd_Box()
    BRepBndLib.AddOptimal_s(shape.Moved(loc) if loc is not None else shape, box, False, False)
    lo, hi = box.CornerMin(), box.CornerMax()
    return (lo.X(), lo.Y(), lo.Z(), hi.X(), hi.Y(), hi.Z())


# --- thin-wall ------------------------------------------------------------------


def thin_walls(shape, limit: float):
    """Yield `(thickness_mm, face_a, face_b, midpoint)` for every wall of
    `shape` thinner than `limit` mm (`math.inf` finds every wall).

    Heuristic: two planar faces with opposite outward normals that face
    *away* from each other (so the material lies between them), closer than
    `limit` along the normal, whose projections onto the shared plane
    overlap. Faces facing each other across a gap are a slot, not a wall.

    Limits (v1): the overlap test uses each face's axis-aligned 2D bounding
    box in the plane's (u, v) frame, not the true face outlines, so an
    L-shaped or holed face can overlap on paper only; a point halfway between
    the planes at the centre of the overlap must lie inside the solid, which
    filters most of those. Curved walls (tubes, fillets) are not checked.

    Cost: faces are grouped by normal and, within an opposite pair of
    groups, matched through a sorted plane offset, so only faces already
    within `limit` of each other are compared: O(n log n + k)."""
    groups: dict[tuple, list] = {}
    for face in faces_of(shape):
        if not is_planar(face) or area(face) <= _EPS:
            continue
        n = plane_normal(face)
        key = tuple(round(c * _OPPOSITE_BINS) for c in n)
        groups.setdefault(key, []).append((face, n))

    for key in sorted(groups):
        opposite = tuple(-k for k in key)
        if key <= opposite or opposite not in groups:
            continue  # handle each opposite pair once, from its "larger" side
        axis = _unit(groups[key][0][1])
        u, v = _basis(axis)
        loc = _to_local(axis, u)

        def local(entries):
            out = []
            for face, _ in entries:
                x0, y0, _z0, x1, y1, _z1 = _tight_bounds(face, loc)
                out.append((_dot(centroid(face), axis), (x0, y0, x1, y1), face))
            return sorted(out, key=lambda e: e[0])

        outward, inward = local(groups[key]), local(groups[opposite])
        offsets = [w for w, _, _ in inward]
        for w_a, (ax0, ay0, ax1, ay1), face_a in outward:
            # an inward face below face_a by (0, limit): material in between
            lo, hi = bisect_left(offsets, w_a - limit + _EPS), bisect_right(offsets, w_a - _EPS)
            for w_b, (bx0, by0, bx1, by1), face_b in inward[lo:hi]:
                ox0, ox1, oy0, oy1 = max(ax0, bx0), min(ax1, bx1), max(ay0, by0), min(ay1, by1)
                if ox1 - ox0 <= _EPS or oy1 - oy0 <= _EPS:
                    continue
                mu, mv, mw = (ox0 + ox1) / 2, (oy0 + oy1) / 2, (w_a + w_b) / 2
                mid = tuple(mu * a + mv * b + mw * c for a, b, c in zip(u, v, axis))
                if BRepClass3d_SolidClassifier(shape, gp_Pnt(*mid), _EPS).State() != TopAbs_IN:
                    continue
                yield w_a - w_b, face_a, face_b, mid


def _thin_wall(shape, part: Part, name, source, profile: Profile) -> list[Diagnostic]:
    """`thin-wall` warnings: every wall `thin_walls` finds under `min_wall`."""
    diags = []
    for thickness, face_a, face_b, mid in thin_walls(shape, profile.min_wall.value):
        sep = thickness * mm
        diags.append(_diag(
            WARNING, "thin-wall", part,
            f"wall between {name(face_a)} and {name(face_b)} is {sep} thick "
            f"(min {profile.min_wall}; heuristic: opposite flat faces)",
            source(face_a, face_b), measured=sep, expected=Bound(">=", profile.min_wall), location=mid,
        ))
    return diags


# --- potential-overhang ------------------------------------------------------------

_GRID = 17  # samples along each of a curved face's u and v
_BISECT = 40  # halvings to find where a curved face's downward part ends
_CURVED_ANGLE_EPS = 1e-3  # deg: a sampled curved face at max_overhang (a teardrop's arc) is not flagged
_DOWN_EPS = 1e-9  # a normal this close to horizontal does not face down
# mm: a curved face's point this close to the plate is held up by it. Tiny, so that a round resting on
# the plate reads its true steepest angle (90deg) and width just above it: the angle off the plate goes
# as the square root of the height (an 8mm round at 1e-6mm reads 89.97deg and 7.996mm across).
_PLATE_EPS = 1e-12
_FLAT_CURVATURE = 1e-6  # 1/mm: a face curving less than this has no round top: it is judged as a plane


@dataclass(frozen=True)
class Overhang:
    """A face found by `overhangs`: its steepest `angle` from vertical (deg),
    and where (`location`: the steepest point of a curved face, a planar
    face's centroid). A curved face's `width` is the round's width across
    its downward-facing part (mm), `concave` whether it is a round top (a
    hole's roof, True) or a round underside (a ball's, False); both None for
    a planar face or one too flat to be a round."""

    angle: float
    face: object
    location: Vec
    width: float | None = None
    concave: bool | None = None


class _Steep(NamedTuple):
    """A curved face steeper than the limit somewhere (`_steep_parts`)."""

    angle: float  # deg from vertical at its steepest point
    face: object
    u: float  # the steepest point's parameters
    v: float
    point: Vec  # the steepest point
    sampler: "_Sampler"
    points: list | None  # the points of its steep downward-facing parts; None: none sampled


class _Sampler:
    """A curved face's outward normal and down component at (u, v), over
    its UV bounds, `None` off the face, where the normal is undefined (a
    sphere's pole), or on the build plate (at most `floor` along `d`: a
    point the plate holds up never overhangs)."""

    def __init__(self, face, d: Vec, floor: float):
        self.face, self.d, self.floor = face, d, floor
        self.best = None  # (u, v) of the steepest grid sample
        self.adaptor = BRepAdaptor_Surface(face)
        self.u0, self.u1, self.v0, self.v1 = BRepTools.UVBounds_s(face)
        self.classifier = IntTools_FClass2d(face, _EPS)
        self.sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        a = self.adaptor
        self.wrap_u = a.IsUPeriodic() and abs(self.u1 - self.u0 - a.UPeriod()) < 1e-9
        self.wrap_v = a.IsVPeriodic() and abs(self.v1 - self.v0 - a.VPeriod()) < 1e-9
        self._p, self._du, self._dv = gp_Pnt(), gp_Vec(), gp_Vec()

    def at(self, u: float, v: float):
        """`(down, angle_deg, point)` at (u, v), or None. `down` is -n.d; the
        angle from vertical is taken from n's down and horizontal parts, so
        it stays exact near 90deg."""
        if self.classifier.Perform(gp_Pnt2d(u, v)) == TopAbs_OUT:
            return None
        p, du, dv = self._p, self._du, self._dv
        self.adaptor.D1(u, v, p, du, dv)
        n = du.Crossed(dv)
        size = n.Magnitude()
        if size < 1e-12 or p.X() * self.d[0] + p.Y() * self.d[1] + p.Z() * self.d[2] - self.floor <= _PLATE_EPS:
            return None
        k = self.sign / size
        n = (n.X() * k, n.Y() * k, n.Z() * k)
        down = -_dot(n, self.d)
        h = tuple(c + down * e for c, e in zip(n, self.d))  # n's horizontal part
        return down, math.degrees(math.atan2(down, math.sqrt(_dot(h, h)))), (p.X(), p.Y(), p.Z())

    def grid(self) -> dict:
        """`{(i, j): (u, v, sample or None)}` over a `_GRID` x `_GRID` grid
        of the UV bounds, ends included."""
        n = _GRID - 1
        out = {}
        for i in range(_GRID):
            u = self.u0 + (self.u1 - self.u0) * i / n
            for j in range(_GRID):
                v = self.v0 + (self.v1 - self.v0) * j / n
                out[i, j] = (u, v, self.at(u, v))
        return out

    def neighbours(self, i: int, j: int):
        """Grid neighbours of (i, j), across the seam of a closed face."""
        n = _GRID - 1
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            a, b = i + di, j + dj
            if self.wrap_u:
                a = (a - 1) % n + 1 if a > n else (n - 1 if a < 0 else a)  # column n is column 0
            if self.wrap_v:
                b = (b - 1) % n + 1 if b > n else (n - 1 if b < 0 else b)
            if 0 <= a <= n and 0 <= b <= n:
                yield a, b

    def climb(self, u: float, v: float, sample):
        """The steepest point uphill of (u, v): a pattern search over UV,
        halving its step down to 1e-12 of the bounds. `(u, v, sample)`."""
        su, sv = (self.u1 - self.u0) / (_GRID - 1), (self.v1 - self.v0) / (_GRID - 1)
        tiny_u, tiny_v = max(su, 1e-9) * 1e-12, max(sv, 1e-9) * 1e-12
        while su > tiny_u or sv > tiny_v:
            for du, dv in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                uu = min(max(u + du * su, self.u0), self.u1)
                vv = min(max(v + dv * sv, self.v0), self.v1)
                s = self.at(uu, vv)
                if s is not None and s[0] > sample[0]:
                    u, v, sample = uu, vv, s
                    break
            else:
                su, sv = su / 2, sv / 2
        return u, v, sample

    def edge_point(self, inside: tuple, outside: tuple):
        """The point where the downward part ends between grid points
        `inside` (downward) and `outside` (not, or off the face): bisected."""
        (ua, va), (ub, vb) = inside, outside
        best = None
        for _ in range(_BISECT):
            um, vm = (ua + ub) / 2, (va + vb) / 2
            s = self.at(um, vm)
            if s is not None and s[0] > _DOWN_EPS:
                ua, va, best = um, vm, s
            else:
                ub, vb = um, vm
        return best

    def curvature(self, u: float, v: float):
        """`(k, direction)` at (u, v): the principal curvature of larger
        size, signed positive when the face bends toward its outward normal
        (concave: a hole's roof), and its direction (None at an umbilic, a
        sphere); None where the curvature is undefined."""
        props = BRepLProp_SLProps(self.adaptor, u, v, 2, _EPS)
        if not props.IsCurvatureDefined():
            return None
        kmax, kmin = props.MaxCurvature(), props.MinCurvature()
        use_max = abs(kmax) >= abs(kmin)
        k = kmax if use_max else kmin
        direction = None
        if not props.IsUmbilic() and abs(kmax - kmin) > 1e-6 * abs(k):  # a sphere off its pole is umbilic too
            dmax, dmin = gp_Dir(), gp_Dir()
            props.CurvatureDirections(dmax, dmin)
            dd = dmax if use_max else dmin
            direction = (dd.X(), dd.Y(), dd.Z())
        return self.sign * k, direction


def _components(sampler: _Sampler, grid: dict) -> list[list]:
    """The face's downward-facing parts: connected groups of grid keys whose
    sample faces down."""
    down = {key for key, (_u, _v, s) in grid.items() if s is not None and s[0] > _DOWN_EPS}
    seen, parts = set(), []
    for start in sorted(down):
        if start in seen:
            continue
        seen.add(start)
        stack, part = [start], []
        while stack:
            key = stack.pop()
            part.append(key)
            for nb in sampler.neighbours(*key):
                if nb in down and nb not in seen:
                    seen.add(nb)
                    stack.append(nb)
        parts.append(part)
    return parts


def _surface_key(sampler: _Sampler):
    """Faces on one analytic surface (a hole's wall split in two by a later
    cut) share a key, so they are measured as one round; any other face is
    its own."""
    a = sampler.adaptor
    kind = a.GetType()

    def r(*xs):
        return tuple(round(x, 5) + 0.0 for x in xs)

    def line(ax):
        o, dd = ax.Location(), ax.Direction()
        d = (dd.X(), dd.Y(), dd.Z())
        if next(c for c in d if abs(c) > 1e-9) < 0:
            d = tuple(-c for c in d)
        p = (o.X(), o.Y(), o.Z())
        t = _dot(p, d)
        return r(*d), r(*(c - t * e for c, e in zip(p, d)))

    if kind == GeomAbs_Cylinder:
        c = a.Cylinder()
        return ("cylinder", *line(c.Axis()), r(c.Radius()))
    if kind == GeomAbs_Cone:
        c = a.Cone()
        apex = c.Apex()
        return ("cone", line(c.Axis())[0], r(apex.X(), apex.Y(), apex.Z()), r(c.SemiAngle()))
    if kind == GeomAbs_Sphere:
        s = a.Sphere()
        o = s.Location()
        return ("sphere", r(o.X(), o.Y(), o.Z()), r(s.Radius()))
    if kind == GeomAbs_Torus:
        t = a.Torus()
        o = t.Location()
        return ("torus", line(t.Axis())[0], r(o.X(), o.Y(), o.Z()), r(t.MajorRadius(), t.MinorRadius()))
    return FaceKey(sampler.face)


def _width(points: list, direction: Vec | None, d: Vec) -> float:
    """The extent of `points` across `direction` (horizontal), or, with no
    one direction (a ball), their greatest horizontal extent: the diameter
    of their convex hull seen along `d`."""
    if direction is not None:
        dots = [_dot(p, direction) for p in points]
        return max(dots) - min(dots)
    u, v = _basis(d)
    hull = _hull(sorted({(_dot(p, u), _dot(p, v)) for p in points}))
    return max((math.dist(a, b) for i, a in enumerate(hull) for b in hull[i + 1:]), default=0.0)


def _hull(pts: list) -> list:
    """The convex hull of sorted 2D points (Andrew's monotone chain)."""
    if len(pts) < 3:
        return pts

    def turn(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for p in pts:
        while len(lower) >= 2 and turn(lower[-2], lower[-1], p) <= 0:
            lower.pop()
        lower.append(p)
    for p in reversed(pts):
        while len(upper) >= 2 and turn(upper[-2], upper[-1], p) <= 0:
            upper.pop()
        upper.append(p)
    return lower[:-1] + upper[:-1]


def overhangs(shape, direction, limit: float, max_round: float):
    """Yield an `Overhang` for every face of `shape` that faces down
    (against `direction`) more than `limit` degrees from vertical somewhere
    off the build plate: a planar face whose lowest point is the body's
    lowest point rests on the plate and is skipped, as are the points of a
    curved face on the plate (a ball resting on it still overhangs just
    above). The angle is asin(-n.d): 0deg for a vertical wall, 90deg for a
    flat ceiling. A negative `limit` yields every downward face off the
    plate.

    A planar face has one normal. A curved face is sampled on a grid over
    its UV bounds (points off the face skipped), and its steepest point is
    found by climbing from the steepest sample. Where it is steeper than
    `limit`, the round is measured: its downward-facing parts that hold a
    sample steeper than `limit` (on every face of the same cylinder, cone,
    sphere or torus, so a hole's wall split by a later cut is one round),
    across the direction it curves most at the steepest point, and no wider
    than that curvature's diameter (a fillet's tube, not the ring it runs
    round). A round at most `max_round` mm across is a round top (a hole's
    roof) or round underside small enough to print, and is not yielded;
    a face curving less than `_FLAT_CURVATURE` is judged as a plane.

    Limits: a downward part narrower than the grid's spacing can pass
    unseen; bridges (a flat roof), supports, and the body's orientation on
    the plate are not modelled; each body is checked on its own plate."""
    d = _unit(direction)
    loc = _to_local(d, _basis(d)[0])
    floor = _tight_bounds(shape, loc)[2]
    rounds: dict = {}  # surface key -> [_Steep]
    for face in faces_of(shape):
        if is_planar(face):
            if _tight_bounds(face, loc)[2] - floor <= _EPS:
                continue  # on the build plate
            down = -_dot(plane_normal(face), d)
            if down <= 0:
                continue
            angle = math.degrees(math.asin(min(1.0, down)))
            if angle > limit + _ANGLE_EPS:
                yield Overhang(angle, face, centroid(face))
            continue
        found = _steep_parts(_Sampler(face, d, floor), limit)
        if found is not None:
            rounds.setdefault(_surface_key(found.sampler), []).append(found)
    for parts in rounds.values():
        yield from _judged(parts, d, max_round)


def _steep_parts(sampler: _Sampler, limit: float) -> _Steep | None:
    """The curved face of `sampler` if it is steeper than `limit`
    somewhere: its steepest point, and the points of its downward-facing
    parts that hold a steep sample (or the steepest one), their edges
    bisected; None if it is nowhere steeper."""
    grid = sampler.grid()
    live = [(s[0], key) for key, (_u, _v, s) in grid.items() if s is not None]
    if not live:
        return None
    _, best = max(live)
    u, v, s = grid[best]
    sampler.best = (u, v)
    u, v, top = sampler.climb(u, v, s)
    angle = top[1]
    if top[0] <= _DOWN_EPS or angle <= limit + _CURVED_ANGLE_EPS:
        return None
    steep = {key for key, (_u, _v, s) in grid.items() if s is not None and s[1] > limit + _CURVED_ANGLE_EPS}
    points = [top[2]]
    for part in _components(sampler, grid):
        if best not in part and steep.isdisjoint(part):
            continue
        inside = set(part)
        for key in part:
            gu, gv, s = grid[key]
            points.append(s[2])
            for nb in sampler.neighbours(*key):
                if nb not in inside:
                    edge = sampler.edge_point((gu, gv), grid[nb][:2])
                    if edge is not None:
                        points.append(edge[2])
    # No sample faces down (a sliver between grid points): its extent is
    # unknown, so `_judged` takes the curvature's diameter alone.
    return _Steep(angle, sampler.face, u, v, top[2], sampler, points if len(points) > 1 else None)


def _judged(parts: list[_Steep], d: Vec, max_round: float):
    """The steep curved faces of one surface, as `Overhang`s, unless their
    round is at most `max_round` across."""
    steepest = max(parts, key=lambda p: p.angle)
    sampler, u, v = steepest.sampler, steepest.u, steepest.v
    curved = sampler.curvature(u, v)
    if curved is None:  # a sphere's pole: take the steepest grid sample beside it
        u, v = sampler.best
        curved = sampler.curvature(u, v)
    width = concave = None
    if curved is not None and abs(curved[0]) > _FLAT_CURVATURE:
        k, direction = curved
        across = None
        if direction is not None:
            h = tuple(c - _dot(direction, d) * e for c, e in zip(direction, d))
            if math.sqrt(_dot(h, h)) > 1e-6:
                across = _unit(h)
        width = 2 / abs(k)
        if all(part.points is not None for part in parts):
            width = min(width, _width([p for part in parts for p in part.points], across, d))
        concave = k > 0
        if width <= max_round + _EPS:
            return
    for part in parts:
        yield Overhang(part.angle, part.face, part.point, width, concave)


def _overhang(shape, part: Part, name, source, profile: Profile) -> list[Diagnostic]:
    """`potential-overhang` warnings: every face `overhangs` finds past
    `max_overhang` along `print_direction`, a round wider than
    `max_round_top` saying so and what to do."""
    diags = []
    limit, max_round = profile.max_overhang, profile.max_round_top
    for found in overhangs(shape, profile.print_direction, limit.value, max_round.value):
        measured = Quantity(found.angle, "angle")
        if found.width is None:
            what = f"(max {limit}; heuristic: ignores bridges/supports)"
        else:
            kind, fix = (("round top", "use a teardrop or pointed top") if found.concave
                         else ("round underside", "use a chamfer or cone under it"))
            what = (f"over a {kind} {found.width * mm} across; {fix} (max {limit}, or a round up to {max_round} "
                    "across; heuristic: ignores bridges/supports)")
        diags.append(_diag(
            WARNING, "potential-overhang", part, f"{name(found.face)} overhangs {measured} from vertical {what}",
            source(found.face), measured=measured, expected=Bound("<=", limit), location=found.location,
        ))
    return diags


# --- exceeds-build-volume --------------------------------------------------------------


def _build_volume(shape, part: Part, profile: Profile) -> list[Diagnostic]:
    """The body's world-axis bounding box against the build volume, axis by
    axis. Does not try other orientations that might fit."""
    x0, y0, z0, x1, y1, z1 = _tight_bounds(shape)
    size = (x1 - x0, y1 - y0, z1 - z0)
    limit = tuple(q.value for q in profile.build_volume)
    over = [axis for axis, s, lim in zip("xyz", size, limit) if s > lim + _EPS]
    if not over:
        return []
    measured = tuple(s * mm for s in size)
    expected = Bound("<=", tuple(profile.build_volume))
    return [_diag(
        WARNING, "exceeds-build-volume", part,
        f"body is {' x '.join(map(str, measured))}, larger than the build volume "
        f"{' x '.join(map(str, profile.build_volume))} along {', '.join(over)}",
        measured=measured, expected=expected, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
    )]


# The body lints, by code: `(shape, part, names, sources, profile) -> diagnostics`.
# `aicad.process.PROCESSES` says which process runs which.
BODY_LINTS = {
    "thin-wall": _thin_wall,
    "potential-overhang": _overhang,
    "exceeds-build-volume": lambda shape, part, _names, _sources, profile: _build_volume(shape, part, profile),
}


# --- unused-port -------------------------------------------------------------------------


def _parts(part: Part):
    yield part
    for child in part.children.values():
        yield from _parts(child)


def _unused_ports(built: Built) -> list[Diagnostic]:
    """A port of a non-root part is used if some joint (or mate) anywhere in
    the tree names it, a child is placed on it (`.on()`), an assembly datum is built
    on it, or if a port forwards it and that forwarding port is used or
    belongs to the root (the root's ports are the model's external
    interface). A port that is only forwarded is left to the forwarding
    port's own report, so one unused chain yields one diagnostic."""
    root = built.part
    parts = list(_parts(root))
    mated = {id(p) for part in parts for j in part.joints for p in (j.anchor, j.moving)}
    # a port a child is placed on (`.on(self.left.shelf)`), or an assembly's datum is built on
    mated |= {id(c._placement.ref) for part in parts for c in part.children.values()
              if c._placement is not None and isinstance(c._placement.ref, Port)}
    mated |= {id(b) for part in parts for f in part.features if isinstance(f, Datum) for b in f._bases()
              if isinstance(b, Port)}
    forwarded_by: dict[int, list[Port]] = {}
    for part in parts:
        for port in part.ports.values():
            if port.via is not None:
                forwarded_by.setdefault(id(port.via), []).append(port)

    def used(port: Port) -> bool:
        if port.owner is root or id(port) in mated:
            return True
        return any(used(q) for q in forwarded_by.get(id(port), []))

    diags = []
    for part in parts[1:]:
        for name, port in part.ports.items():
            if used(port) or id(port) in forwarded_by:
                continue
            # Points at the port itself: its path and its `self.port(...)` line.
            diags.append(Diagnostic(
                INFO, "unused-port", str(port), f"port '{name}' is not used by any joint",
                source=port._source, location=_port_location(built, port),
            ))
    return diags


def _port_location(built: Built, port: Port) -> Vec | None:
    """A face port's first face centroid, a datum, frame or hole-pattern
    port's origin."""
    try:
        if port.kind == "pattern":
            return port_frame(built, port).origin
        if not isinstance(port.ref, Ref):
            return built.frame_of(port.ref).origin
        faces = built.faces(port.ref)
    except AicadError:
        return None
    keys = list(faces)
    return centroid(keys[0].face) if keys else None
