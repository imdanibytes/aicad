"""The printing lints (spec §4.2, split out of `aicad.kernel.lint`): `thin-wall`, `potential-overhang` and
`exceeds-build-volume`, run on each FDM part's body as modelled.

All lengths are in mm, all reported points in world coordinates."""
from OCP.BRep import BRep_Tool
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepLProp import BRepLProp_SLProps
from OCP.BRepTools import BRepTools
from OCP.ElSLib import ElSLib
from OCP.GeomAbs import GeomAbs_Cone
from OCP.GeomAbs import GeomAbs_Cylinder
from OCP.GeomAbs import GeomAbs_Plane
from OCP.GeomAbs import GeomAbs_Sphere
from OCP.GeomAbs import GeomAbs_SurfaceOfExtrusion
from OCP.GeomAbs import GeomAbs_Torus
from OCP.IntTools import IntTools_FClass2d
from OCP.ShapeAnalysis import ShapeAnalysis_Surface
from OCP.TopExp import TopExp
from OCP.TopoDS import TopoDS
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopAbs import TopAbs_OUT
from OCP.TopAbs import TopAbs_REVERSED
from OCP.gp import gp_Dir
from OCP.gp import gp_Lin
from OCP.gp import gp_Pnt
from OCP.gp import gp_Pnt2d
from OCP.gp import gp_Vec
from aicad.core.part import Part
from aicad.core.units import Bound
from aicad.core.units import Quantity
from aicad.core.units import mm
from aicad.core.vec import cross as _cross
from aicad.core.vec import dot as _dot
from aicad.diagnostics import Diagnostic
from aicad.diagnostics import WARNING
from aicad.kernel.faces import FaceKey
from aicad.kernel.faces import area
from aicad.kernel.faces import centroid
from aicad.kernel.faces import faces_of
from aicad.kernel.faces import is_planar
from aicad.kernel.faces import plane_normal
from aicad.kernel.faces import SafeIntersector
from aicad.kernel.faces import ShapeMap
from aicad.kernel.lint_common import (Vec, _EPS, _OPPOSITE_BINS, _basis, diag, flags_of, _is_bridge_layer,
                                      _is_clamp_tooth, _is_clip_face, _mount_cut_of, _roof_span, tight_bounds,
                                      _to_local, _unit, _wide_roof_text)
from aicad.kernel.port_lints import _Classifier
from aicad.process import print_direction_of
from aicad.profile import Profile
from bisect import bisect_left
from bisect import bisect_right
from dataclasses import dataclass
from typing import NamedTuple
import math

import numpy as np


def thin_walls(shape, limit: float, reach: float | None = None):
    """Yield `(thickness_mm, face_a, face_b, midpoint)` for every wall of
    `shape` thinner than `limit` mm (`math.inf` finds every flat one; the
    rays read walls thinner than `reach`, `limit` when not given).

    Heuristic: two planar faces with opposite outward normals that face
    *away* from each other (so the material lies between them), closer than
    `limit` along the normal, whose projections onto the shared plane
    overlap. Faces facing each other across a gap are a slot, not a wall.

    The overlap test uses each face's axis-aligned 2D bounding box in the
    plane's (u, v) frame, not the true face outlines, so an L-shaped or
    holed face can overlap on paper only; a point halfway between the planes
    inside the overlap must lie inside the solid (its centre, else the first
    of a grid over it that does: a plate with a hole at its centre is still a
    wall), which filters most of those. Every other wall is read by rays
    from every face (`ray_walls`): a pin, a tube's wall, a hole's sliver to
    an edge, a knife edge, a plate whose holes hide every grid point.

    Cost: faces are grouped by normal and, within an opposite pair of
    groups, matched through a sorted plane offset, so only faces already
    within `limit` of each other are compared: O(n log n + k). One solid
    classifier is loaded for every midpoint (loading one per wall cost 12s
    over a 12 x 12 grid of pockets measured with `math.inf`)."""
    classifier = None
    found: dict[frozenset, float] = {}  # each flat pair read -> its thickness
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
                x0, y0, _z0, x1, y1, _z1 = tight_bounds(face, loc)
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
                mw = (w_a + w_b) / 2
                if classifier is None:
                    classifier = _Classifier(shape)
                # the overlap's centre first, then a grid over it: a hole at the centre (a plate with a bore) leaves
                # the wall round it, which the first point inside the solid finds
                for mu, mv in _overlap_points(ox0, oy0, ox1, oy1):
                    mid = tuple(mu * a + mv * b + mw * c for a, b, c in zip(u, v, axis))
                    if classifier.inside(mid):
                        found[frozenset((FaceKey(face_a), FaceKey(face_b)))] = w_a - w_b
                        yield w_a - w_b, face_a, face_b, mid
                        break
    yield from ray_walls(shape, limit if reach is None else min(limit, reach), skip=found)


OVERLAP_GRID = 9  # points a side of the grid `thin_walls` tries over two faces' overlap when its centre is a hole


def _overlap_points(x0: float, y0: float, x1: float, y1: float):
    """The overlap box's centre, then an `OVERLAP_GRID`-square grid inside it (each cell's centre), nearest the centre
    first."""
    yield (x0 + x1) / 2, (y0 + y1) / 2
    n = OVERLAP_GRID
    cells = [((x0 + (x1 - x0) * (i + 0.5) / n), (y0 + (y1 - y0) * (j + 0.5) / n)) for i in range(n) for j in range(n)]
    cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
    yield from sorted(cells, key=lambda p: ((p[0] - cx) ** 2 + (p[1] - cy) ** 2, p))


# Walls the flat-face pairing cannot see (a pin, a tube's wall, a hole's sliver to the edge, a knife edge, a plate
# whose holes hide the pair's one sample point), read by rays: each face is sampled on a grid of `RAY_GRID` x
# `RAY_GRID` points over its own (u, v) bounds, inset from them, and a ray from each point inward along its normal
# meets the face where it leaves the material. The two faces make a wall when their outward normals there are within
# `WALL_ANGLE` of opposite (material between faces that face away from each other): a sharp edge's two faces meet at
# more than that (a 60deg thread flank, a chamfer, a box's square corner), a wedge narrower than it is a knife edge
# and reads thin. A face's thinnest sample is then refined by `RAY_REFINE` halvings of the grid's step about it, so a
# hole's thinnest point between two samples is found to within about 1% of the hole's circumference.
RAY_GRID = 5
RAY_REFINE = 6
WALL_ANGLE = 30.0  # deg


