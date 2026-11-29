"""Even stress on a grown body's outline (grown bodies spec §5c, item 2): the drawn section's free edges moved until
the stress along them is even, as trees and bones grow (Mattheck's constant surface stress, the CAO method). Pure
numerics (numpy, scipy, shapely): never imports OCP.

Units: mm, N, MPa, as the brief's.

**What moves.** The section's loops are read as points about `h` apart. A point is **fixed** when it lies (to `ON`)
on the space's limit, on an avoid (a bore, a hole's void), on or in a keep (a hole's ring, a boss), on `fixed=`
geometry, or within the patch round a load or support that is not in a keep (where `plane_fe` spreads it, and a
little beyond); every other point is **free**. Fixed points never move: the returned polygon keeps the input's own
vertices on them, so the fixed geometry is the input's exactly. The free points between two fixed ones (a run) are
resampled evenly by arc length between them each round; a loop with no fixed point is resampled whole.

**A round** (`_propose`). The section solved (`plane_fe.solve`, the same mesh sizes every round). Each free point's
utilisation (its stress over the allowable that governs it, tension's or compression's by its sign, the worst case:
on a free edge the stress is uniaxial along it, so this is the process's own criterion) over the reference `ref`
gives its move along its outward normal: `step` x (ratio - 1), the ratio - 1 clipped to [-1, 1], smoothed along the
run (`SMOOTH` passes of a 1-2-1 filter). `ref` is the allowable over the margin (utilisation 1 / margin), or the mean
utilisation of the measured free points where that is lower: a body stressed under its target is evened about its
own mean, so its high spots grow and its idle ones recede and its peak falls; a body over its target grows
everywhere toward it. (Slimming an under-stressed body to the target, a mass saving, would raise its peak: not done
here; a carry-over.) Each move is bounded: outward by the space and the avoids (staying `3 ON` inside them) and by
half the opening across to the body's own edge less `min_gap`; inward by half the body's width along the normal less
`min_member`, and by the keeps. Then the run's curvature is smoothed (Taubin's `TAUBIN` passes, which do not shrink a
curve), and the brief's symmetry (`layout.brief_symmetry`, or `symmetry=`) restored: each free point moved by the
mean of its signed distances to the images of the new outline under the group (the identity's 0 counted), which
averages the outline over its orbits, so a symmetric brief's body stays symmetric (to the mesh's noise, which the
average does not let build up).

**Acceptance.** A round's outline is kept only when it is a valid polygon (one piece, no self-intersection), holds
every keep, lies in the space out of every avoid, its peak (the largest utilisation on any free edge, `plane_fe`'s
`peak`) is no higher than the input's, and its unevenness (the root mean square of ratio - 1 over the measured
points) is no worse than `WORSE` x the last kept's; else the step halves (down to `step / MIN_STEP`, then it stops:
no progress). It stops when the measured points' stresses lie within `tol` of `ref` (default 5%) or after
`max_iter` rounds, and returns the kept outline of least unevenness. The measured points: the free points at least
`BAND` x h from any fixed point (a free edge meeting a keep or the space at a corner keeps that corner's own
concentration, which no move of the free edge removes; it is reported by the peak, not evened).

So the peak stress never rises (by construction: every kept outline is checked by the same solve the caller can
repeat), the fixed geometry never moves, the result is one valid polygon, and a nodule (idle, it recedes) and a kink
(overstressed, it grows) are evened out."""
import math
from dataclasses import dataclass

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import Brief2D, GrowError, GrowRules
from aicad.kernel.grow import plane_fe
from aicad.kernel.grow.layout import Symmetry, _geometry, brief_symmetry

ON = 0.02           # mm: a point this near the space's limit, an avoid, a keep or fixed geometry is on it (fixed)
BAND = 3.0          # x h: free points this near a fixed one are moved but not measured
SMOOTH = 3          # 1-2-1 passes over a run's moves
TAUBIN = (0.5, -0.53, 2)  # Taubin's lambda, mu and passes over a run's points
WORSE = 1.02        # a round may leave the unevenness this much worse than the last kept (the re-mesh's noise)
MIN_STEP = 16       # the step halves down to this fraction of its start, then evening stops
SOUND = 1e-7       # mm: the kept outline holds the keeps and lies in the space to this
LOAD_ZONE = 1.0     # x h beyond plane_fe's patch: points this near a load or support off the keeps are fixed


@dataclass(frozen=True)
class Evened:
    """What `evening` did: the `polygon`; the free edges' `peak` utilisation before and after; the `spread` (largest
    |stress / ref - 1| over the measured points) and the `unevenness` (its root mean square) before and after;
    `rounds` tried and `kept` (rounds accepted); `converged` (the spread within `tol`)."""

    polygon: Polygon
    peak_before: float
    peak_after: float
    spread_before: float
    spread_after: float
    unevenness_before: float
    unevenness_after: float
    rounds: int
    kept: int
    converged: bool


