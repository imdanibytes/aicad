"""The milestone 0 exit scenarios (`tests/kernel/scenarios.py`) on the
faces the M2b spike's cores make (spec §8.8): survive a cut, split,
delete, merge, fillet and shell, each run on one role in place of M0's
`base.top`.

A planar role's scenarios are written once, in the role's own centroid
frame, from a description of the face computed here: its corners in
world space, the outward normals of the faces across its edges, and so
its area and the area left after insetting each edge (a fillet's contact
line lies r·cot(θ/2) in from an edge with interior angle θ; a shell's
opening t/sin θ in). None of it comes from `frames.*`, `sweeps.*` or
`faceops.*`. Each scenario asserts the tag resolution *and* the geometry
it must point at (plane, normal, area), so a silently retargeted
reference fails loudly. The two curved roles (a tapered circle's cone and
a revolve's cylinder) have their own versions of the six."""
import math
from collections.abc import Callable
from dataclasses import dataclass

import pytest
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepGProp import BRepGProp_Face
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Pnt, gp_Vec

from aicad.kernel import faceops, sweeps
from aicad.kernel.faces import area, centroid, edges_of_keys, is_planar, is_valid, shared_edges, solids_of
from aicad.kernel.frames import Frame
from aicad.kernel.ops import cylinder, extrude, fuse
from aicad.kernel.blend_ops import fillet, shell
from aicad.kernel.op_guards import box, cut
from aicad.kernel.sketch import sketch_face
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import ReferenceCardinalityError, resolve
from aicad.refs.tags import Tag
from tests.kernel.scenarios import Dims

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)
WORLD = Frame((0.0, 0.0, 0.0), X, Y, Z)
TAPER = 5.0
T5, C5, S5 = math.tan(math.radians(TAPER)), math.cos(math.radians(TAPER)), math.sin(math.radians(TAPER))
DRAFT = 3.0

# --- vector arithmetic ----------------------------------------------------------------------


def add(*vs):
    return tuple(sum(c) for c in zip(*vs))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def scale(k, a):
    return tuple(k * c for c in a)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a))
    return tuple(c / n for c in a)


def neg(a):
    return tuple(-c for c in a)


# --- a planar face, described ---------------------------------------------------------------


def _line_meet(p, d, q, e):
    """Where the 2D lines p + s·d and q + t·e meet."""
    det = d[0] * e[1] - d[1] * e[0]
    s = ((q[0] - p[0]) * e[1] - (q[1] - p[1]) * e[0]) / det
    return (p[0] + s * d[0], p[1] + s * d[1])


def _shoelace(pts):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def _polygon_centroid(pts):
    a = _shoelace(pts)
    cx = sum((p[0] + q[0]) * (p[0] * q[1] - q[0] * p[1]) for p, q in zip(pts, pts[1:] + pts[:1])) / (6 * a)
    cy = sum((p[1] + q[1]) * (p[0] * q[1] - q[0] * p[1]) for p, q in zip(pts, pts[1:] + pts[:1])) / (6 * a)
    return (cx, cy)


@dataclass(frozen=True)
class Planar:
    """A planar role face: its centroid frame (origin, u, v, n; u along
    its first edge), its area, the area left inside the contact lines of a
    fillet of radius x (`inset_area("fillet", x)`) or inside the opening of
    a shell of thickness x (`inset_area("shell", x)`), the radius
    of a hole that fits around its centroid, and a depth `dp` the body has
    behind it there."""

    origin: tuple
    u: tuple
    v: tuple
    n: tuple
    area: float
    inset_area: Callable[[str, float], float]
    hole_r: float
    dp: float