def ray_walls(shape, limit: float, skip=None):
    """Yield `(thickness_mm, face_a, face_b, midpoint)` for each pair of faces with a wall between them thinner than
    `limit` mm read by rays (see `RAY_GRID`), the thinnest point found on each pair, leaving out the pairs in `skip`
    (frozensets of two `FaceKey`s, each to its thickness: the flat-face pairs `thin_walls` measured exactly) and a
    wall that only carries one on past an edge (`_continues`: a fillet's face at the base's thickness)."""
    skip = skip or {}
    rays = None
    cos_wall = math.cos(math.radians(WALL_ANGLE))
    reach = limit if math.isfinite(limit) else 1e9
    best: dict[frozenset, tuple] = {}
    surfaces: dict = {}  # FaceKey -> its BRepAdaptor_Surface, made once

    def outward(face, surface, u, v):
        props = BRepLProp_SLProps(surface, u, v, 1, 1e-9)
        if not props.IsNormalDefined():
            return None, None
        n, p = props.Normal(), props.Value()
        sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        return (sign * n.X(), sign * n.Y(), sign * n.Z()), (p.X(), p.Y(), p.Z())

    def wall_at(face, surface, inside, u, v):
        """The wall under (u, v) of `face`: `(thickness, other face, midpoint)`, or None."""
        if inside.Perform(gp_Pnt2d(u, v)) == TopAbs_OUT:
            return None
        n, p = outward(face, surface, u, v)
        if n is None:
            return None
        rays.Perform(gp_Lin(gp_Pnt(*p), gp_Dir(-n[0], -n[1], -n[2])), _RAY_START, reach)
        if not rays.IsDone() or rays.NbPnt() == 0:
            return None
        i = min(range(1, rays.NbPnt() + 1), key=rays.WParameter)
        w, other = rays.WParameter(i), rays.Face(i)
        key = FaceKey(other)
        if key not in surfaces:
            surfaces[key] = BRepAdaptor_Surface(other)
        m, _ = outward(other, surfaces[key], rays.UParameter(i), rays.VParameter(i))
        if m is None or _dot(n, m) > -cos_wall:
            return None  # the faces meet at an edge, or the ray left by a side: no wall
        return w, other, tuple(p[k] - n[k] * w / 2 for k in range(3))

    faces = [f for f in faces_of(shape) if area(f) > _EPS]
    edges = _face_edges(shape)
    for face in _ray_faces(faces, reach, cos_wall, skip):
        if rays is None:
            rays = SafeIntersector()
            rays.Load(shape, 1e-7)
        surface = BRepAdaptor_Surface(face)
        u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
        inside = IntTools_FClass2d(face, 1e-7)
        du, dv = (u1 - u0) / RAY_GRID, (v1 - v0) / RAY_GRID
        found: dict = {}  # the face each sample's ray leaves by -> the thinnest (thickness, other, mid, u, v) there
        for i in range(RAY_GRID):
            for j in range(RAY_GRID):
                u, v = u0 + (i + 0.5) * du, v0 + (j + 0.5) * dv
                wall = wall_at(face, surface, inside, u, v)
                if wall is None:
                    continue
                to = FaceKey(wall[1])
                if to != FaceKey(face) and _cusp(edges, face, wall[1], cos_wall):
                    continue  # faces meeting at a sharp edge: how thin the material gets toward it is the edge's angle
                if to not in found or wall[0] < found[to][0]:
                    found[to] = (*wall, u, v)
        for to, start in found.items():
            key = frozenset((FaceKey(face), to))
            if key in skip or start[0] >= limit + _REFINE_SLACK * math.hypot(*_steps(surface, du, dv)):
                continue  # a wall the samples read well over the limit is not refined
            thickness, other, mid = _refined(start, lambda u, v: wall_at(face, surface, inside, u, v), to,
                                             (u0, u1, v0, v1), (du / 2, dv / 2))
            if thickness >= limit - _EPS:
                continue  # a wall at the limit is not under it (as the flat pairs read it)
            if key not in best or thickness < best[key][0]:
                best[key] = (thickness, face, other, mid)
    by_key = {FaceKey(f): f for f in faces_of(shape)}
    walls = dict(skip)  # the walls yielded so far, and the flat pairs, each to its thickness
    for key in sorted(best, key=lambda k: best[k][0]):
        if not _continues(key, best[key][0], walls, edges, by_key):
            walls[key] = best[key][0]
            yield best[key]


_RAY_START = 1e-5  # mm: a ray starts this far along itself, past its own face


def _continues(key, thickness: float, walls: dict, edges, by_key: dict) -> bool:
    """Whether the wall between the two faces of `key` is one of `walls` carried on past an edge: the two walls share
    a face, their other faces share an edge and it is no thinner (a fillet's face running on from a base's top reads
    the base's thickness at their edge, and thicker past it)."""
    for other, t in walls.items():
        common = key & other
        if len(common) != 1 or thickness < t - _EPS:
            continue
        (mine,), (theirs,) = key - common, other - common
        a, b = by_key.get(mine), by_key.get(theirs)
        if a is not None and b is not None and edges(a).keys() & edges(b).keys():
            return True
    return False


def _face_edges(shape):
    """`edges(face)`: `{index: edge}` of `face`'s edges, by their index among `shape`'s, made once a face."""
    index = ShapeMap()
    TopExp.MapShapes_s(shape, TopAbs_EDGE, index)
    made: dict = {}

    def edges(face) -> dict:
        key = FaceKey(face)
        if key not in made:
            own = ShapeMap()
            TopExp.MapShapes_s(face, TopAbs_EDGE, own)
            made[key] = {index.FindIndex(own.FindKey(i)): TopoDS.Edge(own.FindKey(i)) for i in range(1, own.Extent() + 1)}
        return made[key]

    return edges


def _cusp(edges, face_a, face_b, cos_wall: float) -> bool:
    """Whether `face_a` and `face_b` share an edge along which they meet at a sharp edge or a cusp (their outward
    normals at its middle within the wall angle of opposite: a slot's round end tangent to a side, a knife edge with
    no face of its own), not where one runs on smoothly into the other (a pin's two halves)."""
    shared = edges(face_a).keys() & edges(face_b).keys()
    for i in shared:
        curve = BRepAdaptor_Curve(edges(face_a)[i])
        p = curve.Value((curve.FirstParameter() + curve.LastParameter()) / 2)
        normals = []
        for face in (face_a, face_b):
            uv = ShapeAnalysis_Surface(BRep_Tool.Surface_s(face)).ValueOfUV(p, 1e-7)
            props = BRepLProp_SLProps(BRepAdaptor_Surface(face), uv.X(), uv.Y(), 1, 1e-9)
            if not props.IsNormalDefined():
                break
            d, sign = props.Normal(), (-1.0 if face.Orientation() == TopAbs_REVERSED else 1.0)
            normals.append((sign * d.X(), sign * d.Y(), sign * d.Z()))
        if len(normals) == 2 and _dot(*normals) <= -cos_wall:
            return True
    return False


