"""Lower bounds for a continuous sweep's bisection (`measure.sweep._refine`), each proving a pair apart without
measuring it exactly:

- `_face_boxes`: a unit's faces' boxes as placed, as arrays (B1's, moved here from `measure.sweep`).
- `planar_gap` and `together`, below, over an interval; `spine_gap` at one probe.
- `axis_frame`: a plane's axis (`planar`'s, a `turning` body's) in the world;
- `planar_gap` (lamp after-probe speed): a linkage sweep whose every motion turns in one plane (`RigidSweep.planar`,
  layered). A planar motion keeps each point's place along the plane's normal, so each face box keeps its extent along
  the normal exactly and grows across it only, by the pair's own rate (`sweep._pair_scale`: the most a point of either
  unit moves per unit of t, summed) times half the interval. Two links sliding past each other in neighbouring layers
  (a lamp's bar over its yoke, 0.5mm apart along the pins) are proved apart over the whole stroke at once, where the
  rate bound alone bisected them a thousand times.

- `together` (lamp after-probe speed): a pair carried alike along a line (one body of the swept linkage, a member by its
  ends' owners) keeps its distance, so it needs no bisection.
- `spine_gap` (lamp after-probe speed): a re-solved cable's or spring's pieces at a probe, by their centre lines: a pipe
  of radius r (a cable's piece, a coil's rod) lies within r of its centre line, so the line's distance less r is a
  lower bound on the pipe's, read 10 to 100 times faster than the pipe's own (OCCT on a torus's faces). A probe the
  bound puts past `clear` is apart; any other is measured exactly as before.
"""
import math
from itertools import pairwise

import numpy as np
from OCP.Bnd import Bnd_Box
from OCP.BRepAdaptor import BRepAdaptor_Surface
from OCP.BRepBndLib import BRepBndLib
from OCP.BRepBuilderAPI import BRepBuilderAPI_MakeEdge
from OCP.BRepExtrema import BRepExtrema_DistShapeShape
from OCP.GC import GC_MakeArcOfCircle
from OCP.GeomAbs import GeomAbs_Cylinder, GeomAbs_Plane, GeomAbs_Torus
from OCP.gp import gp_Dir, gp_Pnt, gp_Trsf, gp_Vec
from OCP.TopLoc import TopLoc_Location

from aicad.cables.kernel.solve import drawn
from aicad.checks import Planar
from aicad.core.part import port_origin
from aicad.kernel.faces import faces_of
from aicad.kernel.measure.base import _is_cable, _unit_of, _units
from aicad.kernel.measure.distance import _Pieces, _unit
from aicad.kernel.measure.sweep_bands import MEMBER_SAFETY, _allowed, _lift
from aicad.kernel.member_body import end_of
from aicad.kernel.units import frame_of, fresh, rel
from aicad.mechanism.member import Hoop, bound

SWEPT_MARGIN = 1e-3  # mm: a swept bound proves an interval apart only this far past `clear` (OCCT's own error)
BLOCK = 256  # face boxes per block of the pairwise gaps (a spoilboard's thousands against a cutter's)


def _face_boxes(unit) -> tuple | None:
    """`(lo, hi)`, (n, 3) arrays of the corners of a unit's faces' boxes as placed (each holds its face), made once;
    None when it has no faces, or a face with a void box (no box holds it)."""
    if not hasattr(unit, "_face_boxes"):
        boxes = [b for _, b in unit.faces]
        if not boxes or any(b.IsVoid() for b in boxes):  # a void box has no corners (OCCT raises)
            unit._face_boxes = None
        else:
            corners = [(b.CornerMin(), b.CornerMax()) for b in boxes]
            unit._face_boxes = (np.array([[p.X(), p.Y(), p.Z()] for p, _ in corners]),
                                np.array([[q.X(), q.Y(), q.Z()] for _, q in corners]))
    return unit._face_boxes


def _box_gaps(lo, hi, low, high):
    """Each box's (`lo`, `hi`: (n, 3)) distance to the box `low`..`high`."""
    gap = np.maximum(np.maximum(low - hi, lo - high), 0.0)
    return np.sqrt((gap * gap).sum(axis=1))