def polygon(corners, normal, across, hole_r, dp) -> Planar:
    """A convex polygonal face: `corners` in world space, counterclockwise
    about its outward `normal`; `across[i]` the outward normal of the
    (planar) face across edge i (corner i to i+1), or None for a crease
    inside a split face, never inset. An edge with interior angle θ is
    inset r·cot(θ/2) by a fillet of radius r, t/sin θ by a shell."""
    n = unit(normal)
    u = unit(sub(corners[1], corners[0]))
    v = cross(n, u)
    flat = [(dot(sub(c, corners[0]), u), dot(sub(c, corners[0]), v)) for c in corners]
    assert _shoelace(flat) > 0, "corners must run counterclockwise about the normal"
    thetas = [None if m is None else 180 - math.degrees(math.acos(max(-1.0, min(1.0, dot(n, unit(m)))))) for m in across]

    def inset_area(kind, x):
        inset = fillet_inset(x) if kind == "fillet" else shell_inset(x)
        k = len(flat)
        lines = []
        for i in range(k):
            p, q = flat[i], flat[(i + 1) % k]
            d = unit((q[0] - p[0], q[1] - p[1], 0.0))[:2]
            left = (-d[1], d[0])  # interior side for a counterclockwise polygon
            s = 0.0 if thetas[i] is None else inset(thetas[i])
            lines.append(((p[0] + s * left[0], p[1] + s * left[1]), d))
        pts = [_line_meet(*lines[i - 1], *lines[i]) for i in range(k)]
        return _shoelace(pts)

    c = _polygon_centroid(flat)
    origin = add(corners[0], scale(c[0], u), scale(c[1], v))
    return Planar(origin, u, v, n, _shoelace(flat), inset_area, hole_r, dp)


def fillet_inset(r):
    return lambda theta: r / math.tan(math.radians(theta) / 2)


def shell_inset(t):
    return lambda theta: t / math.sin(math.radians(theta))


# --- the bodies -----------------------------------------------------------------------------


def _depth(d: Dims) -> float:
    """A prism depth the +5deg taper cannot close: at most min(w, d)."""
    return min(d.h, d.w, d.d)


def tapered_rect(feature, d: Dims):
    return sweeps.tapered_prism(feature, sketch_face("rect", {"du": d.w, "dv": d.d}, WORLD), _depth(d), TAPER)


F0 = Frame((0.0, 0.0, 0.0), X, Z, neg(Y))  # n −y, u +x, v +z: the sketch in the plane y = 0


def _radii(d: Dims):
    b = min(d.w, d.d) / 2
    return b / 2, b  # the tube's inner and outer radius


def tube_revolve(feature, d: Dims, z0=0.0):
    """A 90deg revolve of the rect a..b x z0..z0+h about +z (a quarter tube)."""
    a, b = _radii(d)
    pts = [(a, z0), (b, z0), (b, z0 + d.h), (a, z0 + d.h)]
    return sweeps.revolve(feature, sketch_face("polygon", {"points": pts}, F0), "v", 90)


def rect_loft(feature, d: Dims):
    return sweeps.loft(feature, [sketch_face("rect", {"du": d.w, "dv": d.d}, WORLD),
                                 sketch_face("rect", {"du": d.w / 2, "dv": d.d / 2}, Frame((0.0, 0.0, d.h), X, Y, Z))],
                       ruled=True, keyed=True)


def box_extrude(feature, d: Dims):
    return extrude(feature, sketch_face("rect", {"du": d.w, "dv": d.d}, WORLD), d.h)


def split_box(feature, d: Dims):
    b = box_extrude(feature, d)
    return faceops.split_faces(b, [("end", resolve(b.table, Tag(feature, "end")))],
                               Frame((0.0, 0.0, d.h), Y, Z, X), "cut_plane")


def drafted_box(feature, d: Dims):
    b = box_extrude(feature, d)
    return faceops.draft(b, [("side", resolve(b.table, Tag(feature, "side", key="+u")))], DRAFT, WORLD, "draft")


# --- the planar cases -----------------------------------------------------------------------


@dataclass(frozen=True)
class Case:
    """One planar role of one body under test. `make(feature, d)` builds
    the body; `tag(feature)` names the role; `scope(feature)` the tag
    whose outer edges the fillet scenario rounds (the role's own, or for a
    split piece its whole source face); `face(d)` describes it."""

    name: str
    make: Callable
    tag: Callable
    face: Callable[[Dims], Planar]
    scope: Callable | None = None
    sweep: int = 5  # how many of the 20 dimension sets it runs in the normal suite (all 20 under `fuzz`)
    bspline: bool = False  # a planar face OCCT built as a B-spline (a loft's side)
    shell_opens: bool = True  # `shell` can open it
    merges: bool = True  # a coplanar plate's merge absorbs it (a split piece keeps its crease: M2b Task 5)