def _ray_faces(faces: list, reach: float, cos_wall: float, skip) -> list:
    """The faces of `faces` a wall thinner than `reach` could start from: those with another face whose box lies
    within `reach` of theirs (or itself, a curved face less than `reach` across) and that faces away from them somewhere (two outward normals within the wall angle of
    opposite: a flat face's one normal, a curved face's normals sampled on a `_CONE_GRID` grid, with `_CONE_SLACK`
    for the angle between its samples), unless `skip` holds the pair (two flat faces measured exactly). A plate
    thicker than `reach`, a box or a hole square to a plate casts no ray."""
    n = len(faces)
    if n < 2:
        return []
    lo, hi = np.empty((n, 3)), np.empty((n, 3))
    normals, flat = [], np.zeros(n, dtype=bool)
    for i, f in enumerate(faces):
        x0, y0, z0, x1, y1, z1 = tight_bounds(f)
        lo[i], hi[i] = (x0, y0, z0), (x1, y1, z1)
        flat[i] = is_planar(f)
        normals.append(np.array([plane_normal(f)]) if flat[i] else _normal_samples(f))
    gap = np.sqrt((np.maximum(0.0, np.maximum(lo[:, None, :] - hi[None, :, :], lo[None, :, :] - hi[:, None, :])) ** 2)
                  .sum(axis=2))
    keys = [FaceKey(f) for f in faces]
    starts = np.zeros(n, dtype=bool)
    for i, j in zip(*np.nonzero(np.triu(gap < reach, 1))):
        if starts[i] and starts[j]:
            continue
        if flat[i] and flat[j] and frozenset((keys[i], keys[j])) in skip:
            continue
        slack = 0.0 if flat[i] and flat[j] else _CONE_SLACK
        if len(normals[i]) and len(normals[j]) and \
                (normals[i] @ normals[j].T).min() <= -math.cos(math.radians(min(90.0, WALL_ANGLE + slack))) + 1e-9:
            starts[i] = starts[j] = True
    for i in np.flatnonzero(~flat & ~starts):  # a curved face round a thin core: a pin, a ball, a rod's side
        if (hi[i] - lo[i]).min() < reach and len(normals[i]) and \
                (normals[i] @ normals[i].T).min() <= -math.cos(math.radians(WALL_ANGLE + _CONE_SLACK)):
            starts[i] = True
    return [faces[i] for i in np.flatnonzero(starts)]


_CONE_GRID = 9  # a curved face's normals are sampled on this many points along u and along v
_CONE_SLACK = 25.0  # deg: added to the wall angle for a curved face, for the angle between its sampled normals


def _normal_samples(face) -> np.ndarray:
    """Outward unit normals of `face` on a `_CONE_GRID` grid over its (u, v) bounds (trimmed or not: a superset)."""
    surface = BRepAdaptor_Surface(face)
    u0, u1, v0, v1 = BRepTools.UVBounds_s(face)
    sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
    out = []
    for i in range(_CONE_GRID):
        for j in range(_CONE_GRID):
            u = u0 + (u1 - u0) * i / (_CONE_GRID - 1)
            v = v0 + (v1 - v0) * j / (_CONE_GRID - 1)
            props = BRepLProp_SLProps(surface, u, v, 1, 1e-9)
            if props.IsNormalDefined():
                d = props.Normal()
                out.append((sign * d.X(), sign * d.Y(), sign * d.Z()))
    return np.array(out).reshape(-1, 3)
_REFINE_SLACK = 1.0  # a sampled wall is refined when under the limit plus this many sample spacings (in mm)


def _steps(surface, du: float, dv: float) -> tuple[float, float]:
    """The grid's step in mm along u and v at the surface's middle: (du, dv) in mm, from its first derivatives."""
    u = (surface.FirstUParameter() + surface.LastUParameter()) / 2
    v = (surface.FirstVParameter() + surface.LastVParameter()) / 2
    if not all(map(math.isfinite, (u, v))):
        return du, dv
    p, d1u, d1v = gp_Pnt(), gp_Vec(), gp_Vec()
    surface.D1(u, v, p, d1u, d1v)
    return d1u.Magnitude() * du, d1v.Magnitude() * dv


def _refined(start: tuple, wall_at, to: FaceKey, bounds: tuple, steps: tuple) -> tuple:
    """`(thickness, other, mid)`: the thinnest wall to the face `to` found from the sample `start`, `(thickness,
    other, mid, u, v)`, by `RAY_REFINE` halvings of `steps` about it in (u, v), within `bounds` (u0, u1, v0, v1)."""
    u0, u1, v0, v1 = bounds
    best, (step_u, step_v) = start, steps
    for _ in range(RAY_REFINE):
        moved = True
        while moved:
            moved = False
            for su, sv in ((step_u, 0), (-step_u, 0), (0, step_v), (0, -step_v)):
                u, v = best[3] + su, best[4] + sv
                if not (u0 <= u <= u1 and v0 <= v <= v1):
                    continue
                wall = wall_at(u, v)
                if wall is not None and FaceKey(wall[1]) == to and wall[0] < best[0] - _EPS:
                    best, moved = (*wall, u, v), True
        step_u, step_v = step_u / 2, step_v / 2
    return best[:3]


def _thin_wall(shape, part: Part, name, source, profile: Profile) -> list[Diagnostic]:
    """`thin-wall` warnings: every wall `thin_walls` finds under `min_wall`, but a nut trap's sacrificial bridge
    (D1) and a belt clamp's ridge (G2b)."""
    diags = []
    for thickness, face_a, face_b, mid in thin_walls(shape, profile.settings("fdm").min_wall.value):
        if _is_bridge_layer(source, face_a, face_b) or _is_clamp_tooth(source, face_a, face_b):
            continue  # D1: a nut trap's sacrificial bridge is one layer on purpose; G2b: a clamp's ridge a tooth's size
        sep = thickness * mm
        diags.append(diag(
            WARNING, "thin-wall", part,
            f"wall between {name(face_a)} and {name(face_b)} is {sep} thick "
            f"(min {profile.settings("fdm").min_wall}; {_wall_reading(face_a, face_b)})",
            source(face_a, face_b), measured=sep, expected=Bound(">=", profile.settings("fdm").min_wall), location=mid,
            flags=flags_of(source, face_a, face_b),
        ))
    return diags


def _wall_reading(face_a, face_b) -> str:
    """How a wall was read, for its message: two flat faces paired exactly, else rays across it."""
    return "heuristic: opposite flat faces" if is_planar(face_a) and is_planar(face_b) else "read by rays across it"


# deg: a face overhangs only where it is steeper than max_overhang by more than this. The lint and the
# max_overhang() check share it, so they cannot disagree at the limit; a teardrop's arc, which ends
# exactly at 45deg, is not flagged on sampling noise.
OVERHANG_MARGIN = 1e-3


_GRID = 17  # samples along each of a sampled face's u and v


_BISECT = 40  # halvings to find where a sampled face's downward part ends


_DOWN_EPS = 1e-9  # a normal this close to horizontal does not face down