def even(region_polygon, brief: Brief2D, rules: GrowRules, *, fixed=(), symmetry=None, h: float | None = None,
         step: float | None = None, tol: float = 0.05, max_iter: int = 40) -> Polygon:
    """The section `region_polygon` (a shapely Polygon) with its free edges moved to even stress under `brief` and
    `rules` (see the module's docstring): `evening(...).polygon`."""
    return evening(region_polygon, brief, rules, fixed=fixed, symmetry=symmetry, h=h, step=step, tol=tol,
                   max_iter=max_iter).polygon


class _Stage:
    """The brief's fixed geometry, read once."""

    def __init__(self, brief: Brief2D, rules: GrowRules, fixed, h: float, symmetry):
        space, domain, keeps = _geometry(brief)
        self.brief, self.rules, self.h = brief, rules, h
        self.domain = domain
        self.limit = space.boundary
        self.avoid = unary_union([Polygon(a).buffer(0) for a in brief.avoid]) if brief.avoid else None
        self.keeps = unary_union(keeps) if keeps else None
        extra = [g if hasattr(g, "geom_type") else Polygon(g).buffer(0) for g in fixed]
        self.extra = unary_union(extra) if extra else None
        pts = [p for p, _ in brief.supports] + [p for case in brief.cases for p, _ in case]
        loose = self.keeps.buffer(plane_fe.TIE * h) if self.keeps is not None else None
        self.zones = [np.asarray(p, float) for p in pts
                      if loose is None or not loose.contains(Point(float(p[0]), float(p[1])))]
        self.zone_r = (plane_fe.PATCH + LOAD_ZONE) * h
        minx, miny, maxx, maxy = space.bounds
        self.reach = 2 * math.hypot(maxx - minx, maxy - miny)
        if symmetry is None:
            symmetry = brief_symmetry(brief, rules)
        if symmetry is False:
            self.maps = ()
        else:
            maps = symmetry.maps if isinstance(symmetry, Symmetry) else tuple(symmetry)
            self.maps = tuple(m for m in maps if m.mirror or abs(m.angle) > 1e-12)

    def fixed(self, xy: np.ndarray) -> np.ndarray:
        pts = shapely.points(xy)
        out = shapely.distance(self.limit, pts) <= ON
        for g in (self.avoid, self.keeps, self.extra):
            if g is not None:
                out |= shapely.distance(g, pts) <= ON
        for z in self.zones:
            out |= np.hypot(*(xy - z).T) <= self.zone_r
        return out


@dataclass
class _State:
    polygon: Polygon
    solution: object
    peak: float
    ref: float
    spread: float
    unevenness: float
    points: np.ndarray       # the edge samples' points and governing utilisation, all loops
    util: np.ndarray


def _state(stage: _Stage, poly: Polygon, h_max) -> _State:
    sol = plane_fe.solve(poly, stage.brief, stage.rules, h=stage.h, h_max=h_max)
    pts = np.vstack([e.points for e in sol.edges])
    util = np.concatenate([e.utilisation.max(axis=0) for e in sol.edges])
    mech = np.concatenate([e.free for e in sol.edges])
    fix = stage.fixed(pts) | ~mech
    measured = ~fix
    if fix.any() and measured.any():
        d, _ = cKDTree(pts[fix]).query(pts[measured])
        idx = np.flatnonzero(measured)
        measured[idx[d < BAND * stage.h]] = False
    target = 1.0 / stage.brief.margin
    if measured.any():
        ref = min(target, float(util[measured].mean()))
        r = util[measured] / max(ref, 1e-300) - 1
        spread, uneven = float(np.abs(r).max()), float(np.sqrt((r * r).mean()))
    else:
        ref, spread, uneven = target, 0.0, 0.0
    return _State(poly, sol, sol.peak(), ref, spread, uneven, pts, util)