def _taper_end(d: Dims) -> Planar:
    h = _depth(d)
    a, b = d.w / 2 - h * T5, d.d / 2 - h * T5
    return polygon([(-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)], Z,
                   [(0, -C5, S5), (C5, 0, S5), (0, C5, S5), (-C5, 0, S5)], d.r, h / 2)


def _taper_side(d: Dims) -> Planar:
    h = _depth(d)
    x, y, xt, yt = d.w / 2, d.d / 2, d.w / 2 - h * T5, d.d / 2 - h * T5
    return polygon([(x, -y, 0), (x, y, 0), (xt, yt, h), (xt, -yt, h)], (C5, 0, S5),
                   [(0, 0, -1), (0, C5, S5), (0, 0, 1), (0, -C5, S5)], d.r, min(d.w, d.d) / 4)


def _revolve_start(d: Dims) -> Planar:
    """The rect a..b x 0..h in the plane y = 0, facing −y. Its long edges
    meet the cylinders r = b and r = a (the bore), whose axis lies in the
    face's plane: a fillet ball of radius r there has its centre r off the
    plane and r inside (b − r) or outside (a + r) the cylinder, so its
    contact lies at x = sqrt((b − r)² − r²) and sqrt((a + r)² − r²). A
    shell moves those cylinders to b − t and a + t, which meet the plane
    there. The arcs' discs are planes at right angles."""
    a, b = _radii(d)
    f = polygon([(a, 0, 0), (b, 0, 0), (b, 0, d.h), (a, 0, d.h)], neg(Y),
                [(0, 0, -1), (1, 0, 0), (0, 0, 1), (-1, 0, 0)], min(d.r, (b - a) / 4), (b - a) / 2)

    def inset_area(kind, x):
        if kind == "shell":
            return (b - a - 2 * x) * (d.h - 2 * x)
        return (math.sqrt((b - x) ** 2 - x * x) - math.sqrt((a + x) ** 2 - x * x)) * (d.h - 2 * x)

    return Planar(f.origin, f.u, f.v, f.n, f.area, inset_area, f.hole_r, f.dp)


def _quarter(R, r):
    """Area of {ρ ≤ R, x ≥ r, y ≥ r} (0 when empty)."""
    if R <= r * math.sqrt(2):
        return 0.0
    hi = math.sqrt(R * R - r * r)
    prim = lambda x: (x * math.sqrt(max(R * R - x * x, 0.0)) + R * R * math.asin(min(x / R, 1.0))) / 2  # noqa: E731
    return prim(hi) - prim(r) - r * (hi - r)


def _revolve_annulus(d: Dims) -> Planar:
    """side[0]: the quarter annulus a..b at z = 0, facing −z; every edge
    at a right angle and the cylinders' axis normal to the face, so a
    fillet or a shell of size c leaves {a+c ≤ ρ ≤ b−c, x ≥ c, y ≥ c}."""
    a, b = _radii(d)
    rc = 2 / 3 * (b**3 - a**3) / (b**2 - a**2) * math.sin(math.pi / 4) / (math.pi / 4)
    radial = (math.sqrt(0.5), math.sqrt(0.5), 0.0)
    n = neg(Z)
    u = (math.sqrt(0.5), -math.sqrt(0.5), 0.0)  # across the radial line through the centroid
    v = cross(n, u)

    def inset_area(kind, c):
        return _quarter(b - c, c) - _quarter(a + c, c)

    return Planar(scale(rc, radial), u, v, n, math.pi / 4 * (b * b - a * a), inset_area, min(d.r, (b - a) / 4), d.h / 2)


def _loft_end(d: Dims) -> Planar:
    a, b, h = d.w / 4, d.d / 4, d.h
    return polygon([(-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)], Z,
                   [(0, -h, b), (h, 0, a), (0, h, b), (-h, 0, a)], min(d.r, min(d.w, d.d) / 8), h / 2)


def _loft_side(d: Dims) -> Planar:
    x, y, xt, yt, h = d.w / 2, d.d / 2, d.w / 4, d.d / 4, d.h
    return polygon([(x, -y, 0), (x, y, 0), (xt, yt, h), (xt, -yt, h)], (h, 0, d.w / 4),
                   [(0, 0, -1), (0, h, d.d / 4), (0, 0, 1), (0, -h, d.d / 4)], min(d.r, d.h / 4), min(d.w, d.d, d.h) / 8)