# The build plate. Heights are measured along the print direction from the body's lowest point.
# - `plate` (an `overhangs` argument, the profile's `[fdm] layer_height`): a planar or freeform face
#   lying all within it of the plate is skipped, being squashed into the first layer (a 0.2mm-tall
#   bottom chamfer). A face rising higher from the plate, at a tilt, is judged.
# - `_PLATE_EPS`: float noise. A sampled curved face's point this close to the plate is held up by it.
#   Tiny, so that a round resting on the plate reads its true steepest angle (90deg) and width just
#   above it: the angle off the plate goes as the square root of the height (an 8mm round at 1e-6mm
#   reads 89.97deg and 7.996mm across).
# - A convex round underside is exempt only when it reaches the plate (its lowest steep point within
#   `plate` of it) and every steep point of it lies within its own radius of the plate (`_judged`).
_PLATE_EPS = 1e-12


_FLAT_CURVATURE = 1e-6  # 1/mm: a face curving less than this has no round top: it is judged as a plane


# Surfaces measured analytically. A cylinder and a cone turn their normal with u alone (`_turning`);
# a cylinder, a sphere and a torus's tube curve the same all round, so they are rounds. A cone is a
# straight-line overhang: judged by its angle alone, never a round top.
_KINDS = {GeomAbs_Cylinder: "cylinder", GeomAbs_Cone: "cone", GeomAbs_Sphere: "sphere", GeomAbs_Torus: "torus"}


@dataclass(frozen=True)
class Overhang:
    """A face found by `overhangs`: its steepest `angle` from vertical (deg),
    and where (`location`: the steepest point of a curved face, a planar
    face's centroid). A round's `width` is its width across its
    downward-facing part (mm), `concave` whether it is a round top (a hole's
    roof, True) or a round underside (a ball's, False), and, for a round
    underside, `on_plate` whether it rises from the build plate, like a
    bottom edge's round: its lowest steep point within the first layer
    (`plate`) of the plate, and every steep point of it within its radius
    of the plate.
    All None for a face that is not a round: a planar face, a cone, or a
    freeform face too flat or not curving one way."""

    angle: float
    face: object
    location: Vec
    width: float | None = None
    concave: bool | None = None
    on_plate: bool | None = None


class _Steep(NamedTuple):
    """A curved face's steepest point, and what measuring its round needs."""

    angle: float  # deg from vertical at its steepest point
    face: object
    u: float  # the steepest point's parameters
    v: float
    point: Vec  # the steepest point
    sampler: "_Sampler"
    kind: str  # "cylinder", "cone", "sphere", "torus", or "free"
    points: list | None  # points spanning its steep downward-facing parts; None: none sampled
    curvatures: list  # a freeform face's signed curvature across, at each steep sample
    steep: list  # its points steeper than the limit: samples, the climbed point, closed-form extremes


class _Sampler:
    """A curved face's outward normal and down component at (u, v), over
    its UV bounds. `normal` reads the surface anywhere; `at` only on the
    face and off the build plate (at most `floor` along `d`: a point the
    plate holds up never overhangs)."""

    def __init__(self, face, adaptor, d: Vec, floor: float):
        self.face, self.adaptor, self.d, self.floor = face, adaptor, d, floor
        self.u0, self.u1, self.v0, self.v1 = BRepTools.UVBounds_s(face)
        self._classifier = None  # built on first use: the analytic paths rarely need it
        self.sign = -1.0 if face.Orientation() == TopAbs_REVERSED else 1.0
        a = adaptor
        self.wrap_u = a.IsUPeriodic() and abs(self.u1 - self.u0 - a.UPeriod()) < 1e-9
        self.wrap_v = a.IsVPeriodic() and abs(self.v1 - self.v0 - a.VPeriod()) < 1e-9
        self._p, self._du, self._dv = gp_Pnt(), gp_Vec(), gp_Vec()

    def on_face(self, u: float, v: float) -> bool:
        if self._classifier is None:
            self._classifier = IntTools_FClass2d(self.face, _EPS)
        return self._classifier.Perform(gp_Pnt2d(u, v)) != TopAbs_OUT

    def normal(self, u: float, v: float):
        """`(down, angle_deg, point, n)` at (u, v) on the surface, None where
        the normal is undefined (a sphere's pole). `down` is -n.d; the angle
        from vertical is taken from n's down and horizontal parts, so it
        stays exact near 90deg."""
        p, du, dv = self._p, self._du, self._dv
        self.adaptor.D1(u, v, p, du, dv)
        n = du.Crossed(dv)
        size = n.Magnitude()
        if size < 1e-12:
            return None
        k = self.sign / size
        n = (n.X() * k, n.Y() * k, n.Z() * k)
        down = -_dot(n, self.d)
        h = tuple(c + down * e for c, e in zip(n, self.d))  # n's horizontal part
        return down, math.degrees(math.atan2(down, math.sqrt(_dot(h, h)))), (p.X(), p.Y(), p.Z()), n

    def height(self, point: Vec) -> float:
        return _dot(point, self.d) - self.floor

    def at(self, u: float, v: float):
        """`normal(u, v)`, or None off the face or on the plate."""
        if not self.on_face(u, v):
            return None
        s = self.normal(u, v)
        if s is None or self.height(s[2]) <= _PLATE_EPS:
            return None
        return s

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

    def steep_edge(self, inside: tuple, outside: tuple, steep_from: float):
        """The point where the steep part (steeper than `steep_from`) ends
        between grid points `inside` (steep) and `outside` (not, or off the
        face): bisected on the angle, like `edge_point`."""
        (ua, va), (ub, vb) = inside, outside
        best = None
        for _ in range(_BISECT):
            um, vm = (ua + ub) / 2, (va + vb) / 2
            s = self.at(um, vm)
            if s is not None and s[1] > steep_from:
                ua, va, best = um, vm, s
            else:
                ub, vb = um, vm
        return best

    def steep_edges(self, grid: dict, steep: set, steep_from: float) -> list:
        """The points where the steep part ends between each steep grid key
        in `steep` and its non-steep grid neighbours (across the seam of a
        closed face, from the seam's other copy): a steep region's highest
        point can lie between samples."""
        n = _GRID - 1
        out = []
        for i, j in steep:
            for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                si, sj = i, j
                if self.wrap_u and not 0 <= i + di <= n:
                    si = n - i  # column 0 is column n
                if self.wrap_v and not 0 <= j + dj <= n:
                    sj = n - j
                a, b = si + di, sj + dj
                if not (0 <= a <= n and 0 <= b <= n):
                    continue
                g = grid[a, b][2]
                if g is not None and g[1] > steep_from:
                    continue
                edge = self.steep_edge(grid[si, sj][:2], grid[a, b][:2], steep_from)
                if edge is not None:
                    out.append(edge[2])
        return out

    def curvature(self, u: float, v: float) -> float | None:
        """The principal curvature of larger size at (u, v), signed positive
        when the face bends toward its outward normal (concave: a hole's
        roof); None where it is undefined."""
        props = BRepLProp_SLProps(self.adaptor, u, v, 2, _EPS)
        if not props.IsCurvatureDefined():
            return None
        kmax, kmin = props.MaxCurvature(), props.MinCurvature()
        return self.sign * (kmax if abs(kmax) >= abs(kmin) else kmin)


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