def evening(region_polygon, brief: Brief2D, rules: GrowRules, *, fixed=(), symmetry=None, h: float | None = None,
            step: float | None = None, tol: float = 0.05, max_iter: int = 40, h_max: float | None = None) -> Evened:
    """Even the stress on the free edges of `region_polygon` (see the module's docstring). `fixed`: more geometry
    (shapely geometries or loops) whose points stay put; `symmetry`: None (the brief's own, `brief_symmetry`), False
    (none kept), or a `Symmetry` or its maps; `h` the mesh's edge size (default `plane_fe`'s for the input), `step`
    the largest move a round (default h); `tol` the spread to stop at; `max_iter` the rounds. Raises GrowError where
    the input cannot be solved."""
    poly = plane_fe.as_region(region_polygon)
    h = float(h) if h is not None else plane_fe.default_h(poly)
    step0 = float(step) if step is not None else h
    stage = _Stage(brief, rules, fixed, h, symmetry)
    first = _state(stage, poly, h_max)
    cur = best = first
    stride, rounds, kept = step0, 0, 0
    while rounds < max_iter and cur.spread > tol and stride >= step0 / MIN_STEP:
        rounds += 1
        cand = _propose(stage, cur, stride)
        nxt = None
        if cand is not None:
            try:
                nxt = _state(stage, cand, h_max)
            except GrowError:
                nxt = None
        if nxt is None or nxt.peak > first.peak or nxt.unevenness > WORSE * cur.unevenness:
            stride /= 2
            continue
        cur, kept = nxt, kept + 1
        if nxt.unevenness < best.unevenness:
            best = nxt
    return Evened(best.polygon, first.peak, best.peak, first.spread, best.spread, first.unevenness,
                  best.unevenness, rounds, kept, best.spread <= tol)


# --- a round --------------------------------------------------------------------------------------------------------


def _loops(poly: Polygon):
    for ring in (poly.exterior, *poly.interiors):
        yield np.asarray(ring.coords, float)[:-1]


def _densify(xy: np.ndarray, h: float) -> np.ndarray:
    out = []
    nxt = np.roll(xy, -1, axis=0)
    for a, b in zip(xy, nxt):
        n = max(1, math.ceil(math.hypot(*(b - a)) / h - 1e-9))
        out.append(a + (b - a) * (np.arange(n) / n)[:, None])
    return np.vstack(out)


def _even_run(pts: np.ndarray, h: float, closed: bool) -> np.ndarray:
    """Points evenly by arc length along a polyline (`closed`: a loop, from its first point) about `h` apart; an open
    run's ends kept, its inner points returned."""
    q = np.vstack([pts, pts[:1]]) if closed else pts
    s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))])
    n = max(3 if closed else 1, round(float(s[-1]) / h))
    t = s[-1] * np.arange(n + 1) / n
    out = np.column_stack([np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])])
    return out[:-1] if closed else out[1:-1]


def _runs(fix: np.ndarray):
    """The loop's free runs as index lists (cyclic), and whether the loop is free all round."""
    k = len(fix)
    if not fix.any():
        return [list(range(k))], True
    start = int(np.flatnonzero(fix)[0])
    runs, run = [], []
    for j in range(1, k + 1):
        i = (start + j) % k
        if fix[i]:
            if run:
                runs.append(run)
            run = []
        else:
            run.append(i)
    return runs, False


def _normals(ring: np.ndarray) -> np.ndarray:
    t = np.roll(ring, -1, axis=0) - np.roll(ring, 1, axis=0)
    t /= np.maximum(np.hypot(*t.T), 1e-300)[:, None]
    return np.column_stack([t[:, 1], -t[:, 0]])


def _smooth1d(v: np.ndarray, closed: bool, passes: int) -> np.ndarray:
    for _ in range(passes):
        if closed:
            v = (np.roll(v, 1) + 2 * v + np.roll(v, -1)) / 4
        elif len(v) > 2:
            p = np.concatenate([v[:1], v, v[-1:]])
            v = (p[:-2] + 2 * p[1:-1] + p[2:]) / 4
    return v


def _taubin(ring: np.ndarray, free: np.ndarray) -> np.ndarray:
    lam, mu, passes = TAUBIN
    for _ in range(passes):
        for f in (lam, mu):
            lap = (np.roll(ring, 1, axis=0) + np.roll(ring, -1, axis=0)) / 2 - ring
            ring = ring + f * lap * free[:, None]
    return ring


def _first_hit(origins, dirs, length, target) -> np.ndarray:
    """The distance along each ray from `origins` (just off it) to `target`, inf where it misses."""
    if target is None or target.is_empty or not len(origins):
        return np.full(len(origins), np.inf)
    eps = 1e-7 * length
    lines = shapely.linestrings(np.stack([origins + eps * dirs, origins + length * dirs], axis=1))
    hit = shapely.intersection(lines, target)
    d = shapely.distance(shapely.points(origins), hit)
    return np.where(shapely.is_empty(hit) | np.isnan(d), np.inf, d)