def _split_piece(d: Dims) -> Planar:
    x, y = d.w / 2, d.d / 2
    # the x < 0 half of the end; its edge at x = 0 is the crease
    return polygon([(-x, -y, d.h), (0, -y, d.h), (0, y, d.h), (-x, y, d.h)], Z,
                   [(0, -1, 0), None, (0, 1, 0), (-1, 0, 0)], min(d.r, min(d.w / 2, d.d) / 4), d.h / 2)


def _drafted(d: Dims) -> Planar:
    t = math.tan(math.radians(DRAFT))
    c, s = math.cos(math.radians(DRAFT)), math.sin(math.radians(DRAFT))
    x, y = d.w / 2, d.d / 2
    return polygon([(x, -y, 0), (x, y, 0), (x - d.h * t, y, d.h), (x - d.h * t, -y, d.h)], (c, 0, s),
                   [(0, 0, -1), (0, 1, 0), (0, 0, 1), (0, -1, 0)], d.r, min(d.w, d.d) / 4)


CASES = {c.name: c for c in (
    Case("taper.end", tapered_rect, lambda f: Tag(f, "end"), _taper_end),
    Case("taper.side[+u]", tapered_rect, lambda f: Tag(f, "side", key="+u"), _taper_side),
    Case("revolve.start", tube_revolve, lambda f: Tag(f, "start"), _revolve_start),
    Case("revolve.side[0]", tube_revolve, lambda f: Tag(f, "side", key=0), _revolve_annulus),
    Case("loft.end", rect_loft, lambda f: Tag(f, "end"), _loft_end),
    # OCCT makes it a B-spline; `sweeps.loft` rebuilds it as a plane (M2b Task 4), so it merges with a
    # coplanar face and a shell opens it at every size
    Case("loft.side[+u]", rect_loft, lambda f: Tag(f, "side", key="+u"), _loft_side, sweep=20),
    Case("split.below(end)", split_box, lambda f: Tag("cut_plane", "below", Tag(f, "end")), _split_piece,
         scope=lambda f: Tag(f, "end"), shell_opens=False, merges=False),
    Case("draft.faces", drafted_box, lambda f: Tag("draft", "faces"), _drafted),
)}


# --- assertions -----------------------------------------------------------------------------


def _faces(part, tag):
    return [k.face for k in resolve(part.table, tag)]


def _one(part, tag):
    return resolve(part.table, tag).one().face


def _valid(part):
    assert is_valid(part.shape)
    assert len(solids_of(part.shape)) == 1
    for key, tags in part.table.faces.items():
        assert tags, f"face at {centroid(key.face)} has no tags"


