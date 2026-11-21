"""A cable's path (W1 spec §4): free spans between oriented points, each the shortest arc-line-arc at its radius,
and the in-chain section on a drag chain's neutral line. Pure Python (numpy): the kernel reads the waypoints' frames
and draws the pieces; everything here is arithmetic, so the worst pose is sampled without OpenCascade.

A free span runs from `a` (a point and the direction the cable runs there) to `b`: an arc leaving along `a`'s
direction, a straight tangent, an arc arriving along `b`'s. Each arc lies in the plane of its direction and the
tangent and turns at most 180deg. Its length is R·θ₁ + s + R·θ₂, never less than the straight line between its ends.

The tangent's direction d solves  b − a = R·tan(θ₁/2)·(u + d) + s·d + R·tan(θ₂/2)·(d + v)  (u, v the ends'
directions, θ₁ = ∠(u, d), θ₂ = ∠(d, v), s ≥ 0). In a plane it is exact: the four words LSL, RSR, LSR, RSL. Off a
plane, Newton's method on the sphere from the chord and from the four planar words of the problem laid into the plane
of u and b − a; the shortest that converges. Where none exists the span can't turn at R (`room` says how far apart
its ends must be).

The worst pose is sampled (`sample`): every slide that moves a span's ends apart at 1mm steps, its stroke's ends
included, a swing at the step that keeps the same bound; a span's length changes no faster than its ends' relative
position while it keeps its word, so half a step per motion, added, makes the sampled worst never short of the true
one. Where its word may change between two neighbouring samples (the length can jump there, or the span stop
turning), the step is refined down to 0.01mm (`_refine`); off a plane, where a word ends is read to
first order, its straight's reach to 0 included (`_straight_reach`).

All lengths mm, angles radians (a swing's positions degrees)."""
import math
from collections import OrderedDict
from dataclasses import dataclass, field

import numpy as np

from aicad.cards._core import Source
from aicad.parts.drive_data import Factor

TURN_TOL = 1e-9   # rad: a planar word's turn this close to 180deg (or to 0) is taken as it
SOLVE_TOL = 1e-9  # mm (per mm of span): the span's closing error that counts as solved
COPLANAR = 1e-9   # |v·n| under this, n the normal of the plane of u and b − a: the span is planar, solved exactly
NEWTON_STEPS = 40
FAN = 12  # Decision 1's fallback: a span no seed closes is sought again from this many fixed directions (`_fan`)
FAN_STEPS = 30  # the fallback's damped Newton steps
FAN_BATCH = 2048  # spans the fallback solves at once (FAN rows each)
PIECE_TOL = 1e-6  # mm: a piece shorter than this is left out of the path
STRAIGHT_TOL = 1e-7  # rad: an arc turning less than this is no turn (acos noise on a straight span; OCCT-051)


@dataclass(frozen=True)
class Way:
    """An oriented point: `point` (mm) and `direction` (a unit vector), the way the cable runs there."""

    point: tuple
    direction: tuple


@dataclass(frozen=True)
class PathArc:
    """A circular arc from `start` to `end` round `centre`, through `mid`, turning `angle` (rad) at `radius`; it
    leaves `start` along `tangent` (a unit vector)."""

    start: tuple
    mid: tuple
    end: tuple
    centre: tuple
    angle: float
    radius: float
    tangent: tuple

    @property
    def length(self) -> float:
        return self.radius * self.angle

    @property
    def end_tangent(self) -> tuple:
        """The direction it arrives at `end` along."""
        side = np.subtract(self.centre, self.start) / self.radius
        t = math.cos(self.angle) * np.asarray(self.tangent) + math.sin(self.angle) * side
        return tuple(float(c) for c in t / np.linalg.norm(t))


@dataclass(frozen=True)
class PathLine:
    """A straight piece from `start` to `end`."""

    start: tuple
    end: tuple

    @property
    def length(self) -> float:
        return math.dist(self.start, self.end)

    @property
    def tangent(self) -> tuple:
        d = np.subtract(self.end, self.start)
        n = float(np.linalg.norm(d))
        return tuple(float(c) for c in d / n) if n > 0 else (1.0, 0.0, 0.0)

    @property
    def end_tangent(self) -> tuple:
        return self.tangent


@dataclass(frozen=True)
class FreeSpan:
    """A free span solved: `a` and `b` its ends, `radius`, `turns` its two arcs' angles (rad), `straight` its
    tangent's length and `direction` its unit direction, its `pieces` in order (an `PathArc`, a `PathLine`, an `PathArc`, each
    left out when shorter than `PIECE_TOL`)."""

    a: Way
    b: Way
    radius: float
    turns: tuple
    straight: float
    direction: tuple
    pieces: tuple

    @property
    def length(self) -> float:
        return self.radius * (self.turns[0] + self.turns[1]) + self.straight


def _unit(v):
    n = np.linalg.norm(v, axis=-1, keepdims=True)
    return v / np.where(n > 0, n, 1.0)


def _left(u2):
    return np.stack([-u2[..., 1], u2[..., 0]], axis=-1)


def _rot(u2, a):
    c, s = np.cos(a), np.sin(a)
    return np.stack([c * u2[..., 0] - s * u2[..., 1], s * u2[..., 0] + c * u2[..., 1]], axis=-1)


def _ccw(a2, b2):
    """The angle turning left from direction a2 to b2, in [0, 2π)."""
    t = np.mod(np.arctan2(b2[..., 1], b2[..., 0]) - np.arctan2(a2[..., 1], a2[..., 0]), 2 * math.pi)
    return np.where(t > 2 * math.pi - TURN_TOL, 0.0, t)


def _words(q2, u2, v2, R):
    """The four planar words from (0, 0) along u2 to q2 along v2 at R (arrays of N): `(lengths, d2)`, (4, N) and
    (4, N, 2), nan where a word has no span with both arcs turning at most 180deg."""
    zero = np.zeros_like(q2)
    out_l, out_d = [], []
    for s1, s2 in ((1, 1), (-1, -1), (1, -1), (-1, 1)):  # L = +1 (turning left), R = -1
        c1 = zero + s1 * R[..., None] * _left(u2)
        c2 = q2 + s2 * R[..., None] * _left(v2)
        D = c2 - c1
        n = np.linalg.norm(D, axis=-1)
        if s1 == s2:  # an outer tangent: parallel to the centres' line
            ok = n > 1e-12
            d, s = _unit(D), n
        else:  # an inner tangent, crossing it
            ok = n >= 2 * R - 1e-12
            s = np.sqrt(np.maximum(n * n - 4 * R * R, 0.0))
            d = _rot(_unit(D), s1 * np.arctan2(2 * R, s))
        t1 = _ccw(u2, d) if s1 > 0 else _ccw(d, u2)
        t2 = _ccw(d, v2) if s2 > 0 else _ccw(v2, d)
        ok &= (t1 <= math.pi + TURN_TOL) & (t2 <= math.pi + TURN_TOL)
        out_l.append(np.where(ok, R * (t1 + t2) + s, np.nan))
        out_d.append(np.where(ok[..., None], d, np.nan))
    return np.array(out_l), np.array(out_d)