def least_box_gap(lx, hx, ly, hy) -> float:
    """The least distance between a box of `(lx, hx)` and one of `(ly, hy)` ((n, 3) and (m, 3) corners): first the
    boxes of each near the other side's whole box (a face left out is farther than `reach` from every face of the
    other, so the bound is at most `reach`), then pairwise, in blocks."""
    near_x = _box_gaps(lx, hx, ly.min(axis=0), hy.max(axis=0))
    near_y = _box_gaps(ly, hy, lx.min(axis=0), hx.max(axis=0))
    reach = max(near_x.min(), near_y.min()) + 1.0
    kx, ky = near_x <= reach, near_y <= reach
    lx, hx, ly, hy = lx[kx], hx[kx], ly[ky], hy[ky]
    best = reach
    for i in range(0, len(lx), BLOCK):
        ax, bx = lx[i:i + BLOCK, None, :], hx[i:i + BLOCK, None, :]
        gap = np.maximum(np.maximum(ly[None, :, :] - bx, ax - hy[None, :, :]), 0.0)
        best = min(best, float(np.sqrt((gap * gap).sum(axis=2)).min()))
    return best


def boxed_gap(ux, uy, tx, ty) -> float | None:
    """A lower bound on two rigid units' distance at one pose (a linkage probe's, before its exact reading): the least
    distance between one of each one's faces' boxes, read in either's own frame as placed (its boxes as they are, the
    other's each the box of its corners moved there: a bar turned across a post reads its own faces' boxes, not their
    turned boxes, which hold the post), the larger of the two, less `SWEPT_MARGIN`; None when a face has no box, or
    when a point of either lies inside the other (`_Unit.holds`: the faces' distance would not say so)."""
    fx, fy = _face_boxes(ux), _face_boxes(uy)
    if fx is None or fy is None:
        return None
    basis, best = np.eye(3), -math.inf
    for a, b, ta, tb in ((fx, fy, tx, ty), (fy, fx, ty, tx)):  # in each one's own frame as placed: its boxes exact
        back = gp_Trsf() if ta is None else ta.Inverted()
        best = max(best, least_box_gap(*a, *boxes_in(*b, back if tb is None else back.Multiplied(tb), basis)))
    best -= SWEPT_MARGIN
    if best > 0 and (uy.holds(_moved(ux.points, tx), ty) or ux.holds(_moved(uy.points, ty), tx)):
        return None
    return best


def plane_basis(normal) -> np.ndarray:
    """A 3x3 orthonormal basis whose rows are two directions across `normal` and `normal` itself (unit)."""
    n = np.asarray(normal, dtype=float)
    n = n / np.linalg.norm(n)
    seed = np.eye(3)[int(np.argmin(np.abs(n)))]
    e1 = np.cross(n, seed)
    e1 /= np.linalg.norm(e1)
    return np.array([e1, np.cross(n, e1), n])


def _matrix(trsf) -> np.ndarray:
    """`trsf` (a `gp_Trsf`, None: identity) as a 3x4 array."""
    if trsf is None:
        return np.hstack([np.eye(3), np.zeros((3, 1))])
    return np.array([[trsf.Value(i, j) for j in range(1, 5)] for i in range(1, 4)])


_CORNERS = np.array([[i, j, k] for i in (0, 1) for j in (0, 1) for k in (0, 1)], dtype=float)  # (8, 3) of lo/hi


def boxes_in(lo, hi, trsf, basis) -> tuple:
    """The face boxes `lo`..`hi` (world, as placed) moved by `trsf`, as boxes in `basis`'s axes (its rows): each the
    box of its eight corners moved and projected, so it holds the moved face. A move that keeps a point's place along
    a basis axis (a turn about it) keeps a box's extent along it."""
    m = _matrix(trsf)
    return boxes_by(lo, hi, np.hstack([basis @ m[:, :3], (basis @ m[:, 3])[:, None]]))


def boxes_by(lo, hi, m) -> tuple:
    """The boxes `lo`..`hi` each moved by the affine map `m` (3x4): the box of its eight corners moved."""
    corners = lo[:, None, :] + _CORNERS[None, :, :] * (hi - lo)[:, None, :]  # (n, 8, 3)
    out = corners @ m[:, :3].T + m[:, 3]
    return out.min(axis=1), out.max(axis=1)


