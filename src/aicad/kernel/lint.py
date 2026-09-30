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
from dataclasses import replace

from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepClass3d import BRepClass3d_SolidClassifier
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepTools import BRepTools
from OCP.gp import gp_Ax3, gp_Dir, gp_Pnt, gp_Trsf
from OCP.TopAbs import TopAbs_IN, TopAbs_REVERSED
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


def _outward_normal(face) -> Vec | None:
    """Planar faces: the plane normal. Curved faces: the surface normal at
    the UV mid-point, flipped for a reversed face. None if undefined there."""
    if is_planar(face):
        return plane_normal(face)
    umin, umax, vmin, vmax = BRepTools.UVBounds_s(face)
    props = BRepLProp_SLProps(BRepAdaptor_Surface(face), (umin + umax) / 2, (vmin + vmax) / 2, 1, _EPS)
    if not props.IsNormalDefined():
        return None
    d = props.Normal()
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    return (sign * d.X(), sign * d.Y(), sign * d.Z())


def overhangs(shape, direction, limit: float):
    """Yield `(angle_deg, face)` for every face of `shape` whose outward
    normal points down (against `direction`) more than `limit` degrees from
    vertical, and whose lowest point is above the body's lowest point (so it
    is not resting on the plate). The angle is asin(-n.d): 0deg for a
    vertical wall, 90deg for a flat ceiling. A negative `limit` yields every
    downward face off the plate.

    Limits (v1): one normal per face (a curved face uses its UV mid-point
    normal, so the steep bottom of a fillet can pass); bridges, supports,
    and the body's orientation on the plate are not modelled; each body is
    checked on its own plate."""
    d = _unit(direction)
    loc = _to_local(d, _basis(d)[0])
    floor = _tight_bounds(shape, loc)[2]
    for face in faces_of(shape):
        n = _outward_normal(face)
        if n is None:
            continue
        down = -_dot(n, d)
        if down <= 0:
            continue
        angle = math.degrees(math.asin(min(1.0, down)))
        if angle <= limit + _ANGLE_EPS:
            continue
        if _tight_bounds(face, loc)[2] - floor <= _EPS:
            continue  # on the build plate
        yield angle, face


def _overhang(shape, part: Part, name, source, profile: Profile) -> list[Diagnostic]:
    """`potential-overhang` warnings: every face `overhangs` finds past
    `max_overhang` along `print_direction`."""
    diags = []
    for angle, face in overhangs(shape, profile.print_direction, profile.max_overhang.value):
        measured = Quantity(angle, "angle")
        diags.append(_diag(
            WARNING, "potential-overhang", part,
            f"{name(face)} overhangs {measured} from vertical "
            f"(max {profile.max_overhang}; heuristic: ignores bridges/supports)",
            source(face), measured=measured, expected=Bound("<=", profile.max_overhang), location=centroid(face),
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