def _residual(w, u, v, R, d):
    """`(r, s, t1, t2)`: what is left of w once the arcs toward and from d are taken (a solution's r lies along d),
    s = r·d, and the arcs' angles."""
    t1 = np.arccos(np.clip(np.sum(u * d, axis=-1), -1.0, 1.0))
    t2 = np.arccos(np.clip(np.sum(d * v, axis=-1), -1.0, 1.0))
    k1 = R * np.tan(np.minimum(t1, math.pi - 1e-6) / 2)
    k2 = R * np.tan(np.minimum(t2, math.pi - 1e-6) / 2)
    r = w - k1[..., None] * (u + d) - k2[..., None] * (d + v)
    return r, np.sum(r * d, axis=-1), t1, t2


def _basis(d):
    """Two unit vectors square to d and to each other (arrays of N)."""
    pick = np.where(np.abs(d[..., :1]) < 0.9, np.array([1.0, 0.0, 0.0]), np.array([0.0, 1.0, 0.0]))
    e1 = _unit(np.cross(d, pick))
    return e1, np.cross(d, e1)


def _newton(w, u, v, R, d, damped: bool = False):
    """Newton's method on the sphere for d from the seeds `d` (N, 3): `(d, ok)`, ok where the span closes within
    `SOLVE_TOL` with s ≥ 0 and both arcs under 180deg. Its residual: the direction of what the arcs leave of w, less
    d, in two coordinates square to d. `damped` (the fallback fan's, `FAN`): `FAN_STEPS` steps of at most 0.25 rad,
    each halved (up to 6 times) while it would leave a larger residual."""
    h = 1e-7
    zero = np.zeros(d.shape[0])
    cap, steps = (0.25, FAN_STEPS) if damped else (0.5, NEWTON_STEPS)

    def gap(d0, e1, e2, a, b):
        d1 = _unit(d0 + a[..., None] * e1 + b[..., None] * e2)
        r, *_ = _residual(w, u, v, R, d1)
        g = _unit(r) - d1
        return np.stack([np.sum(g * e1, axis=-1), np.sum(g * e2, axis=-1)], axis=-1)

    for _ in range(steps):
        e1, e2 = _basis(d)
        f = gap(d, e1, e2, zero, zero)
        if np.all(np.abs(f) < 1e-13):
            break
        J = np.stack([(gap(d, e1, e2, zero + h, zero) - f) / h, (gap(d, e1, e2, zero, zero + h) - f) / h], axis=-1)
        det = J[..., 0, 0] * J[..., 1, 1] - J[..., 0, 1] * J[..., 1, 0]
        det = np.where(np.abs(det) > 1e-30, det, 1e-30)
        x = -(J[..., 1, 1] * f[..., 0] - J[..., 0, 1] * f[..., 1]) / det
        y = -(-J[..., 1, 0] * f[..., 0] + J[..., 0, 0] * f[..., 1]) / det
        step = np.stack([x, y], axis=-1)
        big = np.linalg.norm(step, axis=-1, keepdims=True)
        step = np.where(big > cap, step * cap / np.where(big > 0, big, 1.0), step)  # at most `cap` rad a step
        if damped:
            now = np.linalg.norm(f, axis=-1)
            for _ in range(6):
                worse = np.linalg.norm(gap(d, e1, e2, step[..., 0], step[..., 1]), axis=-1) > now
                if not worse.any():
                    break
                step = np.where(worse[..., None], step / 2, step)
        d = _unit(d + step[..., :1] * e1 + step[..., 1:] * e2)
    r, s, t1, t2 = _residual(w, u, v, R, d)
    closed = np.linalg.norm(r - s[..., None] * d, axis=-1) <= SOLVE_TOL * np.maximum(1.0, np.linalg.norm(w, axis=-1))
    return d, closed & (s >= -SOLVE_TOL) & (t1 <= math.pi - 1e-6) & (t2 <= math.pi - 1e-6)


def _fan(m: int):
    """`m` fixed directions spread evenly over the sphere (a Fibonacci lattice): (m, 3)."""
    i = np.arange(m) + 0.5
    phi, theta = np.arccos(1 - 2 * i / m), math.pi * (1 + 5 ** 0.5) * i
    return np.stack([np.cos(theta) * np.sin(phi), np.sin(theta) * np.sin(phi), np.cos(phi)], axis=-1)


_FAN_SEEDS = _fan(FAN)


def _fanned(w, u, v, R):
    """Decision 1's fallback for the off-plane spans no seed closed (n of them): damped Newton from each of the
    `FAN` fixed directions, the shortest that closes: `(length, d)`, (n,) and (n, 3), nan where none closes. Still a
    function of the span alone (no warm start), so the sampler's bound holds."""
    n, m = len(w), FAN
    rows = np.repeat(np.arange(n), m)
    d, ok = _newton(w[rows], u[rows], v[rows], R[rows], np.tile(_FAN_SEEDS, (n, 1)), damped=True)
    _, s, t1, t2 = _residual(w[rows], u[rows], v[rows], R[rows], d)
    length = np.where(ok, R[rows] * (t1 + t2) + s, np.inf).reshape(n, m)
    k = np.argmin(length, axis=1)
    best = length[np.arange(n), k]
    found = np.isfinite(best)
    return np.where(found, best, np.nan), np.where(found[..., None], d.reshape(n, m, 3)[np.arange(n), k], np.nan)


WORDS = ((1, 1), (-1, -1), (1, -1), (-1, 1))  # each planar word's two turns: L = +1 (turning left), R = -1


def solve(P, U, Q, V, R, stop: bool = False):
    """The shortest arc-line-arc from (P, U) to (Q, V) at R for N spans at once (arrays (N, 3); R (N,) or a number):
    `(length, d)`, length (N,) nan where none exists, d (N, 3) its tangent's direction. `stop` (the
    sampler's): once one span is confirmed to have none, the rest still unsolved are left unread, their length inf (a
    planar span with no word, or a fallback fan batch with a span none of its seeds closes)."""
    length, d, _, _ = _solve(P, U, Q, V, R, stop)
    return length, d