def planar_gap(ux, uy, rigid_at, normal, scale: float):
    """`swept(t0, t1, d0, d1)` for `_refine` (a layered linkage sweep's rigid pair, neither a band nor a follower): a
    lower bound on the pair's distance over [t0, t1], or None when either has a face no box holds. Each unit's face
    boxes are moved to the interval's middle (`rigid_at(t)`: both units' world transforms there) and read in the
    plane's axes; every point of either moves at most `scale` x |t - middle| from there (the pair's rate, summed: a
    bound on the one's motion relative to the other), always across the normal, so `x`'s boxes grown that far across
    it, never along it, hold its faces relative to `y`'s throughout. Their least distance, less `SWEPT_MARGIN`, bounds
    every reading in the interval from below; and no face then crosses the other's, so whether one lies inside the
    other stays as at the interval's ends, where the pair is apart (`_swept_gap`'s argument)."""
    fx, fy = _face_boxes(ux), _face_boxes(uy)
    if fx is None or fy is None or not math.isfinite(scale):
        return None
    basis = plane_basis(normal)

    def swept(t0: float, t1: float, d0: float, d1: float) -> float:
        tx, ty = rigid_at((t0 + t1) / 2)
        lx, hx = boxes_in(*fx, tx, basis)
        ly, hy = boxes_in(*fy, ty, basis)
        grow = np.array([1.0, 1.0, 0.0]) * scale * (t1 - t0) / 2
        return least_box_gap(lx - grow, hx + grow, ly, hy) - SWEPT_MARGIN

    return swept


def bodies(decl, keys_of) -> dict:
    """`{unit path: entry}` of a linkage sweep's rate entries (`RigidSweep.planar`'s fourth: one per body, every unit
    of which moves alike, and a mixed line's held units, all still), each unit in one entry only (`keys_of(part)`:
    the unit paths a part's entry names); a unit in two is left out."""
    out: dict = {}
    for e, (parts, *_) in enumerate(decl.planar[3]):
        for part in parts:
            for key in keys_of(part):
                out[key] = e if out.get(key, e) == e else None
    return {k: e for k, e in out.items() if e is not None}


def _befores(decl, keys_of) -> dict:
    """`{unit path: its body's before motion}` of a linkage sweep's rate entries (`RigidSweep.planar`'s fourth's
    `before`: a nested unit's fixed motion inside the one swept, None: as placed)."""
    out: dict = {}
    for parts, _w, _s, *before in decl.planar[3]:
        for part, moved in zip(parts, before[0] if before else (None,) * len(parts)):
            for key in keys_of(part):
                out[key] = moved
    return out


def together(entries: dict, kx: str, ky: str, ends_of) -> bool:
    """Whether a pair keeps its place relative to itself along a linkage sweep's line: both units in one body (or both
    held), a re-solved member counted by its two ends' owners (`ends_of(path)`: their unit paths, or None for no
    member), whose solve then is the same in that body's frame at every t. Its distance is then the same at every t,
    so `_refine` needs no bound between its readings (the lamp's upper spring and the elbow's bolt, carried alike
    along the lower arm)."""
    found = set()
    for k in (kx, ky):
        for key in ends_of(k) or (k,):
            if key not in entries:
                return False
            found.add(entries[key])
    return len(found) == 1


def _spine(piece, key):
    """`(edge, r, line)`: a piece's centre line as an edge, as placed, a radius it lies within, and the line's two
    points when it is straight (None: an arc). From its key (`_Pieces.keys`): a cable's piece or a coil's rod (its
    start, its end, an arc's middle, then its radius) by its pipe's own radius (the largest of its side's cylinder or
    torus: a span a bundle shares is drawn wider than the cable); a member's loop (`Hoop`: its centre, centre +
    normal, then `(inner, outer, thickness)`) by the solid cylinder that holds it, radius `outer`, its axis across the
    thickness, centre -/+ thickness/2 along the normal. None when the key is no such line, or the pipe has any other
    side. Made once per piece."""
    if "_spine" not in piece.__dict__:
        piece._spine = _hoop_spine(key) if isinstance(key[-1], tuple) else _pipe_spine(piece, key)
    return piece._spine