def _canonical(d: Vec) -> Vec:
    """`d` or `-d`, whichever has its first non-zero coordinate positive."""
    return d if next(c for c in d if abs(c) > 1e-9) > 0 else tuple(-c for c in d)


def _axis(ax) -> tuple[Vec, Vec]:
    o, dd = ax.Location(), ax.Direction()
    return (o.X(), o.Y(), o.Z()), (dd.X(), dd.Y(), dd.Z())


def _surface_key(sampler: _Sampler):
    """Faces on one analytic surface (a hole's wall split in two by a later
    cut) share a key, so they are measured as one round; any other face is
    its own."""
    a = sampler.adaptor
    kind = a.GetType()

    def r(*xs):
        return tuple(round(x, 5) + 0.0 for x in xs)

    def line(ax):
        p, d = _axis(ax)
        d = _canonical(d)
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


def overhangs(shape, direction, limit: float, max_round: float, everything: bool = False, *, plate: float):
    """Yield an `Overhang` for every face of `shape` that faces down
    (against `direction`) more than `limit` degrees (plus `OVERHANG_MARGIN`)
    from vertical somewhere off the build plate, unless it is a round small
    enough to print. With `everything`, also every face that faces down
    less steeply (the `max_overhang()` check's steepest face): the lint and
    the check read the same faces, rounds and verdicts.

    A planar or freeform face lying on the plate (all of it within `plate`,
    the first layer's height, of the body's lowest height) is skipped; a
    face rising higher from the plate at a tilt is judged. The angle is
    asin(-n.d): 0deg for a vertical wall, 90deg for a flat ceiling.

    A planar face has one normal. A cylinder's or cone's normal turns with
    u alone, so its steepest point is found in closed form: a vertical
    cylinder never faces down, and only a face holding a steep u is looked
    at further. Any other curved face is sampled on a grid over its UV
    bounds (points off the face skipped) and climbed to its steepest point.

    A curved face steeper than `limit` that curves the same all round is a
    round: a cylinder, a sphere, a torus (across its tube) or a freeform
    face read at its flattest steep sample. Its downward-facing parts that
    are steeper than `limit` (on every face of the same surface, so a
    hole's wall split by a later cut is one round) are measured across it,
    no wider than its diameter: a cylinder across its axis, a torus across
    its tube, a sphere through its centre (`_sphere_width`: a ball its
    diameter, a box corner's eighth of a sphere its radius), a freeform face
    over the hull of its downward parts. A round top (concave) at most
    `max_round` across prints; a round underside (convex) that narrow prints
    only when it reaches the plate (its lowest steep point within `plate`
    of it) and every steep point of it (samples, where the steep part ends
    between samples, the climbed point, and a cylinder's, sphere's or
    torus's steep region's extreme heights in closed form) lies within its
    radius of the plate: a bottom edge's round (steep within 0.29r of the
    plate), a small ball on the bed. Anything higher, or hanging off the
    plate however little (a rod across a step, a ball on a short post), is
    judged like a planar underside, whatever is under it: conservative on
    purpose (a ball on a post, a peg, a bead along a wall, a curved rod's
    arms rising from the plate), the author can allow() it. A freeform
    round's radius is its smallest over its steep samples. A cone is a
    straight-line overhang: judged by its angle alone.

    Limits: a sampled face's downward part narrower than the grid's spacing
    can pass unseen; closed-form extremes use the face's UV box, not its
    trim (a trimmed-away point can make a round underside read higher than
    it is); bridges (a flat roof), supports, and the body's
    orientation on the plate are not modelled; each body is checked on its
    own plate."""
    d = _unit(direction)
    loc = _to_local(d, _basis(d)[0])
    floor = tight_bounds(shape, loc)[2]
    steep_from = limit + OVERHANG_MARGIN
    sin_steep = math.sin(math.radians(min(max(steep_from, -90.0), 90.0)))
    rounds: dict = {}  # surface key -> [_Steep]
    for face in faces_of(shape):
        adaptor = BRepAdaptor_Surface(face)
        kind = adaptor.GetType()
        if kind == GeomAbs_Plane:
            if tight_bounds(face, loc)[5] - floor <= plate + _EPS:
                continue  # lying on the build plate, in the first layer (a face rising higher is judged)
            down = -_dot(plane_normal(face), d)
            if down <= 0:
                continue
            angle = math.degrees(math.asin(min(1.0, down)))
            if angle > steep_from or everything:
                yield Overhang(angle, face, centroid(face))
            continue
        if kind == GeomAbs_SurfaceOfExtrusion and _along(adaptor, d):
            continue  # swept along the print direction (a gear's flank): its normal is horizontal everywhere
        kind = _KINDS.get(kind, "free")
        if kind == "free" and tight_bounds(face, loc)[5] - floor <= plate + _EPS:
            continue  # a freeform face lying on the build plate
        sampler = _Sampler(face, adaptor, d, floor)
        found = _turning(sampler, kind, sin_steep, everything) if kind in ("cylinder", "cone") else "sample"
        if found == "sample":
            found = _sampled(sampler, kind, steep_from, sin_steep, everything)
        if found is None:
            continue
        if found.angle > steep_from:
            rounds.setdefault(_surface_key(sampler), []).append(found)
        elif everything:
            yield Overhang(found.angle, face, found.point)
    # Faces on one surface are pooled under its key and judged as one round, even where the surface's
    # faces lie apart (a torus split into separate arcs): its steep points and width are taken over all of
    # them. Conservative by design: such a round may warn where each arc alone would pass.
    for parts in rounds.values():
        yield from _judged(parts, d, max_round, plate)


def _along(adaptor, d: Vec) -> bool:
    """Whether a surface of extrusion is swept along `d` (either way): its
    normal, across the sweep, is then perpendicular to `d` everywhere, so it
    never faces down (sampled, every point reads under `_DOWN_EPS`)."""
    sweep = adaptor.Direction()
    return abs(sweep.X() * d[0] + sweep.Y() * d[1] + sweep.Z() * d[2]) >= 1 - 1e-12