def _solve(P, U, Q, V, R, stop: bool = False):
    """`solve`'s work, and the side each arc turns toward: `(length, d, side1, side2)`, side1 the unit vector from P
    to the first arc's centre (square to u), side2 from the line's end to the second's (square to d). A half turn's
    side is the word's, since u and d alone can't say it (u + d = 0). `stop`: `solve`'s."""
    P, U, Q, V = (np.atleast_2d(np.asarray(x, dtype=float)) for x in (P, U, Q, V))
    U, V = _unit(U), _unit(V)
    R = np.broadcast_to(np.asarray(R, dtype=float), P.shape[:1]).copy()
    w = Q - P
    # the plane through P holding u and w (u and v when w lies along u; any plane holding u when v does too)
    n = np.cross(U, w)
    weak = np.linalg.norm(n, axis=-1) < 1e-9 * np.maximum(1.0, np.linalg.norm(w, axis=-1))
    n = np.where(weak[..., None], np.cross(U, V), n)
    weak = np.linalg.norm(n, axis=-1) < 1e-12
    n = _unit(np.where(weak[..., None], _basis(U)[0], n))
    e2 = np.cross(n, U)
    q2 = np.stack([np.sum(w * U, axis=-1), np.sum(w * e2, axis=-1)], axis=-1)
    v2 = _unit(np.stack([np.sum(V * U, axis=-1), np.sum(V * e2, axis=-1)], axis=-1))
    u2 = np.broadcast_to(np.array([1.0, 0.0]), q2.shape)
    lengths, d2s = _words(q2, u2, v2, R)
    flat = np.abs(np.sum(V * n, axis=-1)) < COPLANAR
    best_l, best_d = np.full(P.shape[0], np.nan), np.full(P.shape, np.nan)
    best_s = np.zeros((P.shape[0], 2))
    for k in range(4):  # in a plane the words are exact
        d3 = d2s[k][..., :1] * U + d2s[k][..., 1:] * e2
        better = flat & ~np.isnan(lengths[k]) & ~(lengths[k] >= best_l)
        best_l = np.where(better, lengths[k], best_l)
        best_d = np.where(better[..., None], d3, best_d)
        best_s = np.where(better[..., None], np.array(WORDS[k], dtype=float), best_s)
    idx = np.nonzero(~flat)[0]
    if stop and len(idx) and np.isnan(best_l[flat]).any():  # a planar span confirmed to have none: read no further
        best_l[idx] = np.inf
        idx = idx[:0]
    if len(idx):
        w_, u_, v_, R_ = w[idx], U[idx], V[idx], R[idx]
        seeds = [_unit(w_)]
        for k in range(4):
            d3 = d2s[k][idx][..., :1] * u_ + d2s[k][idx][..., 1:] * e2[idx]
            seeds.append(np.where(np.isnan(d3), _unit(w_), d3))
        sub_l, sub_d = np.full(len(idx), np.nan), np.full((len(idx), 3), np.nan)
        k = len(idx)  # the five seeds solved at once (a fifth of the calls: a span that can't turn runs every step)
        many = [np.concatenate([x] * len(seeds)) for x in (w_, u_, v_, R_)]
        d_all, ok_all = _newton(*many, np.concatenate(seeds))
        _, s_all, t1_all, t2_all = _residual(*many, d_all)
        for j in range(len(seeds)):  # in the seeds' order, as one by one: the first of equal lengths kept
            rows = slice(j * k, (j + 1) * k)
            d, ok = d_all[rows], ok_all[rows]
            length = R_ * (t1_all[rows] + t2_all[rows]) + s_all[rows]
            better = ok & ~(length >= sub_l - 1e-9)
            sub_l = np.where(better, length, sub_l)
            sub_d = np.where(better[..., None], d, sub_d)
        lost = np.nonzero(np.isnan(sub_l))[0]
        for i in range(0, len(lost), FAN_BATCH):  # no seed closed: the fixed fan, damped (the five seeds all
            j = lost[i:i + FAN_BATCH]             # fell back to the chord where an end faces away, a false "no span")
            sub_l[j], sub_d[j] = _fanned(w_[j], u_[j], v_[j], R_[j])
            if stop and np.isnan(sub_l[j]).any():  # one confirmed to have none: the rest left unread
                sub_l[lost[i + FAN_BATCH:]] = np.inf
                break
        best_l[idx], best_d[idx] = sub_l, sub_d
    # in a plane, each arc's centre is left of its tangent (n × t) for an L, right for an R; off it, toward d (from
    # u) and toward v (from d), each arc under 180deg there; a turn of 0 takes any square side (it is no piece)
    side1 = np.where(flat[..., None], best_s[..., :1] * np.cross(n, U), best_d - np.sum(best_d * U, axis=-1,
                                                                                         keepdims=True) * U)
    side2 = np.where(flat[..., None], best_s[..., 1:] * np.cross(n, best_d), V - np.sum(V * best_d, axis=-1,
                                                                                         keepdims=True) * best_d)
    side1 = np.where(np.linalg.norm(side1, axis=-1, keepdims=True) > 1e-12, side1, _basis(U)[0])
    side2 = np.where(np.linalg.norm(side2, axis=-1, keepdims=True) > 1e-12, side2, _basis(U)[0])
    return best_l, best_d, _unit(side1), _unit(side2)


def _floats(v) -> tuple:
    return tuple(float(c) for c in v)


def _arc(start, tangent, side, angle, R) -> PathArc:
    """The arc leaving `start` along `tangent`, turning `angle` round the centre at R along `side` (a unit vector
    square to `tangent`)."""
    t, side = np.asarray(tangent, dtype=float), np.asarray(side, dtype=float)
    centre = np.asarray(start, dtype=float) + R * side

    def at(a):
        return _floats(centre - R * math.cos(a) * side + R * math.sin(a) * t)

    return PathArc(_floats(start), at(angle / 2), at(angle), _floats(centre), angle, R, _floats(t))


def span(a: Way, b: Way, radius: float) -> FreeSpan | None:
    """The free span from `a` to `b` at `radius`, its pieces in order; None when none turns at it. Drawn forward from
    `a`, each arc round its own centre (a half turn too), the line between."""
    return spans([(a, b, radius)])[0]


def spans(problems) -> list:
    """`span` of each `(a, b, radius)` of `problems`, solved at once (a sweep's cell reads a cable at
    nine poses; one solve of them all, not nine)."""
    if not problems:
        return []
    length, d, side1, side2 = _solve([a.point for a, _, _ in problems], [a.direction for a, _, _ in problems],
                                     [b.point for _, b, _ in problems], [b.direction for _, b, _ in problems],
                                     [r for _, _, r in problems])
    return [_assemble(a, b, r, length[i], d[i], side1[i], side2[i]) for i, (a, b, r) in enumerate(problems)]