def _hoop_spine(key):
    """`_spine` of a member's loop: the axis segment of the cylinder of radius `outer` and length `thickness` that
    holds the ring (`member_body._ring`), or None (degenerate)."""
    (_inner, outer, thickness), c = key[-1], np.asarray(key[0], dtype=float)
    n = np.asarray(key[1], dtype=float) - c
    if not (len(n) == 3 and np.linalg.norm(n) > 1e-9 and thickness > 1e-9 and outer > 0.0):
        return None
    n = n / np.linalg.norm(n)
    a, b = (tuple(float(v) for v in c + n * h) for h in (-thickness / 2, thickness / 2))
    return BRepBuilderAPI_MakeEdge(gp_Pnt(*a), gp_Pnt(*b)).Edge(), float(outer), (a, b)


def _pipe_spine(piece, key):
    """`_spine` of a cable's piece or a coil's rod: its key's centre line, its pipe's own radius."""
    found, radii = None, []
    for face in faces_of(piece.shape):
        surface = BRepAdaptor_Surface(face)
        kind = surface.GetType()
        if kind == GeomAbs_Cylinder:
            radii.append(surface.Cylinder().Radius())
        elif kind == GeomAbs_Torus:
            radii.append(surface.Torus().MinorRadius())
        elif kind != GeomAbs_Plane:
            radii = None
            break
    points = key[:-1]
    if radii and len(points) in (2, 3) and all(len(p) == 3 for p in points):
        a, b = gp_Pnt(*points[0]), gp_Pnt(*points[1])
        try:
            if len(points) == 2 and a.Distance(b) > 1e-7:
                found = (BRepBuilderAPI_MakeEdge(a, b).Edge(), max(radii), tuple(points))
            elif len(points) == 3:
                arc = GC_MakeArcOfCircle(a, gp_Pnt(*points[2]), b)
                found = (BRepBuilderAPI_MakeEdge(arc.Value()).Edge(), max(radii), None) if arc.IsDone() else None
        except Exception:  # noqa: BLE001  builtin-ok: OCCT's own refusal of a degenerate line: measured exactly
            found = None
    return found


def spine_gap(pieces, other, mine, theirs) -> float | None:
    """A lower bound on the distance of a re-solved cable's or member's `pieces` (a `_Pieces`, moved by `mine`) and
    `other` (moved by `theirs`): a rigid unit, or another band's pieces. Per piece, nearest box first, its centre
    line's distance to `other`'s solids (or to each of its pieces' centre lines, less their radii) less its radius (a
    piece with no centre line: its box's distance), the least of them; a piece whose box lies farther than the least
    so far is never read (its box's distance bounds its own). None when a reading fails, or when a point of either
    lies inside the other (`_Unit.holds`: the faces' distance would not say so)."""
    if not pieces.parts or (isinstance(other, _Pieces) and not other.parts):
        return math.inf
    around = other.box_at(theirs)
    loc = None if mine is None else TopLoc_Location(mine)
    targets = _targets(other, theirs)
    best = math.inf
    for gap, i, u in sorted((u.box_at(mine).Distance(around), i, u) for i, u in enumerate(pieces.parts)):
        if gap >= best:
            break
        spine = _spine(u, pieces.keys[i])
        if spine is None:
            best = min(best, gap)
            continue
        edge, r, line = spine
        edge = edge if loc is None else edge.Moved(loc)
        box = u.box_at(mine)
        for low, shape, r_other in targets:
            near = low.Distance(box)
            if near >= best:
                continue
            if shape is None:
                best = min(best, near)
                continue
            dist = BRepExtrema_DistShapeShape(edge, shape)
            if not dist.IsDone() or dist.NbSolution() < 1:
                return None
            got = max(dist.Value() - r - r_other, near)
            if got < best and r_other == 0.0 and line is not None:  # a straight pipe against a rigid unit
                got = max(got, _end_on_gap(line, r, mine, other, theirs))
            best = min(best, got)
    if other.holds(_moved(pieces.points, mine), theirs) or pieces.holds(_moved(other.points, theirs), mine):
        return None
    return best - SWEPT_MARGIN


def _end_on_gap(points, r: float, mine, other, theirs) -> float:
    """A lower bound on a straight pipe's distance (radius `r`, its centre line `points` as placed, moved by `mine`) to
    a rigid unit, read in the pipe's own axes: the pipe lies in the box [0, L] x [-r, r]^2 along its line (its ends
    flat), each of the unit's faces in the box of its box's corners moved there. Where the centre line's distance less
    r says nothing (a spring's coil hooked on a pin, its flat end beside it), the end's box does; 0 when the unit has a
    face with no box."""
    boxes = _face_boxes(other)
    a, b = (np.asarray(_moved([gp_Pnt(*p)], mine)[0].Coord(), dtype=float) for p in points)
    length = float(np.linalg.norm(b - a))
    if boxes is None or length < 1e-9:
        return 0.0
    axes = plane_basis((b - a) / length)[[2, 0, 1]]  # the line first, then two across it
    move = _matrix(theirs)
    m = np.hstack([axes @ move[:, :3], (axes @ (move[:, 3] - a))[:, None]])
    lo, hi = boxes_by(*boxes, m)
    return least_box_gap(np.array([[0.0, -r, -r]]), np.array([[length, r, r]]), lo, hi)


