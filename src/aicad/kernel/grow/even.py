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

**Growing first** (`evening(grow=True)`, what the forms run: spec §5c item 3). A body whose peak is over the target
(the allowable over the margin, less `OVER`) is overstressed, and evening about its mean cannot help it (it moves
material from idle edges to busy ones, the area kept). So first it grows: each free point over `AIM` x the target
moves out by `step` x (utilisation / (`AIM` x target) - 1), clipped to [0, `GROW`], nothing recedes, a round kept
while its peak is within the re-mesh's noise (`WORSE`) of the last; the kept outline is the lowest peak's. Once the
peak is under the target the step starts afresh and evening proper runs, never taking the peak back over the target.
A free opening (a hole loop with no fixed point) the growth closes under `min_gap` across is dropped. Carry-over
(noted, not done): evening proper targets min(target, the mean edge stress), so a body under its target is evened
about its own mean and never slimmed to the target (a mass saving that would raise its peak).

Two departures from the first landing: a free run is resampled at `RESAMPLE` x h (at h, a tight curve's tip was cut
by its chords every round and a notch's root could not grow), and an outward move is bounded by half the gap to the
body's own edge (less `ON`), not by half of it less `min_gap`: a notch's root then fills, and the form, drawing
after, fills what is left under `min_gap` (`form._fill_holes`). A load's or a support's fixed patch is `plane_fe`'s
`PATCH` x h about its point, though `plane_fe` spreads a case's close loads further along their own edge
(`plane_fe.case_radii`): that edge is a bore's or a keep's, already fixed.

So the peak stress never rises (by construction: every kept outline is checked by the same solve the caller can
repeat), the fixed geometry never moves, the result is one valid polygon, and a nodule (idle, it recedes) and a kink
(overstressed, it grows) are evened out."""
import math
from contextvars import ContextVar
from dataclasses import dataclass

import numpy as np
import shapely
from scipy.spatial import cKDTree
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union

from aicad.core.grow_types import Brief2D, GrowError, GrowRules
from aicad.kernel.grow import flange, plane_fe
from aicad.kernel.grow.layout import _geometry, brief_symmetry
from aicad.kernel.grow.symmetry import Symmetry

# the section evening solves when `evening(flanged=)` is not given: a flanged section's `Flanged` (grown bodies spec
# §5d), set by `form.draw(flanged=)` round a form's drawing, so every form (a kit's too) evens its rims' stress
SECTION: ContextVar = ContextVar("grow_section", default=None)

ON = 0.02           # mm: a point this near the space's limit, an avoid, a keep or fixed geometry is on it (fixed)
BAND = 3.0          # x h: free points this near a fixed one are moved but not measured
SMOOTH = 3          # 1-2-1 passes over a run's moves
TAUBIN = (0.5, -0.53, 2)  # Taubin's lambda, mu and passes over a run's points
WORSE = 1.02        # a round may leave the unevenness this much worse than the last kept (the re-mesh's noise)
AIM = 0.9           # an overstressed body grows toward this x its target (moves that vanish at it stall)
GROW = 3.0          # x the step: an overstressed point's largest move a round (at 4x its target)
OVER = -0.10       # the body is overstressed while its peak is over (1 + this) x the target (1 / margin): growth
#                    ends a little under it, so a re-mesh or a fit of the outline does not take it back over
RESAMPLE = 1.0      # x h: a free run is resampled this finely each round (coarser cuts a tight curve's tip)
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
        self.grow = False  # `evening(grow=True)`: an overstressed body grows first
        self.flanged = None  # `evening(flanged=)`: the section solved, None flat
        self.base = None   # the input's own excess past the keeps and the space where it is not sound (`_sound`)
        self.domain = domain
        self.limit = space.boundary
        self.avoid = unary_union([Polygon(a).buffer(0) for a in brief.avoid]) if brief.avoid else None
        self.keeps = unary_union(keeps) if keeps else None
        extra = [g if hasattr(g, "geom_type") else Polygon(g).buffer(0) for g in fixed]
        self.extra = unary_union(extra) if extra else None
        # each point's own patch (`plane_fe.PATCH`): a distributed load's wider spread (`plane_fe.case_radii`) runs
        # along its own edge, which is the bore's or a keep's (fixed), never across to a free edge beside it
        pts = [(p, plane_fe.PATCH * h) for p, _ in brief.supports]
        pts += [(p, plane_fe.PATCH * h) for case in brief.cases for p, _ in case]
        loose = self.keeps.buffer(plane_fe.TIE * h) if self.keeps is not None else None
        self.zones = [(np.asarray(p, float), r + LOAD_ZONE * h) for p, r in pts
                      if loose is None or not loose.contains(Point(float(p[0]), float(p[1])))]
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
        for z, r in self.zones:
            out |= np.hypot(*(xy - z).T) <= r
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
    movable: bool = True     # some edge sample is free to move


def _state(stage: _Stage, poly: Polygon, h_max) -> _State:
    sol = flange.solve(poly, stage.brief, stage.rules, stage.flanged, h=stage.h, h_max=h_max)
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
    return _State(poly, sol, sol.peak(), ref, spread, uneven, pts, util, bool((~fix).any()))


def evening(region_polygon, brief: Brief2D, rules: GrowRules, *, fixed=(), symmetry=None, h: float | None = None,
            step: float | None = None, tol: float = 0.05, max_iter: int = 40, h_max: float | None = None,
            grow: bool = False, flanged=None) -> Evened:
    """Even the stress on the free edges of `region_polygon` (see the module's docstring). `fixed`: more geometry
    (shapely geometries or loops) whose points stay put; `symmetry`: None (the brief's own, `brief_symmetry`), False
    (none kept), or a `Symmetry` or its maps; `h` the mesh's edge size (default `plane_fe`'s for the input), `step`
    the largest move a round (default h); `tol` the spread to stop at; `max_iter` the rounds. `flanged`: a flanged
    section's `Flanged` (default `SECTION`'s; None flat): each round solved as that section, its pockets made afresh
    from the round's outline (`kernel.grow.flange`), so the stress evened is the rims' (spec §5d). Raises GrowError
    where the input cannot be solved."""
    poly = plane_fe.as_region(region_polygon)
    flanged = SECTION.get() if flanged is None else flanged
    h = float(h) if h is not None else flange.mesh_h(poly, flanged)
    step0 = float(step) if step is not None else h
    stage = _Stage(brief, rules, fixed, h, symmetry)
    stage.flanged = flanged
    stage.base = None if _sound(stage, poly) else _excess(stage, poly)
    first = _state(stage, poly, h_max)
    cur = best = first
    low = first.peak
    stride, rounds, kept = step0, 0, 0
    stage.grow = grow
    while (rounds < max_iter and (cur.spread > tol or (grow and cur.peak > (1 + OVER) / brief.margin))
           and stride >= step0 / MIN_STEP and cur.movable):
        rounds += 1
        cand = _propose(stage, cur, stride)
        nxt = None
        if cand is not None:
            try:
                nxt = _state(stage, cand, h_max)
            except GrowError:
                nxt = None
        target = 1.0 / brief.margin
        growing = grow and cur.peak > target * (1 + OVER)
        # while overstressed a round may leave the peak a re-mesh's noise (`WORSE`) over the last (the outline kept is
        # the lowest peak's, never over the input's); once under the target, a round never takes it back over, and
        # must not leave the stress less even
        bound = WORSE * first.peak if growing or (grow and low > target * (1 + OVER)) else \
            min(first.peak, target * (1 + OVER)) if grow else first.peak
        if (nxt is None or nxt.peak > bound
                or (growing and nxt.peak > WORSE * cur.peak)
                or (not growing and nxt.unevenness > WORSE * cur.unevenness)):
            stride /= 2
            continue
        if growing and nxt.peak <= target * (1 + OVER):
            stride = step0   # grown under the target: evening starts afresh
        cur, kept = nxt, kept + 1
        low = min(low, nxt.peak)
        if _better(nxt, best, target if grow else math.inf):
            best = nxt
            stride = max(stride, step0 / 2) if growing else stride
    return Evened(best.polygon, first.peak, best.peak, first.spread, best.spread, first.unevenness,
                  best.unevenness, rounds, kept, best.spread <= tol)


def _better(a: _State, b: _State, target: float) -> bool:
    """`a` is a better outline than `b`: under the target where `b` is not, else (both over it) a lower peak, else
    (both under it) less uneven."""
    over_a, over_b = a.peak > target * (1 + OVER), b.peak > target * (1 + OVER)
    if over_a != over_b:
        return over_b
    return a.peak < b.peak if over_a else a.unevenness < b.unevenness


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
            ring = _even_run(xy, RESAMPLE * h, True)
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
            inner = _even_run(np.vstack([a, xy[r], b]), RESAMPLE * h, False)
            pieces.append(inner.reshape(-1, 2))
            flags.append([True] * len(inner))
            visited += len(r)
            i = (r[-1] + 1) % k
        rings.append(np.vstack(pieces))
        frees.append(np.concatenate([np.array(f, bool) for f in flags]))
    target = 1.0 / stage.brief.margin
    ref = max(min(target, cur.ref), 1e-300)
    over = stage.grow and cur.peak > target * (1 + OVER)   # overstressed: grow what is over the target, recede nothing
    new_rings = []
    for ring, free in zip(rings, frees):
        if not free.any():
            new_rings.append(ring)
            continue
        n = _normals(ring)
        d, j = tree.query(ring, k=2)
        w = 1.0 / np.maximum(d, 1e-12)
        util = (cur.util[j] * w).sum(1) / w.sum(1)
        if over:
            move = stride * np.clip(util / (AIM * target) - 1.0, 0.0, GROW)
        else:
            move = stride * np.clip(util / ref - 1.0, -1.0, 1.0)
        move = _smooth_runs(move, free)
        p, nn = ring[free], n[free]
        grow = np.minimum(_first_hit(p, nn, stage.reach, stage.domain.boundary) - 3 * ON,
                          (_first_hit(p, nn, stage.reach, outline) - 2 * ON) / 2)
        shrink = np.minimum((_first_hit(p, -nn, stage.reach, outline) - rules.min_member) / 2,
                            _first_hit(p, -nn, stage.reach, stage.keeps.boundary if stage.keeps is not None else None)
                            - 2 * ON)
        mv = np.clip(move[free], -np.maximum(shrink, 0.0), np.maximum(grow, 0.0))
        ring = ring.copy()
        ring[free] = p + mv[:, None] * nn
        new_rings.append(_clamped(stage, _taubin(ring, free), free))
    # an opening (a loop free all round) the growth has closed under min_gap is dropped: the form fills it anyway,
    # and a loop shrinking to nothing would leave the polygon invalid and stop the growth round it
    kept_rings = [new_rings[0]] + [r for r, f in zip(new_rings[1:], frees[1:])
                                   if not f.all() or _inradius(r) * 2 >= rules.min_gap]
    if len(kept_rings) != len(new_rings):
        frees = [frees[0]] + [f for r, f in zip(new_rings[1:], frees[1:])
                              if not f.all() or _inradius(r) * 2 >= rules.min_gap]
        new_rings = kept_rings
    cand = _polygon(new_rings)
    if cand is None:
        return None
    if stage.maps:
        cand = _symmetrised(stage, cand, new_rings, frees)
    return cand if cand is not None and _sound(stage, cand) else None


def _inradius(ring: np.ndarray) -> float:
    p = Polygon(ring)
    if not p.is_valid or p.area <= 0:
        return 0.0
    return float(shapely.maximum_inscribed_circle(p, tolerance=max(1e-3, 1e-3 * math.sqrt(p.area))).length)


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


def _excess(stage: _Stage, p: Polygon) -> tuple:
    """How far `p` breaks soundness: (the keeps' area it leaves out, its area outside the space or in an avoid)."""
    missing = stage.keeps.difference(p).area if stage.keeps is not None else 0.0
    return missing, p.difference(stage.domain).area


def _sound(stage: _Stage, p: Polygon) -> bool:
    """`p` holds the keeps and lies in the space out of every avoid (to `SOUND`); an input that is itself off them
    by more (a section sampled from exact arcs: its chords cross a bore's circle by their sagitta) sets the bar: no
    round may leave out more of the keeps, or reach further out, than it did (by area, to `SOUND` x its length)."""
    if stage.base is None:
        if stage.keeps is not None and not p.buffer(SOUND).contains(stage.keeps):
            return False
        return stage.domain.buffer(SOUND).contains(p)
    slack = SOUND * p.length
    return all(got <= base + slack for got, base in zip(_excess(stage, p), stage.base))