def _assemble(a: Way, b: Way, radius: float, length, d, side1, side2) -> FreeSpan | None:
    """The span `_solve` found (`length`, its tangent's direction `d`, its arcs' sides), as pieces."""
    if np.isnan(length):
        return None
    u = np.asarray(a.direction, dtype=float) / np.linalg.norm(a.direction)
    v = np.asarray(b.direction, dtype=float) / np.linalg.norm(b.direction)
    t1 = math.acos(max(-1.0, min(1.0, float(np.dot(u, d)))))
    t2 = math.acos(max(-1.0, min(1.0, float(np.dot(d, v)))))
    # a turn under STRAIGHT_TOL is none: on a straight span acos reads a direction 1ulp off as 1.5e-8rad, and the
    # micro-arcs it drew (1e-6mm at R68) swept invalid, short pipes (OCCT-051); the line takes up their length
    t1, t2 = (0.0 if t < STRAIGHT_TOL else t for t in (t1, t2))
    s = max(float(length) - radius * (t1 + t2), 0.0)
    pieces, here = [], np.asarray(a.point, dtype=float)
    if radius * t1 > PIECE_TOL:
        pieces.append(_arc(here, u, side1, t1, radius))
        here = np.asarray(pieces[-1].end)
    there = here + s * d
    if s > PIECE_TOL:
        pieces.append(PathLine(_floats(here), _floats(there)))
    if radius * t2 > PIECE_TOL:
        pieces.append(_arc(there, d, side2, t2, radius))
    return FreeSpan(a, b, radius, (t1, t2), s, _floats(d), tuple(pieces))


_FROM_ORIGIN: OrderedDict = OrderedDict()  # `moved_span`'s solves by their rounded problem, the last 8192 used


def _from_origin(keys: list) -> list:
    """The span of each rounded problem (`_origin_problem`) from the origin, kept for reuse (`_FROM_ORIGIN`); those
    not kept yet solved at once (`spans`)."""
    missing = list(dict.fromkeys(k for k in keys if k not in _FROM_ORIGIN))
    for k, found in zip(missing, spans([(Way((0.0, 0.0, 0.0), u), Way(rel, v), r) for rel, u, v, r in missing])):
        _FROM_ORIGIN[k] = found
    out = []
    for k in keys:
        _FROM_ORIGIN.move_to_end(k)
        out.append(_FROM_ORIGIN[k])
    while len(_FROM_ORIGIN) > 8192:
        _FROM_ORIGIN.popitem(last=False)
    return out


def _origin_problem(a: Way, b: Way, radius: float) -> tuple:
    """`moved_span`'s problem: `b`'s place relative to `a` and the two directions, rounded (1e-9mm, 1e-12)."""
    return (tuple(round(q - p, 9) + 0.0 for p, q in zip(a.point, b.point)),
            tuple(round(c, 12) + 0.0 for c in a.direction), tuple(round(c, 12) + 0.0 for c in b.direction), radius)


def _moved_to(found: FreeSpan | None, a: Way, b: Way, radius: float) -> FreeSpan | None:
    if found is None:
        return None
    shift = np.asarray(a.point, dtype=float)

    def move(p):
        return _floats(np.add(p, shift))

    return FreeSpan(a, b, radius, found.turns, found.straight, found.direction,
                tuple(moved_piece(p, move) for p in found.pieces))


def moved_span(a: Way, b: Way, radius: float) -> FreeSpan | None:
    """`span(a, b, radius)`, solved once for `b`'s place relative to `a` and the two directions (rounded to 1e-9mm and
    1e-12) and moved to `a`: a sweep re-solves a cable at every step, and a span whose two ends a step shifts alike
    (both on one carriage, or both still) is then the same span shifted (Measured 11)."""
    return moved_spans([(a, b, radius)])[0]


def moved_spans(problems) -> list:
    """`moved_span` of each `(a, b, radius)` of `problems`, the same rounded problems solved at once (`spans`)."""
    found = _from_origin([_origin_problem(a, b, r) for a, b, r in problems])
    return [_moved_to(f, a, b, r) for f, (a, b, r) in zip(found, problems)]


def room(a: Way, b: Way, radius: float, reach: float = 4.0) -> float | None:
    """How far apart `a` and `b` must be, along the line from `a` to `b` with their directions kept, for a span at
    `radius` (the least at which one exists, to 0.5mm); None when no distance up to |ab| + `reach`·radius gives one
    (a port must turn instead)."""
    P, Q = np.asarray(a.point, dtype=float), np.asarray(b.point, dtype=float)
    gap = float(np.linalg.norm(Q - P))
    bearing = (Q - P) / gap if gap > 0 else np.asarray(a.direction, dtype=float)
    ds = np.arange(math.ceil(gap * 2) / 2, gap + reach * radius + 0.5, 0.5)
    if not len(ds):
        return None
    n = len(ds)
    lengths, _ = solve(np.broadcast_to(P, (n, 3)), np.broadcast_to(a.direction, (n, 3)), P + ds[:, None] * bearing,
                       np.broadcast_to(b.direction, (n, 3)), radius)
    ok = np.nonzero(~np.isnan(lengths))[0]
    return None if not len(ok) else float(ds[ok[0]])


# --- the chain section ------------------------------------------------------------------------------------------------

def chain_line(length: float, r: float, h: float, q: float, y: float = 0.0) -> tuple:
    """The in-chain section on a drag chain's neutral line, in the chain's own frame (`aicad.kits.cnc.DragChain`: its
    fixed end at the origin, its runs along +x, its lower run on z = 0): from the fixed bracket (0, y, h/2) along the
    lower run to the bend b = (L − π·r + q)/2, round the half ring of radius r, back along the upper run to the moving
    bracket (q, y, 2r + h/2); `y` the cable's slot across the width. Its length is `length` at every q."""
    b = (length - math.pi * r + q) / 2
    low, top = h / 2, h / 2 + 2 * r
    pieces = []
    if b > PIECE_TOL:
        pieces.append(PathLine((0.0, y, low), (b, y, low)))
    pieces.append(PathArc((b, y, low), (b + r, y, low + r), (b, y, top), (b, y, low + r), math.pi, r, (1.0, 0.0, 0.0)))
    if b - q > PIECE_TOL:
        pieces.append(PathLine((b, y, top), (q, y, top)))
    return tuple(pieces)


def reversed_piece(piece):
    """`piece` run the other way."""
    if isinstance(piece, PathLine):
        return PathLine(piece.end, piece.start)
    return PathArc(piece.end, piece.mid, piece.start, piece.centre, piece.angle, piece.radius,
               tuple(-c for c in piece.end_tangent))


def moved_piece(piece, move):
    """`piece` with its points mapped by `move` (a rigid motion, as a function of a point)."""
    if isinstance(piece, PathLine):
        return PathLine(move(piece.start), move(piece.end))
    t = np.subtract(move(tuple(np.add(piece.start, piece.tangent))), move(piece.start))
    return PathArc(move(piece.start), move(piece.mid), move(piece.end), move(piece.centre), piece.angle, piece.radius,
               _floats(t / np.linalg.norm(t)))