def _targets(other, theirs) -> list:
    """`[(box, shape or None, radius)]` that `spine_gap` reads a centre line against: a rigid unit's solids whole (its
    box, its shape moved, 0); another band's pieces each by its own centre line (its box, the line moved, its pipe's
    radius), a piece with none by its box alone."""
    loc = None if theirs is None else TopLoc_Location(theirs)
    if not isinstance(other, _Pieces):
        return [(other.box_at(theirs), other.shape if loc is None else other.shape.Moved(loc), 0.0)]
    out = []
    for i, u in enumerate(other.parts):
        spine = _spine(u, other.keys[i])
        if spine is None:
            out.append((u.box_at(theirs), None, 0.0))
        else:
            out.append((u.box_at(theirs), spine[0] if loc is None else spine[0].Moved(loc), spine[1]))
    return out


def _moved(points, trsf) -> list:
    return list(points) if trsf is None else [p.Transformed(trsf) for p in points]


def member_scale(entries: dict, rated: tuple, axis, ends: list, frames: list, ts, states, safety: float,
                 owners: tuple, other: str, built: tuple, other_built) -> float | None:
    """A layered linkage line's bisection bound per unit t (`_refine`'s scale) for a re-solved member and a rigid unit
    `other` (lamp after-probe speed), read in `other`'s own frame: each end moves relative to it no faster than
    its own body's rate, w_end x its reach from the plane's axis where built + s_end (`mech.Linkage.rates`, which
    bound a point's speed by its built place: each body's entry in `rated`, `RigidSweep.planar`'s `(units, w, s,
    ...)`: a turn of w and a frame shift of s per unit t), plus `other`'s body's at the point of it the end lies on,
    w_other x that point's reach where built + s_other (nothing when the end's owner is in `other`'s body). That
    point's built place is read at each step (the end taken back by `other`'s move and on by its built one) and
    between steps lies within the relative speed V times half a step of one read, so V <= (w_end r_end + s_end +
    w_other m + s_other) / (1 - w_other dt / 2), m the farthest read; and no slower than measured between steps (`safety` times over, as `_Bands.member_rate` reads it); the member's
    points then move at most `mechanism.member.bound` times its faster end, and its loops turn with their pins' axes.
    A spring hooked on the bar it is swept against moves slowly against it near the hook, where the world bound
    (each end's owner's rate plus the bar's) bisected it a thousand times. None when an end's owner or `other` has no
    entry (or several), or the ends were not read at every step.

    `ends`: per step, the member's two `MemberEnd`s (world); `frames`: per step, `other`'s transform (a `gp_Trsf`, or
    None: as placed); `owners`: its ends' owners' unit paths; `states`: its solves so far; `built`: its two ends' points
    where built (as placed, each moved by its body's `before`, as `sweep._planar_stroke` reads a unit's box);
    `other_built`: `other`'s `before` transform (None: as placed)."""
    if other not in entries or any(o not in entries for o in owners) or any(e is None for e in ends):
        return None
    o, n = (np.asarray(v, dtype=float) for v in axis)
    w_o, s_o = rated[entries[other]][1:3]
    steps = max((b - a for a, b in pairwise(ts)), default=0.0)

    def reach(points) -> float:
        rel = np.asarray(points, dtype=float).reshape(-1, 3) - o
        return float(np.sqrt(np.maximum((rel * rel).sum(axis=1) - (rel @ n) ** 2, 0.0)).max())

    if abs(w_o) * steps / 2 >= 1.0:
        return None
    floor = 0.0
    for i, owner in enumerate(owners):
        if entries[owner] == entries[other]:
            continue
        w, s = rated[entries[owner]][1:3]
        m = 0.0
        if w_o:
            m = reach([_in(_in(e[i].point, None if f is None else f.Inverted()), other_built)
                       for e, f in zip(ends, frames)])
        floor = max(floor, (abs(w) * reach(built[i]) + s + abs(w_o) * m + s_o) / (1.0 - abs(w_o) * steps / 2))
    speed, turn = 0.0, 0.0
    back = [None if f is None else f.Inverted() for f in frames]
    for k in range(len(ends) - 1):
        dt = max(ts[k + 1] - ts[k], 1e-12)
        for i in range(2):
            p, q = (_in(ends[j][i].point, back[j]) for j in (k, k + 1))
            speed = max(speed, float(np.linalg.norm(q - p)) / dt)
            a, b = (_in(ends[j][i].n, back[j], direction=True) for j in (k, k + 1))
            turn = max(turn, math.acos(max(-1.0, min(1.0, float(a @ b) / max(np.linalg.norm(a) * np.linalg.norm(b),
                                                                                    1e-12)))) / dt)
    most = max((bound(st) for st in states), default=4.0)
    loop = max((math.hypot(x.outer, x.thickness / 2) for st in states for x in st.shape if isinstance(x, Hoop)),
               default=0.0)
    return max(floor, safety * speed) * most + safety * turn * loop