def _turning(s: _Sampler, kind: str, sin_steep: float, everything: bool):
    """A cylinder's or cone's steepest point in closed form, as a `_Steep`
    (with its steep downward arcs' ends as `points`); None if it never
    faces down (or, without `everything`, is nowhere steep); "sample" if its
    steepest column is not found on the face (an odd trim): sample it.

    Its unit normal is n(u) = c1 cos u + c2 sin u + c3 (the same along v),
    so its down, -n.d, is C + R cos(u - c): steepest at u = c, facing down
    within acos(-C/R) of it."""
    vm = (s.v0 + s.v1) / 2
    ns = [s.normal(u, vm) for u in (0.0, math.pi / 2, math.pi)]
    if any(x is None for x in ns):
        return "sample"
    n0, n1, n2 = (x[3] for x in ns)
    c3 = tuple((a + b) / 2 for a, b in zip(n0, n2))
    c1 = tuple((a - b) / 2 for a, b in zip(n0, n2))
    c2 = tuple(a - b for a, b in zip(n1, c3))
    big_a, big_b, big_c = -_dot(c1, s.d), -_dot(c2, s.d), -_dot(c3, s.d)
    reach = math.hypot(big_a, big_b)
    if big_c + reach <= _DOWN_EPS or (not everything and big_c + reach <= sin_steep):
        return None  # a vertical cylinder; or nowhere steep enough
    c = math.atan2(big_b, big_a) if reach > 1e-15 else 0.0
    turn = 2 * math.pi
    a = (s.u0 - c + math.pi) % turn - math.pi  # the face's u range is c + [a, a + span]
    span = s.u1 - s.u0

    def down(x: float) -> float:
        return big_c + reach * math.cos(x)

    # the steepest u on the face: the one nearest c (mod 2pi)
    x = min((min(max(k, a), a + span) for k in (0.0, turn)), key=lambda x: min(abs(x), abs(x - turn)))
    if down(x) <= _DOWN_EPS or (not everything and down(x) <= sin_steep):
        return None
    u = s.u0 + (x - a)
    vs = [vm] + [s.v0 + (s.v1 - s.v0) * j / (_GRID - 1) for j in range(_GRID)]
    v = next((v for v in vs if s.on_face(u, v)), None)
    if v is None:
        return "sample"
    top = s.normal(u, v)
    if top is None:
        return "sample"
    points, steep = None, []
    if kind == "cylinder":
        def arcs(above: float):  # the u ranges (as x) on the face where down > `above`, about each turn of c
            half = math.acos(min(1.0, max(-1.0, (above - big_c) / reach))) if reach > 0 else 0.0
            for k in (0.0, turn):
                lo, hi = max(a, k - half), min(a + span, k + half)
                if hi >= lo:
                    yield k, lo, hi

        points = []  # the ends of its steep downward arcs, along a line of the surface
        for k, lo, hi in arcs(0.0):
            if hi > lo and down(min(max(k, lo), hi)) > sin_steep:
                points += [_value(s.adaptor, s.u0 + (e - a), vm) for e in (lo, hi)]
        # Its steep region's extreme heights: along a line of the surface the height is highest at an end
        # (v0 or v1); round it, lowest at c and rising both ways, so the steep arcs' ends and their
        # steepest u. The face's UV box: a trim only removes points.
        for k, lo, hi in arcs(sin_steep):
            steep += [_value(s.adaptor, s.u0 + (e - a), ev)
                      for e in (lo, hi, min(max(k, lo), hi)) for ev in (s.v0, s.v1)]
    return _Steep(top[1], s.face, u, v, top[2], s, kind, points or None, [], steep)


def _value(adaptor, u: float, v: float) -> Vec:
    p = adaptor.Value(u, v)
    return (p.X(), p.Y(), p.Z())


def _sampled(s: _Sampler, kind: str, steep_from: float, sin_steep: float, everything: bool) -> _Steep | None:
    """A sampled curved face's steepest point (climbed from its steepest
    grid sample), as a `_Steep` with the points of its downward-facing
    parts that hold a sample steeper than `steep_from` (or the steepest
    one), their edges bisected, and its steep points (the climbed one, the
    steep samples, where the steep part ends between samples (bisected on
    the angle) and, on a sphere or torus, `_round_steep`'s closed-form
    extremes); None if it never faces down (or, without `everything`, is
    nowhere steeper)."""
    grid = s.grid()
    live = [(g[0], key) for key, (_u, _v, g) in grid.items() if g is not None]
    if not live:
        return None
    _, best = max(live)
    u, v, g = grid[best]
    for su, sv in _straight_down(s, kind):  # a closed-form steepest point: no plateau to stall the climb on
        seed = s.at(su, sv)
        if seed is not None and seed[0] > g[0]:
            u, v, g = su, sv, seed
    u, v, top = s.climb(u, v, g)
    if top[0] <= _DOWN_EPS or (top[1] <= steep_from and not everything):
        return None
    if top[1] <= steep_from:
        return _Steep(top[1], s.face, u, v, top[2], s, kind, None, [], [])
    steep = {key for key, (_u, _v, g) in grid.items() if g is not None and g[1] > steep_from}
    points = [top[2]]
    for part in _components(s, grid):
        if best not in part and steep.isdisjoint(part):
            continue
        inside = set(part)
        for key in part:
            gu, gv, g = grid[key]
            points.append(g[2])
            for nb in s.neighbours(*key):
                if nb not in inside:
                    edge = s.edge_point((gu, gv), grid[nb][:2])
                    if edge is not None:
                        points.append(edge[2])
    curvatures = []
    if kind == "free":  # read at every steep sample: the flattest one sets the round's width
        for gu, gv in [(u, v)] + [grid[key][:2] for key in steep]:
            k = s.curvature(gu, gv)
            if k is not None:
                curvatures.append(k)
    high = [top[2]] + [grid[key][2][2] for key in steep] + s.steep_edges(grid, steep, steep_from)
    if kind in ("sphere", "torus"):
        high += _round_steep(s, sin_steep)
    # No sample faces down (a sliver between grid points): its extent is
    # unknown, so `_judged` takes the round's diameter alone.
    return _Steep(top[1], s.face, u, v, top[2], s, kind, points if len(points) > 1 else None, curvatures, high)


def _straight_down(s: _Sampler, kind: str) -> list:
    """`(u, v)` of the points of a sphere or torus face whose outward normal
    is straight down (-d), when on the face, found in closed form: a
    sphere's one, or a torus's two (on the outer and inner sides of its
    tube, in the meridian plane holding d). None for a torus about the print
    axis, which faces straight down all round a circle, or for any other
    surface."""
    if kind == "sphere":
        sphere = s.adaptor.Sphere()
        o = sphere.Location()
        centres = [(o.X(), o.Y(), o.Z())]
        size = sphere.Radius()
    elif kind == "torus":
        torus = s.adaptor.Torus()
        o, axis = _axis(torus.Axis())
        w = tuple(-c + _dot(s.d, axis) * e for c, e in zip(s.d, axis))  # -d off the axis
        if math.sqrt(_dot(w, w)) <= 1e-9:
            return []
        w = _unit(w)
        centres = [tuple(c + side * torus.MajorRadius() * e for c, e in zip(o, w)) for side in (1.0, -1.0)]
        size = torus.MinorRadius()
    else:
        return []
    found = []
    for centre in centres:
        for side in (1.0, -1.0):  # convex: the point below the centre; concave: above it
            p = tuple(c - side * size * e for c, e in zip(centre, s.d))
            if kind == "sphere":
                u, v = ElSLib.Parameters_s(sphere, gp_Pnt(*p))
                if abs(abs(v) - math.pi / 2) < 1e-9:
                    # Its pole (a revolved ball's): every u is this one point, so it is tested on the face at
                    # the u's the face holds (`ElSLib` gives u = 0, which a partial sphere may not), and the
                    # climb starts just off it, where the normal is defined.
                    if not s.v0 - 1e-9 <= v <= s.v1 + 1e-9:
                        continue
                    u = next((x for x in ((s.u0 + s.u1) / 2, s.u0, s.u1) if s.on_face(x, v)), None)
                    if u is None:
                        continue
                    v -= math.copysign(1e-7, v)
                    g = s.normal(u, v)
                    if g is not None and g[0] >= 1 - 1e-9:
                        found.append((u, v))
                    continue
                u = _into(u, s.u0)
            else:
                u, v = ElSLib.Parameters_s(torus, gp_Pnt(*p))
                u, v = _into(u, s.u0), _into(v, s.v0)
            if not (s.u0 - 1e-9 <= u <= s.u1 + 1e-9 and s.v0 - 1e-9 <= v <= s.v1 + 1e-9) or not s.on_face(u, v):
                continue
            g = s.normal(u, v)
            if g is not None and g[0] >= 1 - 1e-9:
                found.append((u, v))
    return found