# --- the worst pose, sampled with a bound -----------------------------------------------------------------------------

AICAD_SAMPLING = Source("aicad's own sampling", "a span whose ends move apart is sampled every 1mm of their relative "
                        "motion along a slide, and along a swing at the step that keeps the same 0.5mm bound; between "
                        "two samples where its word may change, refined down to 0.01mm", "typical",
                        note="assumed: no maker or standard samples a cable's path; 1mm keeps the bound added to the "
                             "cut (half a step per motion) under A-620's least band, and 0.01mm is under a cable's "
                             "tolerance anywhere")
STEP = Factor(1.0, AICAD_SAMPLING)  # mm: a slide's sampling step (fitted to its stroke, both ends sampled)
SWING_BOUND = Factor(0.5, AICAD_SAMPLING)  # mm: a swing's step keeps its bound at this, as a slide's 1mm step does
FINE = Factor(0.01, AICAD_SAMPLING)  # mm of the ends' relative motion: `_refine` stops at this width
MAX_POSES = 100_000  # past this every motion's step widens together; the bound grows with it and is reported
REFINE_MAX = 50_000  # solves `_refine` may add to a span's grid: past this it stops wider than FINE, and says so
CHUNK = 20_000  # poses solved at once
SAFETY = 0.5  # `_reading`'s margin is taken at this fraction of its estimate (an estimate off a plane)
WORD_TURN = 1e-3  # rad: an arc turning less than this has no side worth comparing (`_differ`)


@dataclass(frozen=True)
class Motion:
    """A motion as the sampler reads it: `lo`, `hi`, `at` (its range and where it is built: mm along a slide, deg of
    a swing), `turn` (a swing)."""

    lo: float
    hi: float
    at: float
    turn: bool = False


@dataclass(frozen=True)
class Sampled:
    """A free span sampled over the motions that move its ends apart (`motions`, their indices): `worst` its longest
    sampled length plus `bound`, at `worst_at` (a position per motion, in `motions`' order), `shortest` its shortest
    at `shortest_at`, `poses` how many were solved, `steps` each motion's step, `broken` the first pose found at which
    it can't turn at its radius (None: none), `broken_at` every such pose found (an array, (k, m): a position per
    motion), for the room a turn needs to be read there without solving the grid again. A span found
    broken is sampled no further (W1: its length and reaches fail whatever the rest reads): its worst and
    shortest are nan, `poses` the ones read. `refined`: how many of `poses` were solved between
    neighbouring samples near a change of the span's word (`_refine`), and `fine` the width (mm of the ends' relative
    motion) its refinement stopped at: `FINE`, or wider where it ran out of `REFINE_MAX` (0: nothing to refine)."""

    motions: tuple
    worst: float
    worst_at: tuple
    shortest: float
    shortest_at: tuple
    bound: float
    poses: int
    steps: tuple
    broken: tuple | None
    broken_at: object = field(default=None, compare=False, repr=False)
    refined: int = 0
    fine: float = 0.0


def _rotate(points, dirs, origin, axis, degrees):
    """Points and directions (N, 3) turned about the line through `origin` along `axis` by `degrees` (N,)."""
    k = np.asarray(axis, dtype=float)
    k = k / np.linalg.norm(k)
    t = np.radians(degrees)[:, None]
    c, s = np.cos(t), np.sin(t)

    def turn(v):
        return v * c + np.cross(k, v) * s + k * (v @ k)[:, None] * (1 - c)

    o = np.asarray(origin, dtype=float)
    return turn(points - o) + o, turn(dirs)


class PoseTable:
    """E2: a body's world transform over its coordinate, from where it is built (`world(value)`: a 3x4 matrix, the
    kernel's), each value's read once. Called with values (N,): `(R, t)`, (N, 3, 3) and (N, 3), a point p going to
    R·p + t. Equal by `key` (the body and its motion), so two waypoints on one body move together."""

    def __init__(self, key, world, lo: float, hi: float, at: float):
        self.key, self.world, self.lo, self.hi, self.at = key, world, lo, hi, at
        self._read: dict = {}

    def __eq__(self, other) -> bool:
        return isinstance(other, PoseTable) and other.key == self.key

    def __hash__(self) -> int:
        return hash(self.key)

    def __repr__(self) -> str:
        return f"PoseTable({self.lo:g} to {self.hi:g})"

    def matrix(self, v: float) -> np.ndarray:
        v = float(v)
        got = self._read.get(v)
        if got is None:
            got = self._read[v] = np.asarray(self.world(v), dtype=float)
        return got

    def __call__(self, values):
        values = np.asarray(values, dtype=float)
        unique, back = np.unique(values, return_inverse=True)
        mats = np.stack([self.matrix(v) for v in unique])[back.reshape(-1)]
        return mats[:, :, :3], mats[:, :, 3]

    def speed(self, points, dirs) -> tuple:
        """`(mm, rad)` per unit of its coordinate: the fastest any of `points` moves and the fastest the body turns,
        read at `RATE_SAMPLES` steps over its range, the steps within `RATE_HOT` of the fastest halved again until the
        fastest grows by less than `RATE_SETTLED` (or `RATE_ROUNDS`: near a four-bar's toggle a link races, faster
        than any fixed step reads), `RATE_MARGIN` on top (as `mech.Linkage.rates`)."""
        if self.hi - self.lo <= 0:
            return 0.0, 0.0
        vs = np.linspace(self.lo, self.hi, RATE_SAMPLES + 1)
        best = None
        for _ in range(RATE_ROUNDS + 1):
            R, t = self(vs)
            moved = np.einsum("kij,nj->kni", R, points) + t[:, None, :]
            h = np.diff(vs)
            speeds = np.max(np.linalg.norm(np.diff(moved, axis=0), axis=-1), axis=1) / h
            rel = np.einsum("kji,kjl->kil", R[:-1], R[1:])  # each step's turn, R_k^T R_k+1
            turns = np.arccos(np.clip((np.trace(rel, axis1=1, axis2=2) - 1) / 2, -1.0, 1.0)) / h
            now = (float(speeds.max()), float(turns.max()))
            if best is not None and now[0] <= best[0] * (1 + RATE_SETTLED) and now[1] <= best[1] * (1 + RATE_SETTLED):
                best = (max(best[0], now[0]), max(best[1], now[1]))
                break
            best = now if best is None else (max(best[0], now[0]), max(best[1], now[1]))
            hot = (speeds >= RATE_HOT * now[0]) | (turns >= RATE_HOT * now[1])
            vs = np.sort(np.concatenate([vs, (vs[:-1][hot] + vs[1:][hot]) / 2]))
        return best[0] * RATE_MARGIN, best[1] * RATE_MARGIN