def _in(v, back, direction: bool = False) -> np.ndarray:
    """The point (or direction) `v` (world) in a frame whose placement's inverse is `back` (None: the world's)."""
    if back is None:
        return np.asarray(v, dtype=float)
    m = _matrix(back)
    return m[:, :3] @ np.asarray(v, dtype=float) + (0.0 if direction else m[:, 3])


def planar_frame(node, decl) -> tuple:
    """`(origin, normal)` of a linkage sweep's plane axis in the world (`RigidSweep.planar`)."""
    return axis_frame(node, *decl.planar[:3])


def axis_frame(node, origin, normal, frame) -> tuple:
    """`(origin, normal)` in the world of an axis through `origin` along `normal`, both in `frame`'s axes (a planar
    sweep's plane axis; a `RigidSweep.turning` body's axis given as a plane's)."""
    place = frame_of(node, Planar(frame=frame)).placement
    o, n = gp_Pnt(*origin), gp_Dir(*normal)
    if place is not None:
        o, n = o.Transformed(place), n.Transformed(place)
    return (o.X(), o.Y(), o.Z()), (n.X(), n.Y(), n.Z())


def band_spine_gap(vx, vy, tx, ty) -> float | None:
    """`spine_gap` of a pair with a re-solved band's pieces (and a rigid unit, or another band's), else None."""
    if isinstance(vx, _Pieces):
        return spine_gap(vx, vy, tx, ty)
    return spine_gap(vy, vx, ty, tx) if isinstance(vy, _Pieces) else None


def refine_scale(node, decl, bands, x, y, steps: list, otherwise, before) -> float:
    """A continuous sweep's pair's bisection bound per unit t for `_refine`: on a linkage line (`RigidSweep.planar`;
    never with followers, nor without the run's caches: the test hook), 0 for a pair carried alike (`together`), a
    member and a rigid unit's in the rigid unit's frame (`member_scale`) where it is less than `otherwise()` (the
    sweep's own, `sweep._pair_scale`); else `otherwise()`. `before(motion)`: a body's `before` motion as a transform
    (`sweep._before`)."""
    if decl.planar is None or decl.followers or fresh():
        return otherwise()
    memo = bands.__dict__.setdefault("_bodies", {})
    if id(decl) not in memo:
        def keys_of(p):
            return [rel(node, u.part) for u in _units(_unit_of(node, p, decl))]

        memo[id(decl)] = (decl, bodies(decl, keys_of), planar_frame(node, decl), _befores(decl, keys_of), {})
    _, entries, axis, befores, built = memo[id(decl)]
    ends = {k: tuple(rel(node, port_origin(p).owner) for p in m.ends) for k, m in bands.members.items()}
    kx, ky = rel(node, x.part), rel(node, y.part)
    if not all(k not in bands or k in ends for k in (kx, ky)):
        return otherwise()  # a cable's or a belt's: as before
    if together(entries, kx, ky, ends.get):
        return 0.0
    base = otherwise()
    for k, other in ((kx, ky), (ky, kx)):
        if k in ends and other not in bands:
            if k not in built:  # its ends where built: each on its owner moved by that body's `before`
                built[k] = tuple(end_of(node, p, {o: before(befores.get(o))}).point
                                 for p, o in zip(bands.members[k].ends, ends[k]))
            got = member_scale(entries, decl.planar[3], axis, [bands.ends.get((k, ("step", j))) for j in
                                                                range(len(steps))],
                               [moves.get(other) for _, moves in steps], decl.ts,
                               [st for (name, _), st in bands._solved.items() if name == k], MEMBER_SAFETY, ends[k],
                               other, built[k], before(befores.get(other)))
            return base if got is None else min(base, got)
    return base