def _samples(face):
    props = BRepGProp_Face(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    for u, v in (((u0 + u1) / 2, (v0 + v1) / 2), (u0, v0), (u1, v1), (u0, v1), (u1, v0)):
        p, nv = gp_Pnt(), gp_Vec()
        props.Normal(u, v, p, nv)
        nv.Normalize()
        yield (p.X(), p.Y(), p.Z()), (nv.X(), nv.Y(), nv.Z())


def assert_on(face, f: Planar, dn: float = 0.0, normal=None, planar=True):
    """`face` faces `normal` (default f.n) and lies on f's plane moved `dn`
    along n, checked at sampled points (so a planar B-spline passes)."""
    if planar:
        assert is_planar(face)
    for p, nv in _samples(face):
        assert nv == pytest.approx(normal or f.n, abs=1e-7)
        assert dot(sub(p, f.origin), f.n) == pytest.approx(dn, abs=1e-6)


def _frame_box(feature, f: Planar, u0, v0, n0, du, dv, dn):
    """A box spanning [u0, u0+du] x [v0, v0+dv] x [n0, n0+dn] in f's frame."""
    from OCP.gp import gp_Ax2, gp_Dir
    corner = add(f.origin, scale(u0, f.u), scale(v0, f.v), scale(n0, f.n))
    return box(feature, du, dv, dn, frame=gp_Ax2(gp_Pnt(*corner), gp_Dir(*f.n), gp_Dir(*f.u)))


def _big(d: Dims) -> float:
    return 4 * max(d.w, d.d, d.h)


def _setup(case: Case, d: Dims):
    body = case.make("base", d)
    return body, case.tag("base"), case.face(d)


# --- the six planar scenarios -----------------------------------------------------------------


def run_survive_cut(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    tool = cylinder("hole", f.hole_r, 1 + f.dp, at=add(f.origin, f.n), axis=neg(f.n))
    part = cut(body, tool, "hole")
    _valid(part)
    face = _one(part, target)
    assert_on(face, f, planar=not case.bspline)
    assert precise_area(face) == pytest.approx(f.area - math.pi * f.hole_r**2, rel=1e-9)
    wall = _one(part, Tag("hole", "side"))
    assert not is_planar(wall)
    along = sub(centroid(wall), f.origin)
    assert (dot(along, f.u), dot(along, f.v)) == pytest.approx((0, 0), abs=1e-6)


def run_split(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    B = _big(d)
    part = cut(body, _frame_box("slot_tool", f, -B, -d.t / 2, -f.dp, 2 * B, d.t, f.dp + 1), "slot")
    _valid(part)
    pieces = resolve(part.table, target)
    assert len(pieces) == 2
    for key in pieces:
        assert_on(key.face, f, planar=not case.bspline)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'slot'"):
        pieces.one()


def run_delete(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    B = _big(d)
    part = cut(body, _frame_box("slab_tool", f, -B, -B, -f.dp, 2 * B, 2 * B, 2 * B), "slab")
    _valid(part)
    assert len(_faces(part, target)) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'slab'"):
        resolve(part.table, target).one()
    assert_on(_one(part, Tag("slab_tool", "bottom")), f, -f.dp)  # the slab's floor is the body's face now


def run_merge(case: Case, d: Dims):
    """A plate whose top lies in the face's plane and covers it: the union's
    face there is the plate's whole top, the role face merged into it."""
    body, target, f = _setup(case, d)
    B = _big(d)
    part = fuse(body, _frame_box("plate", f, -B, -B, -f.dp, 2 * B, 2 * B, f.dp), "join")
    _valid(part)
    face, top = _one(part, target), _faces(part, Tag("plate", "top"))
    if not case.merges:
        # `fuse` keeps the edge between a split face's pieces (M2b Task 5): the piece stays
        # its own face, the plate's top around it, never merged away
        assert any(face.IsSame(t) for t in top)
        assert_on(face, f)
        assert area(face) == pytest.approx(f.area, rel=1e-9)
        return
    if not case.bspline or len(top) == 1:
        assert len(top) == 1 and face.IsSame(top[0])
        assert_on(face, f)
        assert area(face) == pytest.approx(4 * B * B, rel=1e-6)
    else:
        # UnifySameDomain merges a loft's planar B-spline side with the plate's plane at
        # some sizes only: unmerged, the role keeps the face the plate's top overlaps
        # (tagged by both), never another one
        assert len(top) == 2 and any(face.IsSame(t) for t in top)
        assert_on(face, f, planar=False)
        assert precise_area(face) == pytest.approx(f.area, rel=1e-9)


def _scope_edges(case: Case, body):
    """The role's outer edges: all its source face's edges but the creases
    between its pieces."""
    tag = case.scope("base") if case.scope else case.tag("base")
    keys = list(resolve(body.table, tag))
    crease = []
    for i, a in enumerate(keys):
        crease += shared_edges([a], keys[i + 1:])
    return [e for e in edges_of_keys(keys) if not any(e.IsSame(c) for c in crease)]


def run_fillet(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    edges = _scope_edges(case, body)
    part = fillet(body, edges, d.r / 2, "round")
    _valid(part)
    face = _one(part, target)
    assert_on(face, f, planar=not case.bspline)
    assert area(face) == pytest.approx(f.inset_area("fillet", d.r / 2), rel=1e-6)
    assert len(_faces(part, Tag("round", "faces"))) >= len(edges)


def run_shell(case: Case, d: Dims):
    body, target, f = _setup(case, d)
    if not case.shell_opens:
        # OCCT's thick solid cannot open one piece of a split face (its coplanar sibling
        # kept; `no-effect`) or a loft's B-spline side (`no-effect` or `feature-failed` by
        # size): an error, never a wrong shell
        with pytest.raises(KernelOpError) as err:
            shell(body, resolve(body.table, target), d.t / 2, "shell")
        assert err.value.code in ("no-effect", "feature-failed")
        return
    part = shell(body, resolve(body.table, target), d.t / 2, "shell")
    _valid(part)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        resolve(part.table, target).one()
    rims = _faces(part, Tag("shell", "rim"))
    assert rims
    for rim in rims:
        assert_on(rim, f)
    assert sum(area(r) for r in rims) == pytest.approx(f.area - f.inset_area("shell", d.t / 2), rel=1e-6)


SCENARIOS = {
    "survive_cut": run_survive_cut,
    "split": run_split,
    "delete": run_delete,
    "merge": run_merge,
    "fillet": run_fillet,
    "shell": run_shell,
}


# --- the curved roles: a tapered circle's cone and a revolve's cylinder -----------------------


def _radius(d: Dims) -> float:
    return min(d.w, d.d) / 2


def tapered_circle(feature, d: Dims, z0=0.0, r=None, depth=None):
    frame = Frame((0.0, 0.0, z0), X, Y, Z)
    return sweeps.tapered_prism(feature, sketch_face("circle", {"r": r or _radius(d)}, frame), depth or _depth(d), TAPER)


def _cone_radius(d: Dims, z: float) -> float:
    return _radius(d) - z * T5


def assert_cone(face, d: Dims, dr: float = 0.0):
    """A cone about +z whose radius at height z is R − z·tan 5° + dr."""
    assert BRepAdaptor_Surface(face).GetType().name == "GeomAbs_Cone"
    for p, _ in _samples(face):
        assert math.hypot(p[0], p[1]) == pytest.approx(_cone_radius(d, p[2]) + dr, abs=1e-6)


def _cone_band(d: Dims, z0: float, z1: float) -> float:
    """The lateral area of the cone between heights z0 and z1."""
    return math.pi * (_cone_radius(d, z0) + _cone_radius(d, z1)) * (z1 - z0) / C5


def _tube(feature, r_out, r_in, z0, h):
    return cut(cylinder(feature, r_out, h, at=(0, 0, z0)), cylinder(f"{feature}_bore", r_in, h, at=(0, 0, z0)),
               f"{feature}_cut")


def _cylinder_of(face):
    s = BRepAdaptor_Surface(face)
    assert s.GetType().name == "GeomAbs_Cylinder"
    c = s.Cylinder()
    d = c.Axis().Direction()
    return (d.X(), d.Y(), d.Z()), c.Radius()


CONE = Tag("base", "side")


def cone_survive_cut(d: Dims):
    body, R, h = tapered_circle("base", d), _radius(d), _depth(d)
    part = cut(body, cylinder("hole", d.r, 2 * R + 2, at=(0, -R - 1, h / 2), axis=Y), "hole")
    _valid(part)
    side = _one(part, CONE)
    assert_cone(side, d)
    assert area(side) < _cone_band(d, 0, h)
    axis, r = _cylinder_of(_one(part, Tag("hole", "side")))
    assert r == pytest.approx(d.r) and axis == pytest.approx(Y, abs=1e-9)


def cone_split(d: Dims):
    body, R, h = tapered_circle("base", d), _radius(d), _depth(d)
    z0 = (h - d.t) / 2
    part = cut(body, _tube("groove", R + 1, R / 2, z0, d.t), "groove")
    _valid(part)
    sides = _faces(part, CONE)
    assert len(sides) == 2
    for s in sides:
        assert_cone(s, d)
    assert sum(area(s) for s in sides) == pytest.approx(_cone_band(d, 0, z0) + _cone_band(d, z0 + d.t, h), rel=1e-6)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'groove'"):
        resolve(part.table, CONE).one()


def cone_delete(d: Dims):
    body, R, h = tapered_circle("base", d), _radius(d), _depth(d)
    r_in = _cone_radius(d, h) / 2
    part = cut(body, _tube("trim", R + 1, r_in, -1, h + 2), "trim")
    _valid(part)
    assert len(_faces(part, CONE)) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'trim'"):
        resolve(part.table, CONE).one()
    assert _cylinder_of(_one(part, Tag("trim_bore", "side")))[1] == pytest.approx(r_in)


def cone_merge(d: Dims):
    """A second tapered circle stacked on the first, on the same cone: one
    side, the whole taller frustum's."""
    body, h = tapered_circle("base", d), _depth(d)
    part = fuse(body, tapered_circle("b", d, z0=h, r=_cone_radius(d, h), depth=h / 2), "join")
    _valid(part)
    a, b = _one(part, CONE), _one(part, Tag("b", "side"))
    assert a.IsSame(b)
    assert_cone(a, d)
    assert area(a) == pytest.approx(_cone_band(d, 0, 1.5 * h), rel=1e-6)


def cone_fillet(d: Dims):
    """Both rims rounded: at the foot the interior angle is 85deg, at the
    top 95deg; each contact line lies r·cot(θ/2) along the cone from its rim."""
    body, h = tapered_circle("base", d), _depth(d)
    r = d.r / 2
    part = fillet(body, edges_of_keys(resolve(body.table, CONE)), r, "round")
    _valid(part)
    side = _one(part, CONE)
    assert_cone(side, d)
    s0, s1 = r / math.tan(math.radians(85) / 2), h / C5 - r / math.tan(math.radians(95) / 2)
    assert area(side) == pytest.approx(_cone_band(d, s0 * C5, s1 * C5), rel=1e-6)
    assert len(_faces(part, Tag("round", "faces"))) == 2
    assert area(_one(part, Tag("base", "start"))) == pytest.approx(math.pi * (_radius(d) - s0) ** 2, rel=1e-6)
    top = _cone_radius(d, h) - r / math.tan(math.radians(95) / 2)
    assert area(_one(part, Tag("base", "end"))) == pytest.approx(math.pi * top**2, rel=1e-6)


def cone_shell(d: Dims):
    """Open at `end`: the side survives, and the inner face offset from it
    is the cone moved t in, so t/cos 5° less in radius at every height."""
    body = tapered_circle("base", d)
    t = d.t / 2
    part = shell(body, resolve(body.table, Tag("base", "end")), t, "shell")
    _valid(part)
    assert_cone(_one(part, CONE), d)
    assert_cone(_one(part, Tag("shell", "inner", CONE)), d, dr=-t / C5)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        resolve(part.table, Tag("base", "end")).one()


CYLINDER = Tag("base", "side", key=1)


def assert_quarter_cylinder(face, R):
    axis, r = _cylinder_of(face)
    assert r == pytest.approx(R) and abs(axis[2]) == pytest.approx(1.0)
    for p, _ in _samples(face):
        assert math.hypot(p[0], p[1]) == pytest.approx(R, abs=1e-6)
        assert p[0] >= -1e-7 and p[1] >= -1e-7


def cyl_survive_cut(d: Dims):
    body = tube_revolve("base", d)
    a, b = _radii(d)
    r = min(d.r, (b - a) / 4, d.h / 4)
    radial = (math.sqrt(0.5), math.sqrt(0.5), 0.0)
    part = cut(body, cylinder("hole", r, 1 + (b - a) / 2, at=add(scale(b + 1, radial), (0, 0, d.h / 2)), axis=neg(radial)), "hole")
    _valid(part)
    side = _one(part, CYLINDER)
    assert_quarter_cylinder(side, b)
    assert precise_area(side) == pytest.approx(math.pi / 2 * b * d.h - _saddle(b, r), rel=1e-9)
    axis, rh = _cylinder_of(_one(part, Tag("hole", "side")))
    assert rh == pytest.approx(r) and tuple(abs(c) for c in axis) == pytest.approx((math.sqrt(0.5),) * 2 + (0,), abs=1e-9)


def precise_area(face) -> float:
    """The face's area by adaptive integration (`faces.area`'s default
    Gauss rule is good to about 1e-5 on a face bounded by intersection curves)."""
    from OCP.BRepGProp import BRepGProp
    from OCP.GProp import GProp_GProps
    props = GProp_GProps()
    BRepGProp.SurfaceProperties_s(face, props, 1e-9)
    return props.Mass()


def _saddle(R, r):
    """The area a radial hole of radius r removes from a cylinder of radius
    R: at height ζ from the hole's axis the hole spans the angle
    ±asin(sqrt(r² − ζ²)/R), so the area is ∫ 2R·asin(sqrt(r² − ζ²)/R) dζ
    over |ζ| ≤ r; with ζ = r·sin φ the integrand is smooth (Simpson)."""
    n = 400
    h = math.pi / n
    f = lambda phi: 2 * R * math.asin(r * math.cos(phi) / R) * r * math.cos(phi)  # noqa: E731
    return h / 3 * (f(-math.pi / 2) + f(math.pi / 2)
                    + sum((4 if i % 2 else 2) * f(-math.pi / 2 + i * h) for i in range(1, n)))


def cyl_split(d: Dims):
    body = tube_revolve("base", d)
    a, b = _radii(d)
    part = cut(body, _tube("groove", b + 1, (a + b) / 2, (d.h - d.t) / 2, d.t), "groove")
    _valid(part)
    sides = _faces(part, CYLINDER)
    assert len(sides) == 2
    for s in sides:
        assert_quarter_cylinder(s, b)
    assert sum(area(s) for s in sides) == pytest.approx(math.pi / 2 * b * (d.h - d.t), rel=1e-6)
    with pytest.raises(ReferenceCardinalityError, match=r"split by 'groove'"):
        resolve(part.table, CYLINDER).one()


def cyl_delete(d: Dims):
    body = tube_revolve("base", d)
    a, b = _radii(d)
    part = cut(body, _tube("trim", b + 1, (a + b) / 2, -1, d.h + 2), "trim")
    _valid(part)
    assert len(_faces(part, CYLINDER)) == 0
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'trim'"):
        resolve(part.table, CYLINDER).one()
    assert_quarter_cylinder(_one(part, Tag("trim_bore", "side")), (a + b) / 2)


def cyl_merge(d: Dims):
    body = tube_revolve("base", d)
    a, b = _radii(d)
    part = fuse(body, tube_revolve("b", d, z0=d.h), "join")
    _valid(part)
    s, t = _one(part, CYLINDER), _one(part, Tag("b", "side", key=1))
    assert s.IsSame(t)
    assert_quarter_cylinder(s, b)
    assert area(s) == pytest.approx(math.pi / 2 * b * 2 * d.h, rel=1e-6)


def cyl_fillet(d: Dims):
    """Its 4 edges rounded (all right angles): the arcs leave z in [r, h−r];
    along the straight edges the ball's centre is r from the plane and r
    inside the cylinder, so the contact lies at the angle asin(r / (R − r))."""
    body = tube_revolve("base", d)
    a, b = _radii(d)
    r = min(d.r, (b - a) / 4)
    part = fillet(body, edges_of_keys(resolve(body.table, CYLINDER)), r, "round")
    _valid(part)
    side = _one(part, CYLINDER)
    assert_quarter_cylinder(side, b)
    assert area(side) == pytest.approx(b * (math.pi / 2 - 2 * math.asin(r / (b - r))) * (d.h - 2 * r), rel=1e-6)
    assert len(_faces(part, Tag("round", "faces"))) == 4


def cyl_shell(d: Dims):
    """Open at `end` (the plane x = 0): the side survives, and the inner
    face offset from it is the cylinder R − t."""
    body = tube_revolve("base", d)
    a, b = _radii(d)
    t = min(d.t, (b - a) / 4)
    part = shell(body, resolve(body.table, Tag("base", "end")), t, "shell")
    _valid(part)
    assert_quarter_cylinder(_one(part, CYLINDER), b)
    assert _cylinder_of(_one(part, Tag("shell", "inner", CYLINDER)))[1] == pytest.approx(b - t)
    with pytest.raises(ReferenceCardinalityError, match=r"consumed by 'shell'"):
        resolve(part.table, Tag("base", "end")).one()


CURVED = {
    "taper_circle.side": {
        "survive_cut": cone_survive_cut, "split": cone_split, "delete": cone_delete,
        "merge": cone_merge, "fillet": cone_fillet, "shell": cone_shell,
    },
    "revolve.side[1]": {
        "survive_cut": cyl_survive_cut, "split": cyl_split, "delete": cyl_delete,
        "merge": cyl_merge, "fillet": cyl_fillet, "shell": cyl_shell,
    },
}

ALL_CASES = [*CASES, *CURVED]

# Dimension sets per case in the normal suite: the scale-sensitive roles (the
# loft's B-spline side, the cone, the cylinder) all 20; the others 5.
SWEEPS = {**{name: c.sweep for name, c in CASES.items()}, **{name: 20 for name in CURVED}}


def run(case_name: str, scenario: str, d: Dims):
    if case_name in CURVED:
        CURVED[case_name][scenario](d)
    else:
        SCENARIOS[scenario](CASES[case_name], d)