def _round_steep(s: _Sampler, sin_steep: float) -> list:
    """The extreme heights of a sphere's or torus's steep region (where its
    down exceeds `sin_steep`), in closed form over the face's UV box (a trim
    only removes points): so a partial arc cannot hide its highest steep
    point between grid samples.

    Both surfaces are O + (R + r cos v) e(u) + r sin v Z (a sphere: R = 0),
    with the unit normal +-(cos v e(u) + sin v Z), so down is
    A(u) cos v + B sin v, with A(u) = rho cos(u - phi). At each u its steep
    v's are an interval about atan2(B, A), the highest at its ends (down
    there is least). Over u the height is highest at the u range's ends,
    where e(u) lies along d (u = phi, phi + pi), where the steep region
    starts (hypot(A, B) = sin_steep), or where its interval meets the v
    range's ends: each a root of rho cos(u - phi) = b."""
    reads = [s.normal(u, v) for u, v in ((0.0, 0.0), (math.pi / 2, 0.0), (0.0, 0.5))]
    if any(x is None for x in reads):
        return []
    alpha, beta, mixed = (x[0] for x in reads)
    big_b = (mixed - alpha * math.cos(0.5)) / math.sin(0.5)
    rho, phi = math.hypot(alpha, beta), math.atan2(beta, alpha)

    def roots(b: float) -> list:
        if rho <= 1e-15 or abs(b) > rho:
            return []
        w = math.acos(b / rho)
        return [phi + w, phi - w]

    us = [s.u0, s.u1, phi, phi + math.pi]
    if sin_steep * sin_steep >= big_b * big_b:
        edge = math.sqrt(sin_steep * sin_steep - big_b * big_b)
        us += roots(edge) + roots(-edge)
    if not s.wrap_v:
        us += [x for ve in (s.v0, s.v1) if abs(math.cos(ve)) > 1e-12
               for x in roots((sin_steep - big_b * math.sin(ve)) / math.cos(ve))]
    turn = 2 * math.pi
    out = []
    for u in us:
        u = _into(u, s.u0)
        if u > s.u1 + 1e-9:
            continue
        u = min(u, s.u1)
        big_a = rho * math.cos(u - phi)
        reach = math.hypot(big_a, big_b)
        if reach < sin_steep - 1e-12 or reach <= 1e-15:
            continue
        centre, w = math.atan2(big_b, big_a), math.acos(min(1.0, sin_steep / reach))
        for k in range(-2, 3):
            lo, hi = max(s.v0, centre - w + k * turn), min(s.v1, centre + w + k * turn)
            if hi >= lo:
                out += [_value(s.adaptor, u, v) for v in (lo, hi, min(max(centre + k * turn, lo), hi))]
    return out


def _into(x: float, lo: float) -> float:
    """The angle `x` moved by whole turns to at least `lo` (just below it
    allowed), within a turn of it: a periodic parameter in a face's range."""
    turn = 2 * math.pi
    return x + turn * math.ceil((lo - 1e-9 - x) / turn)


def _sphere_width(points: list, centre: Vec, d: Vec) -> float:
    """A sphere's round measured through its centre, seen along `d`: the
    furthest its downward part reaches from the vertical line through the
    centre in some direction, plus how far it reaches the opposite way. A
    whole ball's or dome's underside is its diameter; a rounded box's corner
    (an eighth of a sphere, reaching out a quarter turn) its radius, like the
    edge rounds beside it."""
    u, v = _basis(d)
    flat = [(_dot(q, u), _dot(q, v)) for q in (tuple(a - b for a, b in zip(p, centre)) for p in points)]
    hull = _hull(sorted(set(flat)))
    best = 0.0
    for x, y in flat:
        reach = math.hypot(x, y)
        back = 0.0
        if reach > 1e-9:  # how far the part reaches the other way from the centre
            back = max(0.0, max((-(hx * x + hy * y) / reach for hx, hy in hull), default=0.0))
        best = max(best, reach + back)
    return best


def _judged(parts: list[_Steep], d: Vec, max_round: float, plate: float):
    """The steep curved faces of one surface, as `Overhang`s, unless they
    are a round that prints: at most `max_round` across, and a round top, or
    a round underside that reaches the plate (its lowest steep point within
    `plate`, the first layer, of it) and whose steep points (on every face)
    all lie within its radius of the plate."""
    steepest = max(parts, key=lambda p: p.angle)
    s, kind = steepest.sampler, steepest.kind
    a = s.adaptor
    width = concave = on_plate = radius = None
    known = all(part.points is not None for part in parts)
    points = [p for part in parts for p in (part.points or ())]
    n = s.normal(steepest.u, steepest.v)
    if kind == "cylinder":
        c = a.Cylinder()
        o, axis = _axis(c.Axis())
        across = _cross(_canonical(axis), d)
        radius = c.Radius()
        width = 2 * radius
        if known and math.sqrt(_dot(across, across)) > 1e-9:
            width = min(width, _width(points, _unit(across), d))
        concave = _concave(n, steepest.point, _on_line(steepest.point, o, axis))
    elif kind == "sphere":
        sphere = a.Sphere()
        o = sphere.Location()
        centre = (o.X(), o.Y(), o.Z())
        radius = sphere.Radius()
        width = 2 * radius
        if known:
            width = min(width, _sphere_width(points, centre, d))
        concave = _concave(n, steepest.point, centre)
    elif kind == "torus":
        torus = a.Torus()
        o, axis = _axis(torus.Axis())
        p = steepest.point
        radial = tuple(c - e for c, e in zip(p, _on_line(p, o, axis)))  # from the axis out to p
        ring = tuple(c + torus.MajorRadius() * e for c, e in zip(o, _unit(radial)))  # the tube's centre near p
        radius = torus.MinorRadius()
        width = 2 * radius
        out = _unit(radial)
        # Measured in p's meridian plane (out, axis), across d's part in it: the same tube reads the same
        # width whichever way d tilts.
        side = _cross(axis, out)
        dm = tuple(c - _dot(d, side) * e for c, e in zip(d, side))
        across = _cross(side, dm)
        if known:  # each point turned about the axis into p's meridian plane: measured across the tube
            meridian = []
            for q in points:
                rel = tuple(c - e for c, e in zip(q, o))
                h = _dot(rel, axis)
                rho = math.sqrt(max(0.0, _dot(rel, rel) - h * h))
                meridian.append(tuple(c + rho * e + h * f for c, e, f in zip(o, out, axis)))
            flat = math.sqrt(_dot(across, across)) > 1e-6
            if flat:  # and p's own arc in closed form, so the grid's alignment cannot shorten it
                meridian += _meridian_arc(s, steepest.u, _unit(across))
            width = min(width, _width(meridian, _unit(across) if flat else None, d))
        concave = _concave(n, p, ring)
    elif kind == "free" and all(part.curvatures for part in parts):
        ks = [k for part in parts for k in part.curvatures]
        flattest = min(abs(k) for k in ks)
        if flattest > _FLAT_CURVATURE and (all(k > 0 for k in ks) or all(k < 0 for k in ks)):
            width = 2 / flattest
            radius = 1 / max(abs(k) for k in ks)  # its smallest: conservative
            if known:
                width = min(width, _width(points, None, d))
            concave = ks[0] > 0
    if width is not None:
        if not concave:
            heights = [part.sampler.height(q) for part in parts for q in part.steep]
            on_plate = bool(heights) and min(heights) <= plate + _EPS and max(heights) <= radius + _EPS
        if width <= max_round + _EPS and (concave or on_plate):
            return
    for part in parts:
        yield Overhang(part.angle, part.face, part.point, width, concave, on_plate)