def _piece_edge(piece):
    """A cable piece's centre line (`cables.path`'s `PathLine` or `PathArc`) as an edge, or None (degenerate)."""
    a, b = gp_Pnt(*piece.start), gp_Pnt(*piece.end)
    try:
        if hasattr(piece, "mid"):
            arc = GC_MakeArcOfCircle(a, gp_Pnt(*piece.mid), b)
            return BRepBuilderAPI_MakeEdge(arc.Value()).Edge() if arc.IsDone() else None
        return BRepBuilderAPI_MakeEdge(a, b).Edge() if a.Distance(b) > 1e-7 else None
    except Exception:  # noqa: BLE001  builtin-ok: OCCT's own refusal of a degenerate line: measured exactly
        return None


def cable_gap(bands, units: dict, x, y, moves: dict, key) -> float | None:
    """A lower bound on a re-solved cable's distance to a rigid unit at a probe (`_refine`), read off the cable's solve
    alone, before its pipes are drawn (`_Bands.placed`, most of a probe's cost): each piece it would sweep, but those of
    the spans the pair leaves out (`_Bands.cleared`), by its centre line's distance to the unit's solids less the
    pipe's radius (the span's bundle's, else the cable's: as `cable_shape` draws it), the solve moved as `placed`
    moves it. None for any other pair, a piece with no centre line, or a centre line's point inside the unit (its
    faces' distance would not say so)."""
    kx, ky = rel(bands.node, x.part), rel(bands.node, y.part)
    for k, ko, other in ((kx, ky, y), (ky, kx, x)):
        belt = bands.belts.get(k)
        if belt is None or k in bands.members or not _is_cable(belt) or ko in bands:
            continue
        solved = bands.solved(k, moves, key)
        shift = np.asarray(bands.shift(k, moves), dtype=float)
        left = bands.cleared(k, other.part, moves, key)
        rho = {f"span{f.index}": f.rho for f in solved.free if f.rho is not None}
        r = belt.spec.od.value / 2
        tx, ty = (None, moves.get(ko)) if other is y else (moves.get(ko), None)
        tx, ty = _lift(bands, x, y, *_allowed(bands, x, y, tx, ty))
        t = ty if other is y else tx
        unit = _unit(units, other)
        shape = unit.shape if t is None else unit.shape.Moved(TopLoc_Location(t))
        around, found = unit.box_at(t), []
        for tag, piece in drawn(solved, free_only=True):
            if int(tag[len("span"):]) in left:
                continue
            edge = _piece_edge(piece)
            if edge is None:
                return None
            if any(abs(c) > 1e-12 for c in shift):
                edge = edge.Moved(TopLoc_Location(_translation(shift)))
            box = Bnd_Box()
            BRepBndLib.Add_s(edge, box, False)
            found.append((box.Distance(around) - rho.get(tag, r), len(found), edge, rho.get(tag, r),
                          gp_Pnt(*(np.asarray(piece.start, dtype=float) + shift))))
        lo = math.inf
        for gap, _, edge, radius, _ in sorted(found, key=lambda f: f[:2]):
            if gap >= lo:  # a centre line's box bounds its distance from below
                break
            dist = BRepExtrema_DistShapeShape(edge, shape)
            if not dist.IsDone() or dist.NbSolution() < 1:
                return None
            lo = min(lo, dist.Value() - radius)
        marks = [f[4] for f in found]
        if around.IsVoid() or around.SquareExtent() <= (2 * max([r, *rho.values()])) ** 2 or unit.holds(marks, t):
            return None  # a piece inside the unit, or a unit small enough to lie inside a pipe
        return lo - SWEPT_MARGIN
    return None


def _translation(v):
    out = gp_Trsf()
    out.SetTranslation(gp_Vec(*map(float, v)))
    return out