RATE_SAMPLES = 64  # a pose table's steps for its rate (as `mech.Linkage.rates`)
RATE_MARGIN = 1.25  # its margin: between samples a body may move faster than the chord says
RATE_HOT = 0.5  # the steps halved again: within this fraction of the fastest
RATE_SETTLED = 0.01  # done when a round grows the fastest by less than this
RATE_ROUNDS = 12  # at most this many rounds (a step 1/4096 of the first)


def _posed(moves: dict, keys) -> list:
    """The pose moves of `keys` in `moves`, in their order (the innermost first): `[(rank, column, table), ...]`,
    or [] when none is a pose."""
    return sorted((moves[k][2], j, moves[k][1]) for j, k in enumerate(keys)
                  if moves.get(k) is not None and moves[k][0] == "pose")


def _place(way: Way, moves: dict, keys, ats, grid):
    """`way` at each pose of `grid` (N, m: a position per sampled motion, `keys` their indices, `ats` where each is
    built): its turns first, then its shifts (as `aicad.checks.combine` moves a unit); a waypoint with poses (E2:
    every move of it one) by each in turn, the innermost first."""
    n = grid.shape[0]
    posed = _posed(moves, keys)
    if posed:
        p = np.broadcast_to(np.asarray(way.point, dtype=float), (n, 3)).copy()
        d = np.broadcast_to(np.asarray(way.direction, dtype=float), (n, 3)).copy()
        for _, j, table in posed:
            R, t = table(grid[:, j])
            p, d = np.einsum("nij,nj->ni", R, p) + t, np.einsum("nij,nj->ni", R, d)
        return p, d
    p = np.broadcast_to(np.asarray(way.point, dtype=float), (n, 3)).copy()
    d = np.broadcast_to(np.asarray(way.direction, dtype=float), (n, 3)).copy()
    for j, k in enumerate(keys):
        move = moves.get(k)
        if move is not None and move[0] == "turn":
            p, d = _rotate(p, d, move[1], move[2], grid[:, j] - ats[j])
    for j, k in enumerate(keys):
        move = moves.get(k)
        if move is not None and move[0] == "shift":
            p = p + np.outer(grid[:, j] - ats[j], np.asarray(move[1], dtype=float))
    return p, d


def _relative(moves_a: dict, moves_b: dict, k) -> float:
    """How fast motion `k` (a slide) moves the two ends apart, mm per mm."""
    va = np.asarray(moves_a[k][1] if k in moves_a else (0.0, 0.0, 0.0), dtype=float)
    vb = np.asarray(moves_b[k][1] if k in moves_b else (0.0, 0.0, 0.0), dtype=float)
    return float(np.linalg.norm(va - vb))


# --- refining between samples where the span's word may change ---------------------------------------

@dataclass(frozen=True)
class _Reading:
    """Solved spans as `_refine` compares them (arrays of N): each arc's turn (`t1`, `t2`, rad) and side (`side1`,
    `side2`, `_solve`'s unit vectors), and `margin`: how far (mm) the ends may move relative to each other before the
    span's word can stop existing, so that the length could jump (Decision 33)."""

    t1: np.ndarray
    t2: np.ndarray
    side1: np.ndarray
    side2: np.ndarray
    margin: np.ndarray

    def take(self, rows) -> "_Reading":
        return _Reading(self.t1[rows], self.t2[rows], self.side1[rows], self.side2[rows], self.margin[rows])

    @staticmethod
    def joined(*readings) -> "_Reading":
        return _Reading(*(np.concatenate([getattr(r, k) for r in readings]) for k in
                          ("t1", "t2", "side1", "side2", "margin")))


def _flat(U, V, w) -> np.ndarray:
    """Where a span lies in a plane, as `_solve` reads it: |v·n| under `COPLANAR`, n the normal of the plane of u and
    w = b − a (of u and v when w lies along u; any plane holding u when v does too). Arrays of N."""
    n = np.cross(U, w)
    weak = np.linalg.norm(n, axis=-1) < 1e-9 * np.maximum(1.0, np.linalg.norm(w, axis=-1))
    n = np.where(weak[..., None], np.cross(U, V), n)
    weak = np.linalg.norm(n, axis=-1) < 1e-12
    n = _unit(np.where(weak[..., None], _basis(U)[0], n))
    return np.abs(np.sum(V * n, axis=-1)) < COPLANAR


def _straight_reach(u, v, R, d, s) -> np.ndarray:
    """How far (mm) the ends may move relative to each other before a span's straight `s` can reach 0, to first order:
    s/|∇s|, ∇s the straight's gradient over w = b − a with the directions held. The closing equation w = F(d, s) =
    R·tan(θ₁/2)·(u + d) + s·d + R·tan(θ₂/2)·(d + v) has the Jacobian [∂F/∂d (two directions on the sphere, by
    central differences), d]; s's row of its inverse is c/(d·c), c the cross product of the two d columns, so s/|∇s| =
    s·|d·c|/|c| (off a plane s moves up to about 5x faster than the end the
    margin read, and the word ended unseen between two samples). Arrays of N; 0 where the Jacobian is singular."""
    h = 1e-6
    e1, e2 = _basis(d)
    R = np.broadcast_to(np.asarray(R, dtype=float), s.shape)

    def closing(dd):
        dd = _unit(dd)
        k1 = R * np.tan(np.minimum(np.arccos(np.clip(np.sum(u * dd, axis=-1), -1.0, 1.0)), math.pi - 1e-6) / 2)
        k2 = R * np.tan(np.minimum(np.arccos(np.clip(np.sum(dd * v, axis=-1), -1.0, 1.0)), math.pi - 1e-6) / 2)
        return k1[..., None] * (u + dd) + k2[..., None] * (dd + v) + s[..., None] * dd

    c = np.cross((closing(d + h * e1) - closing(d - h * e1)) / (2 * h),
                 (closing(d + h * e2) - closing(d - h * e2)) / (2 * h))
    size = np.linalg.norm(c, axis=-1)
    return s * np.abs(np.sum(d * c, axis=-1)) / np.where(size > 0, size, np.inf)