def _meridian_arc(s: _Sampler, u: float, across: Vec) -> list:
    """The points of a torus's tube circle at `u` that bound its downward
    arc's extent along `across` (a direction in that meridian plane): the
    arc's ends and its extremes along `across`, within the face's v range.
    Down there is A cos v + B sin v and the position along `across`
    K + a cos v + b sin v."""
    reads = [s.normal(u, v) for v in (0.0, math.pi / 2)]
    if any(x is None for x in reads):
        return []
    big_a, big_b = reads[0][0], reads[1][0]
    at = {v: _dot(_value(s.adaptor, u, v), across) for v in (0.0, math.pi / 2, math.pi, -math.pi / 2)}
    a, b = (at[0.0] - at[math.pi]) / 2, (at[math.pi / 2] - at[-math.pi / 2]) / 2
    centre, turn = math.atan2(big_b, big_a), 2 * math.pi
    out = []
    for k in range(-2, 3):
        lo = max(s.v0, centre - math.pi / 2 + k * turn)
        hi = min(s.v1, centre + math.pi / 2 + k * turn)
        if hi < lo:
            continue
        vs = [lo, hi]
        for x in (math.atan2(b, a), math.atan2(b, a) + math.pi):
            x = _into(x, lo)
            if x <= hi:
                vs.append(x)
        out += [_value(s.adaptor, u, v) for v in vs]
    return out


def _on_line(p: Vec, o: Vec, axis: Vec) -> Vec:
    """The foot of `p` on the line through `o` along `axis`."""
    t = _dot(tuple(a - b for a, b in zip(p, o)), axis)
    return tuple(a + t * e for a, e in zip(o, axis))


def _concave(n, p: Vec, centre: Vec) -> bool:
    """Whether the outward normal `n` (a `_Sampler.normal`) at `p` points
    toward the centre of its curvature `centre`: a round top."""
    return n is not None and _dot(n[3], tuple(a - b for a, b in zip(p, centre))) < 0


def _overhang(shape, part: Part, name, source, profile: Profile) -> list[Diagnostic]:
    """`potential-overhang` warnings: every face `overhangs` finds past
    `max_overhang` along the part's print direction (L1: its own, an
    ancestor's or the profile's, `print_direction_of`), a round saying how
    wide it is and what to do. A teardrop's clip (`kernel.holes.is_clip`),
    a short bridge, is left out (M6a)."""
    from aicad.hole.kernel.holes import CLIP_BRIDGE_MAX

    diags = []
    limit, max_round = profile.settings("fdm").max_overhang, profile.settings("fdm").max_round_top
    direction = print_direction_of(part, profile).value
    for found in overhangs(shape, direction, limit.value, max_round.value,
                           plate=profile.settings("fdm").layer_height.value):
        if _is_clip_face(source, found.face):
            continue  # M6a: a teardrop's clip is a short bridge (Decision 13)
        mount = _mount_cut_of(source, found.face)
        roof = _roof_span(found.face, _unit(direction)) if mount is not None else None
        if roof is not None and roof <= CLIP_BRIDGE_MAX + 1e-9:
            continue  # W2: a clip's mount's roof up to a short bridge's span (a tie slot's channel) prints
        measured = Quantity(found.angle, "angle")
        if roof is not None:
            what = _wide_roof_text(mount, roof)
        elif found.width is None:
            what = f"(max {limit}; heuristic: ignores bridges/supports)"
        elif found.concave:
            what = (f"over a round top {found.width * mm} across; use a teardrop or pointed top (max {limit}, "
                    f"or a round up to {max_round} across; heuristic: ignores bridges/supports)")
        elif found.width <= max_round.value + _EPS:  # narrow, but not rising from the plate
            what = (f"over a round underside {found.width * mm} across off the plate; use a chamfer or cone under "
                    f"it (max {limit}; a round underside up to {max_round} across only where it rises from the "
                    "plate, its steep part within its radius of it; heuristic: ignores bridges/supports)")
        else:
            what = (f"over a round underside {found.width * mm} across; use a chamfer or cone under it "
                    f"(max {limit}, or a round up to {max_round} across; heuristic: ignores bridges/supports)")
        diags.append(diag(
            WARNING, "potential-overhang", part, f"{name(found.face)} overhangs {measured} from vertical {what}",
            source(found.face), measured=measured, expected=Bound("<=", limit), location=found.location,
            flags=flags_of(source, found.face),
        ))
    return diags


def _build_volume(shape, part: Part, profile: Profile) -> list[Diagnostic]:
    """The body's world-axis bounding box against the build volume, axis by
    axis. Does not try other orientations that might fit."""
    x0, y0, z0, x1, y1, z1 = tight_bounds(shape)
    size = (x1 - x0, y1 - y0, z1 - z0)
    limit = tuple(q.value for q in profile.settings("fdm").build_volume)
    over = [axis for axis, s, lim in zip("xyz", size, limit) if s > lim + _EPS]
    if not over:
        return []
    measured = tuple(s * mm for s in size)
    expected = Bound("<=", tuple(profile.settings("fdm").build_volume))
    return [diag(
        WARNING, "exceeds-build-volume", part,
        f"body is {' x '.join(map(str, measured))}, larger than the build volume "
        f"{' x '.join(map(str, profile.settings("fdm").build_volume))} along {', '.join(over)}",
        measured=measured, expected=expected, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2),
    )]