def _propose(stage: _Stage, cur: _State, stride: float) -> Polygon | None:
    h, rules = stage.h, stage.rules
    tree = cKDTree(cur.points)
    outline = cur.polygon.boundary
    rings, frees = [], []
    for xy in _loops(cur.polygon):
        xy = _densify(xy, h)
        fix = stage.fixed(xy)
        runs, whole = _runs(fix)
        if whole:
            ring = _even_run(xy, h, True)
            rings.append(ring)
            frees.append(np.ones(len(ring), bool))
            continue
        # rebuild the loop: fixed points as they are, each free run resampled between its two anchors
        k = len(xy)
        pieces, flags = [], []
        run_of = {r[0]: r for r in runs}
        i = int(np.flatnonzero(fix)[0])
        visited = 0
        while visited < k:
            if fix[i]:
                pieces.append(xy[i:i + 1])
                flags.append([False])
                visited += 1
                i = (i + 1) % k
                continue
            r = run_of[i]
            a, b = xy[(r[0] - 1) % k], xy[(r[-1] + 1) % k]
            inner = _even_run(np.vstack([a, xy[r], b]), h, False)
            pieces.append(inner.reshape(-1, 2))
            flags.append([True] * len(inner))
            visited += len(r)
            i = (r[-1] + 1) % k
        rings.append(np.vstack(pieces))
        frees.append(np.concatenate([np.array(f, bool) for f in flags]))
    target = 1.0 / stage.brief.margin
    ref = max(min(target, cur.ref), 1e-300)
    new_rings = []
    for ring, free in zip(rings, frees):
        if not free.any():
            new_rings.append(ring)
            continue
        n = _normals(ring)
        d, j = tree.query(ring, k=2)
        w = 1.0 / np.maximum(d, 1e-12)
        util = (cur.util[j] * w).sum(1) / w.sum(1)
        move = stride * np.clip(util / ref - 1.0, -1.0, 1.0)
        move = _smooth_runs(move, free)
        p, nn = ring[free], n[free]
        grow = np.minimum(_first_hit(p, nn, stage.reach, stage.domain.boundary) - 3 * ON,
                          (_first_hit(p, nn, stage.reach, outline) - rules.min_gap) / 2)
        shrink = np.minimum((_first_hit(p, -nn, stage.reach, outline) - rules.min_member) / 2,
                            _first_hit(p, -nn, stage.reach, stage.keeps.boundary if stage.keeps is not None else None)
                            - 2 * ON)
        mv = np.clip(move[free], -np.maximum(shrink, 0.0), np.maximum(grow, 0.0))
        ring = ring.copy()
        ring[free] = p + mv[:, None] * nn
        new_rings.append(_clamped(stage, _taubin(ring, free), free))
    cand = _polygon(new_rings)
    if cand is None:
        return None
    if stage.maps:
        cand = _symmetrised(stage, cand, new_rings, frees)
    return cand if cand is not None and _sound(stage, cand) else None


def _smooth_runs(move: np.ndarray, free: np.ndarray) -> np.ndarray:
    out = move.copy()
    if free.all():
        out = _smooth1d(move, True, SMOOTH)
        return out
    k = len(free)
    start = int(np.flatnonzero(~free)[0])
    run = []
    for j in range(1, k + 1):
        i = (start + j) % k
        if free[i]:
            run.append(i)
        elif run:
            out[run] = _smooth1d(move[run], False, SMOOTH)
            run = []
    return out


def _polygon(rings) -> Polygon | None:
    try:
        p = Polygon(rings[0], rings[1:])
    except (ValueError, shapely.errors.GEOSException):
        return None
    return p if p.is_valid and not p.is_empty else None


def _symmetrised(stage: _Stage, cand: Polygon, rings, frees) -> Polygon | None:
    images = [m.geometry(cand) for m in stage.maps]
    out = []
    count = len(stage.maps) + 1
    for ring, free in zip(rings, frees):
        if not free.any():
            out.append(ring)
            continue
        n = _normals(ring)
        p = shapely.points(ring[free])
        shift = np.zeros(int(free.sum()))
        for img in images:
            d = shapely.distance(img.boundary, p)
            inside = shapely.contains(img, p)
            shift += np.where(inside, -d, d)
        ring = ring.copy()
        ring[free] = ring[free] - (shift / count)[:, None] * n[free]
        out.append(_clamped(stage, ring, free))
    return _polygon(out)


def _clamped(stage: _Stage, ring: np.ndarray, free: np.ndarray) -> np.ndarray:
    """Free points the smoothing or the symmetry carried into a keep or out of the space (or into an avoid) put back
    on its edge (the moves themselves are bounded; their smoothing is not)."""
    ring = ring.copy()
    for geom, bad in ((stage.keeps, True), (stage.domain, False)):
        if geom is None or not free.any():
            continue
        idx = np.flatnonzero(free)
        inside = shapely.contains_xy(geom, ring[idx, 0], ring[idx, 1])
        out = idx[inside == bad]
        if len(out):
            edge = geom.boundary
            at = shapely.line_interpolate_point(edge, shapely.line_locate_point(edge, shapely.points(ring[out])))
            ring[out] = shapely.get_coordinates(at)
    return ring


def _sound(stage: _Stage, p: Polygon) -> bool:
    if stage.keeps is not None and not p.buffer(SOUND).contains(stage.keeps):
        return False
    return stage.domain.buffer(SOUND).contains(p)