def _reading(P, U, Q, V, R, length, d, side1, side2) -> _Reading:
    """The `_Reading` of spans `_solve` found (arrays of N). A word stops existing only where an arc's turn reaches a
    half turn or, where the arcs turn opposite ways, where the two circles meet (the straight 0 long): an outer word's
    straight runs along its circles' centres D, so an arc's turn reaches 180deg only once D has moved
    |D|·sin(180deg − turn) (or |D| from under 90deg); an inner word's turns change faster, by up to (s + 2R)/(|D|·s)
    rad per mm, and its circles meet once |D| − 2R = s²/(√(s² + 4R²) + 2R) is used up. Exact in a plane. Off it a
    word whose arcs turn in nearly square planes reads as outer, but ends where its straight reaches 0, and the
    straight moves faster than its ends: there the margin is also bounded by the
    straight's own reach (`_straight_reach`, to first order). Each taken at `SAFETY` of itself: a straight ending at a
    fold (a square root, as an inner word's does) comes in at half its first-order reach."""
    u, v = _unit(np.asarray(U, dtype=float)), _unit(np.asarray(V, dtype=float))
    P = np.asarray(P, dtype=float)
    t1 = np.arccos(np.clip(np.sum(u * d, axis=-1), -1.0, 1.0))
    t2 = np.arccos(np.clip(np.sum(d * v, axis=-1), -1.0, 1.0))
    s = np.maximum(length - R * (t1 + t2), 0.0)
    end1 = P + R * (np.sin(t1)[..., None] * u + (1 - np.cos(t1))[..., None] * side1)
    D = end1 + s[..., None] * d + R * side2 - (P + R * side1)
    n = np.linalg.norm(D, axis=-1)
    inner = np.sum(np.cross(u, side1) * np.cross(d, side2), axis=-1) < 0
    lever = np.where(inner, n * s / (s + 2 * R), n)
    margin = np.minimum(np.sin(np.minimum(math.pi - t1, math.pi / 2)), np.sin(np.minimum(math.pi - t2, math.pi / 2)))
    margin = np.maximum(margin, 0.0) * lever
    margin = np.where(inner, np.minimum(margin, s * s / (np.sqrt(s * s + 4 * R * R) + 2 * R)), margin)
    off = ~_flat(u, v, np.asarray(Q, dtype=float) - P) & np.isfinite(length)
    if off.any():  # off a plane, the straight's own reach too
        margin[off] = np.minimum(margin[off], _straight_reach(u[off], v[off], np.broadcast_to(R, s.shape)[off],
                                                              d[off], s[off]))
    return _Reading(t1, t2, side1, side2, np.where(np.isfinite(length), SAFETY * margin, 0.0))


def _differ(r0: _Reading, r1: _Reading) -> np.ndarray:
    """Where two readings' words differ: an arc that turns at both (over `WORD_TURN`) toward another side, or the
    turns jumping by a quarter turn or more (another branch off a plane)."""
    flip = ((r0.t1 > WORD_TURN) & (r1.t1 > WORD_TURN) & (np.sum(r0.side1 * r1.side1, axis=-1) < 0.9)) | \
           ((r0.t2 > WORD_TURN) & (r1.t2 > WORD_TURN) & (np.sum(r0.side2 * r1.side2, axis=-1) < 0.9))
    return flip | (np.abs(r0.t1 - r1.t1) + np.abs(r0.t2 - r1.t2) >= math.pi / 2)


def _solved(a: Way, b: Way, radius: float, moves_a: dict, moves_b: dict, keys, ats, poses) -> tuple:
    """The span at each of `poses` (N, m): `(lengths, its reading or None, the rows found broken)`, solved with
    `solve`'s early stop (an unread pose's length inf)."""
    pa, da = _place(a, moves_a, keys, ats, poses)
    pb, db = _place(b, moves_b, keys, ats, poses)
    length, d, side1, side2 = _solve(pa, da, pb, db, radius, stop=True)
    bad = np.nonzero(np.isnan(length))[0]
    if len(bad):
        return length, None, bad
    return length, _reading(pa, da, pb, db, radius, length, d, side1, side2), bad


def _refine(a: Way, b: Way, radius: float, moves_a: dict, moves_b: dict, keys, ats, axes, grid, read: _Reading,
            widths) -> tuple:
    """Between each two neighbouring samples of `grid` (`axes` its motions' positions; `widths` each motion's step
    in mm of the ends' relative motion) that differ in word (`_differ`), or where either's word may stop existing
    within half the step (its `margin`), the midpoint is solved, and each half the same, down to `FINE` (Decision 33:
    the length jumps where the shortest word changes, and a jump up between two samples could be missed): `(poses,
    lengths, solved, fine, broken rows)`, the poses solved and their lengths, `fine` the width it stopped at (0: none
    needed it; wider than `FINE` past `REFINE_MAX` solves). A sample's word holds within its margin, so its length
    rises no faster than the ends' relative motion there: elsewhere the bound holds as it is."""
    counts = [len(x) for x in axes]
    index = np.arange(len(grid)).reshape(counts)
    lo, hi, w = [], [], []
    for j, n in enumerate(counts):
        if n < 2:
            continue
        first = np.take(index, np.arange(n - 1), axis=j).ravel()
        lo.append(first)
        hi.append(first + int(np.prod(counts[j + 1:], dtype=np.int64)))
        w.append(np.full(len(first), widths[j]))
    empty = (np.zeros((0, grid.shape[1])), np.zeros(0), 0, 0.0, None)
    if not lo:
        return empty
    lo, hi, w = np.concatenate(lo), np.concatenate(hi), np.concatenate(w)
    p0, p1, r0, r1 = grid[lo], grid[hi], read.take(lo), read.take(hi)
    found, lengths, solved, fine = [], [], 0, 0.0
    while len(w):
        need = (np.minimum(r0.margin, r1.margin) <= w / 2) | _differ(r0, r1)
        go = need & (w > FINE.value)
        if (need & ~go).any():  # down to FINE: left there
            fine = max(fine, float(w[need & ~go].max()))
        if not go.any():
            break
        if solved + int(go.sum()) > REFINE_MAX:  # out of budget: the width reached is reported
            fine = max(fine, float(w[go].max()))
            break
        p0, p1, r0, r1, w = p0[go], p1[go], r0.take(go), r1.take(go), w[go]
        mid = (p0 + p1) / 2
        got, rm, bad = _solved(a, b, radius, moves_a, moves_b, keys, ats, mid)
        solved += len(mid) - int(np.isinf(got).sum())
        if len(bad):
            return mid, got, solved, fine, bad
        found.append(mid)
        lengths.append(got)
        p0, p1 = np.concatenate([p0, mid]), np.concatenate([mid, p1])
        r0, r1 = _Reading.joined(r0, rm), _Reading.joined(rm, r1)
        w = np.concatenate([w / 2, w / 2])
    if not found:
        return empty[0], empty[1], 0, fine, None
    return np.concatenate(found), np.concatenate(lengths), solved, fine, None


def _pose_rate(a: Way, b: Way, radius: float, moves_a: dict, moves_b: dict, k) -> float:
    """E2: how fast motion `k` changes a span's length at most, per unit of it, where a pose moves an end: each end's
    fastest speed (`PoseTable.speed`, read where the moves applied before it put the end: each of theirs over its
    range) and 2R times the faster turn of either (its arc's change), added. As a swing's (r + 2R)·Δφ, for any
    rigid motion of the ends."""
    speed, turn = 0.0, 0.0
    for way, moves in ((a, moves_a), (b, moves_b)):
        move = moves.get(k)
        if move is None:
            continue
        if move[0] == "shift":
            speed += float(np.linalg.norm(np.asarray(move[1], dtype=float)))
            continue
        if move[0] == "turn":
            o, ax = np.asarray(move[1], dtype=float), np.asarray(move[2], dtype=float)
            ax = ax / np.linalg.norm(ax)
            rel = np.asarray(way.point, dtype=float) - o
            speed += math.radians(1.0) * float(np.linalg.norm(rel - (rel @ ax) * ax))
            turn = max(turn, math.radians(1.0))
            continue
        points = np.asarray(way.point, dtype=float).reshape(1, 3)
        dirs = np.asarray(way.direction, dtype=float).reshape(1, 3)
        for _, _, table in [x for x in _posed(moves, tuple(moves)) if x[0] < move[2]]:  # those inside it
            vs = np.linspace(table.lo, table.hi, INNER_SAMPLES + 1)
            R, t = table(vs)
            points = (np.einsum("kij,nj->kni", R, points) + t[:, None, :]).reshape(-1, 3)
            dirs = np.einsum("kij,nj->kni", R, dirs).reshape(-1, 3)
        v, w = move[1].speed(points, dirs)
        speed, turn = speed + v, max(turn, w)
    return speed + 2 * radius * turn


INNER_SAMPLES = 16  # `_pose_rate`: where a move inside another puts an end, its range at this many steps


def sample(a: Way, b: Way, radius: float, moves_a: dict, moves_b: dict, motions: list) -> Sampled:
    """The free span from `a` to `b` at `radius` over every pose of the motions that move its ends apart. `moves_a`,
    `moves_b`: motion index -> ("shift", world vector per mm) or ("turn", axis origin, axis direction), per degree;
    `motions`: each index's `Motion`. A slide is sampled at `STEP` (its stroke's ends included), a swing at the step
    that keeps its bound `SWING_BOUND`, (r + 2R)·Δφ/2, r its moved end's farthest from the axis. The bound is half a
    step's change of the ends' relative position on each sampled motion, added: the true worst is never above
    `worst`, and at most `bound` under it, while the span keeps its word between samples: between two neighbouring
    samples where it may not (Decision 33: the length jumps where the shortest word stops existing), the step is
    refined down to `FINE` (`_refine`), the refined poses' lengths counted and the bound kept on top.
    At the first pose found where it can't turn the sampling stops (W1: no length is counted for such a
    span, so the rest of the grid can't change a verdict; on a grid mostly too tight, the fallback fan at every pose
    was 19s): that pose, and those confirmed with it, are kept."""
    keys = tuple(k for k in range(len(motions)) if moves_a.get(k) != moves_b.get(k))
    if not keys:
        found = span(a, b, radius)
        length = math.nan if found is None else found.length
        return Sampled((), length, (), length, (), 0.0, 1, (), None if found is not None else (),
                       None if found is not None else np.zeros((1, 0)))
    counts, steps, rates = [], [], []
    for k in keys:
        m = motions[k]
        if any(moves.get(k) is not None and moves[k][0] == "pose" for moves in (moves_a, moves_b)):
            rate = _pose_rate(a, b, radius, moves_a, moves_b, k)  # E2: mm of length per unit, at most
            step = 2 * SWING_BOUND.value / max(rate, 1e-12)
        elif m.turn:
            r = 0.0
            for way, moves in ((a, moves_a), (b, moves_b)):
                move = moves.get(k)
                if move is not None and move[0] == "turn":
                    o, ax = np.asarray(move[1], dtype=float), np.asarray(move[2], dtype=float)
                    ax = ax / np.linalg.norm(ax)
                    rel = np.asarray(way.point, dtype=float) - o
                    r = max(r, float(np.linalg.norm(rel - (rel @ ax) * ax)))
            rate = math.radians(1.0) * (r + 2 * radius)  # mm of length per degree, at most
            step = 2 * SWING_BOUND.value / rate
        else:
            rate = _relative(moves_a, moves_b, k)
            step = STEP.value / max(rate, 1e-12)
        counts.append(max(1, math.ceil((m.hi - m.lo) / step - 1e-9)) + 1)
        steps.append(step)
        rates.append(rate)
    if math.prod(counts) > MAX_POSES:  # every motion's step widened by one factor (soundness review minor 7: halving
        f = (MAX_POSES / math.prod(counts)) ** (1 / len(counts))  # all at once ended 8x under the cap, its bound 3x)
        counts = [max(2, math.floor((c - 1) * f) + 1) for c in counts]
        while math.prod(counts) > MAX_POSES:  # a count held at 2 can leave the product over: the largest gives
            k = max(range(len(counts)), key=lambda j: counts[j])
            counts[k] -= 1
    spacing = [(motions[k].hi - motions[k].lo) / (n - 1) for k, n in zip(keys, counts)]
    bound = sum(h / 2 * rate for h, rate in zip(spacing, rates))
    axes = [np.linspace(motions[k].lo, motions[k].hi, n) for k, n in zip(keys, counts)]
    grid = np.stack(np.meshgrid(*axes, indexing="ij"), axis=-1).reshape(-1, len(keys))
    ats = [motions[k].at for k in keys]
    lengths, reads = np.empty(grid.shape[0]), []
    for i in range(0, grid.shape[0], CHUNK):
        g = grid[i:i + CHUNK]
        lengths[i:i + CHUNK], read, bad = _solved(a, b, radius, moves_a, moves_b, keys, ats, g)
        if len(bad):  # broken here, so length and reaches fail whatever the rest reads: stop
            solved = i + len(g) - int(np.isinf(lengths[i:i + CHUNK]).sum())
            return Sampled(keys, math.nan, (), math.nan, (), bound, solved, tuple(spacing), _floats(g[bad[0]]),
                           g[bad])
        reads.append(read)
    poses, more, refined, fine, bad = _refine(a, b, radius, moves_a, moves_b, keys, ats, axes, grid,
                                              _Reading.joined(*reads), [h * r for h, r in zip(spacing, rates)])
    if bad is not None:  # broken between two samples: as above
        return Sampled(keys, math.nan, (), math.nan, (), bound, len(lengths), tuple(spacing), _floats(poses[bad[0]]),
                       poses[bad], refined, fine)
    grid, lengths = np.concatenate([grid, poses]), np.concatenate([lengths, more])
    hi, lo = int(np.argmax(lengths)), int(np.argmin(lengths))
    return Sampled(keys, float(lengths[hi]) + bound, _floats(grid[hi]), float(lengths[lo]), _floats(grid[lo]), bound,
                   len(lengths) - len(more), tuple(spacing), None, None, refined, fine)
