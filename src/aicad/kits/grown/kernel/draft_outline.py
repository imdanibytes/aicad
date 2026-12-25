"""The far outline of a drafted region, in the plane (`draft`'s numerics, spec §5): each segment offset to its left
by the taper's `d`, consecutive offsets joined, a short line the taper closes collapsed to an apex, and `closes`, the
test that the offset turns some side back on itself. Pure numerics (numpy, scipy, shapely): never imports OCP, so the
forms (`forms_even`) can ask it before a drafted body is built."""
import math

import numpy as np
from shapely import distance, points
from shapely.geometry import Polygon

from aicad.kits.grown.grown_types import Brief2D, GrownLoop, Region
from aicad.kits.grown.kernel import form as grow_form

ON_KEEP = 0.02       # mm: a side's segment lies on a keep's outline when every sample of it is this near
TANGENT = 1e-7  # mm: two offset ends this near are one join (a tangent join's)
NEAR_TANGENT = 2.0  # deg: a join this near tangent joins at its offset ends' midpoint (off by under d·sin(2deg)):
#                     there a line and an arc's offsets graze, crossing far along the line or not at all


def _left(d) -> np.ndarray:
    d = np.asarray(d, float)
    d = d / np.linalg.norm(d)
    return np.array([-d[1], d[0]])


def _ends(seg) -> tuple:
    """`(start, end, start tangent, end tangent)` of a segment, the tangents unit and along it."""
    kind = seg[0]
    if kind == "line":
        a, b = np.asarray(seg[1], float), np.asarray(seg[2], float)
        t = (b - a) / np.linalg.norm(b - a)
        return a, b, t, t
    if kind == "arc":
        p0, p1, c, ccw = (np.asarray(seg[1], float), np.asarray(seg[2], float), np.asarray(seg[3], float), seg[4])
        turn = 1.0 if ccw else -1.0
        t0 = turn * np.array([-(p0 - c)[1], (p0 - c)[0]])
        t1 = turn * np.array([-(p1 - c)[1], (p1 - c)[0]])
        return p0, p1, t0 / np.linalg.norm(t0), t1 / np.linalg.norm(t1)
    cs, length = grow_form._spline(seg[1], seg[2])
    d = cs.derivative()
    a, b = cs(0.0), cs(length)
    t0, t1 = d(0.0), d(length)
    return np.asarray(a), np.asarray(b), t0 / np.linalg.norm(t0), t1 / np.linalg.norm(t1)


def _offset(seg, d: float, far=None):
    """The segment's offset `d` to its left as a primitive for joining: `("L", point, direction)` or `("C", centre,
    radius)` (an arc's own far circle `far` where given: `_centres`); a spline's is None (its ends' tangent lines
    stand for it)."""
    kind = seg[0]
    if kind == "line":
        a, _, t, _ = _ends(seg)
        return ("L", a + d * _left(t), t)
    if kind == "arc":
        if far is not None:
            return ("C", np.asarray(far[0], float), far[1])
        c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
        return ("C", c, r - d if seg[4] else r + d)
    return None


def _centres(segments, ds: list) -> dict:
    """`{k: (centre, radius)}`: the far circle of each arc a square side (`ds` 0) runs into tangentially, so the far
    outline stays smooth where the machined face meets the cast one: the circle touching the square side's line and
    the arc's other neighbour's far offset (a line or a circle, as the arc touched it), of the radius the taper gives
    it (less for a rounding, more for a fillet), its centre the nearest such to the arc's. Its draft runs from none
    at the square side to about the taper's at its other end. Where no such circle is found (a spline beside it), the
    arc keeps its own offset."""
    out = {}
    n = len(segments)
    for k, seg in enumerate(segments):
        if seg[0] != "arc" or ds[k] == 0:
            continue
        for j, o, at_start in ((k - 1, (k + 1) % n, True), ((k + 1) % n, k - 1, False)):
            side = segments[j]
            if side[0] != "line" or ds[j] != 0:
                continue
            t_side = _ends(side)[2]
            t_arc = _ends(seg)[2] if at_start else _ends(seg)[3]
            if float(t_side @ t_arc) < math.cos(math.radians(NEAR_TANGENT)):
                continue
            c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
            rho = r - ds[k] if seg[4] else r + ds[k]
            line = _offset(side, 0.0)
            other = _offset(segments[o], ds[o])
            if other is None or rho <= 0:
                continue
            loci = [_locus(line, c, r, rho), _locus(other, c, r, rho)]
            if any(x is None for x in loci):
                continue
            found = [x for x in _crossings(*loci)
                     if _off(loci[0], x) < 1e-6 * (1 + r) and _off(loci[1], x) < 1e-6 * (1 + r)]
            if found:
                out[k] = (min(found, key=lambda x: float(np.linalg.norm(x - c))), rho)
            break
    return out


def _off(prim, x) -> float:
    if prim[0] == "L":
        e = x - prim[1]
        return abs(float(prim[2][0] * e[1] - prim[2][1] * e[0]))
    return abs(float(np.linalg.norm(x - prim[1])) - prim[2])


def _locus(prim, c, r: float, rho: float):
    """The centres of the circles of radius `rho` touching `prim` as the circle (c, r) touches its base: a line
    `rho` from it on c's side, or a circle about the other's centre (outside: the radii summed; inside: their
    difference)."""
    if prim[0] == "L":
        e = c - prim[1]
        side = 1.0 if float(prim[2][0] * e[1] - prim[2][1] * e[0]) >= 0 else -1.0
        return ("L", prim[1] + side * rho * _left(prim[2]), prim[2])
    o, big = prim[1], prim[2]
    dist = float(np.linalg.norm(c - o))
    if abs(dist - (big + r)) < abs(dist - abs(big - r)):
        return ("C", o, big + rho)
    return ("C", o, abs(big - rho)) if abs(big - rho) > 0 else None


def _crossings(pa, pb) -> list:
    """The points where two primitives meet."""
    if pa[0] == "L" and pb[0] == "L":
        m = np.column_stack([pa[2], -pb[2]])
        if abs(np.linalg.det(m)) < 1e-12:
            return []
        s, _ = np.linalg.solve(m, pb[1] - pa[1])
        return [pa[1] + s * pa[2]]
    if pa[0] == "C" and pb[0] == "L":
        pa, pb = pb, pa
    if pa[0] == "L":
        (_, c, dirn), (_, o, r) = pa, pb
        foot = c + ((o - c) @ dirn) * dirn
        miss = float(np.linalg.norm(foot - o)) - r
        if miss > TANGENT:
            return []
        h = math.sqrt(max(r * r - float((foot - o) @ (foot - o)), 0.0))  # a line made to touch: 0, or a hair under
        return [foot + h * dirn, foot - h * dirn]
    (_, o1, r1), (_, o2, r2) = pa, pb
    span = float(np.linalg.norm(o2 - o1))
    if span < 1e-12:
        return []
    u = (o2 - o1) / span
    if span - (r1 + r2) > TANGENT or abs(r1 - r2) - span > TANGENT:
        return []
    # circles made to touch (`_centres`) cross at h 0, or miss by a rounding's hair on another machine: their touch
    a = (span ** 2 + r1 ** 2 - r2 ** 2) / (2 * span)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    base, n = o1 + a * u, np.array([-u[1], u[0]])
    return [base + h * n, base - h * n]


def _joins(segments, ds: list, centres: dict) -> list:
    """`joins[k]`: where segment k's far curve starts (segment k-1's ends), round a closed loop; `ds[k]` segment k's
    offset (the taper's, or 0 for a square side). Where a square side meets a tapered one tangentially, the far
    curves join where their offsets cross, or where an arc's own far circle (`centres`) touches its neighbour; where
    they miss (a square line running on as a drafted one), `joins[k]` is the pair (the square side's far end, the
    drafted one's far start): a step the machining leaves."""
    out = []
    n = len(segments)
    for k in range(n):
        before, after = segments[k - 1], segments[k]
        d0, d1 = ds[k - 1], ds[k]
        _, end, _, t_end = _ends(before)
        start, _, t_start, _ = _ends(after)
        a, b = end + d0 * _left(t_end), start + d1 * _left(t_start)
        tangent = np.linalg.norm(a - b) <= TANGENT or float(t_end @ t_start) >= math.cos(math.radians(NEAR_TANGENT))
        pa = _offset(before, d0, centres.get((k - 1) % n)) or ("L", a, t_end)
        pb = _offset(after, d1, centres.get(k)) or ("L", b, t_start)
        if tangent and ((k - 1) % n in centres or k in centres):  # a far circle made to touch its neighbours
            out.append(_touch(pa, pb))
            continue
        if tangent and d0 == d1:
            out.append((a + b) / 2)  # tangent, or a hair off (a fit's): offsets that graze cross far off or never
            continue
        found = _crossings(pa, pb)
        vertex = (end + start) / 2
        if found and tangent:  # a square side and a tapered one: their crossing only near the join, and where an
            # offset overlapping the square side crosses it as far before the join as after, the crossing on the
            # tapered side: it gives way and the machined face stays whole (nearest alone is a tie rounding decides)
            found = [x for x in found if float(np.linalg.norm(x - vertex)) <= 20 * abs(d0 - d1) + 1e-9]
            onto = t_start if d0 == 0 else -t_end
            found = [x for x in found if float((x - vertex) @ onto) >= 0] or found
        if not found and tangent:  # what offsets graze and miss (a square line running on drafted): a step
            out.append((a, b))  # from the square side's far end to the drafted one's, `drafted`'s machined step
            continue
        if not found:
            out.append(None)
            continue
        out.append(min(found, key=lambda x: float(np.linalg.norm(x - vertex))))
    return out


def _touch(pa, pb) -> np.ndarray:
    """Where two primitives that touch meet: a circle's point toward the line or the other circle (the one of its
    two along the centres' line nearer the other primitive)."""
    if pa[0] == "L" and pb[0] == "L":
        return pa[1]
    circle, other = (pa, pb) if pa[0] == "C" else (pb, pa)
    c, r = circle[1], circle[2]
    if other[0] == "L":
        foot = other[1] + ((c - other[1]) @ other[2]) * other[2]
        u = foot - c
    else:
        u = other[1] - c
    u = u / float(np.linalg.norm(u))
    return min((c + r * u, c - r * u), key=lambda x: _off(other, x))


def _far(seg, d: float, p0, p1, centre=None) -> tuple:
    """The segment's far curve in the plane, from join `p0` to join `p1`: a ("line", ...), ("arc", ...) or
    ("spline", ...) segment."""
    kind = seg[0]
    if kind == "line":
        return ("line", tuple(p0), tuple(p1))
    if kind == "arc":
        return ("arc", tuple(p0), tuple(p1), tuple(seg[3] if centre is None else centre[0]), seg[4])
    pts = np.asarray(seg[1], float)
    cs, _ = grow_form._spline(seg[1], seg[2])
    p = np.vstack([pts, pts[:1]]) if seg[2] else pts
    t = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    der = cs.derivative()
    moved = np.array([q + d * _left(der(s)) for q, s in zip(p, t)])
    if seg[2]:
        return ("spline", tuple(map(tuple, moved[:-1])), True)
    moved[0], moved[-1] = p0, p1
    return ("spline", tuple(map(tuple, moved)), False)


def _turned_back(seg, far, d: float) -> bool:
    """Whether the taper closed the segment: an arc's offset radius gone to nothing, or the far curve running the
    other way from its segment (its joins crossed over)."""
    if seg[0] == "arc":
        r = math.dist(seg[1], seg[3]) - (d if seg[4] else -d)
        if r <= 1e-6:
            return True
        s0 = grow_form._arc_sweep(seg[1], seg[2], seg[3], seg[4])[1]
        s1 = grow_form._arc_sweep(far[1], far[2], far[3], far[4])[1]
        return abs(s1) > abs(s0) + math.pi
    if seg[0] == "spline" and seg[2]:
        return False
    a, b = _ends(seg)[:2]
    fa, fb = (np.asarray(far[1][0]), np.asarray(far[1][-1])) if far[0] == "spline" else (np.asarray(far[1]),
                                                                                        np.asarray(far[2]))
    return float((fb - fa) @ (b - a)) <= 0


def _collapsed(segments, joins: list, ds: list) -> set:
    """The short lines the taper closes before the far face (a flat between a sharp outside corner and a tangent
    join, shorter than the corner's offset): each one's far end shrunk to the apex where its neighbours' offsets meet,
    so its side is a triangle up to that point and the far outline runs from one neighbour straight to the other.
    `joins` is updated in place; a line whose neighbours' offsets do not meet stays as it was (refused after)."""
    out = set()
    n = len(segments)
    for k, seg in enumerate(segments):
        before, after = segments[k - 1], segments[(k + 1) % n]
        d0, d, d1 = ds[k - 1], ds[k], ds[(k + 1) % n]
        if seg[0] != "line" or n < 4 or (k - 1) % n in out or joins[k] is None or joins[(k + 1) % n] is None \
                or isinstance(joins[k], tuple) or isinstance(joins[(k + 1) % n], tuple):
            continue
        if not _turned_back(seg, _far(seg, d, joins[k], joins[(k + 1) % n]), d):
            continue
        a, b = _ends(before)[1], _ends(after)[0]
        pa = _offset(before, d0) or ("L", a + d0 * _left(_ends(before)[3]), _ends(before)[3])
        pb = _offset(after, d1) or ("L", b + d1 * _left(_ends(after)[2]), _ends(after)[2])
        found = _crossings(pa, pb)
        if not found:
            continue
        mid = (a + b) / 2
        apex = min(found, key=lambda x: float(np.linalg.norm(x - mid)))
        if float(np.linalg.norm(apex - mid)) > 4 * max(d0, d, d1) + float(np.linalg.norm(b - a)):
            continue
        joins[k] = joins[(k + 1) % n] = apex
        out.add(k)
    return out


def closes(region: Region, d_taper: float, square: frozenset = frozenset()) -> bool:
    """Whether drafting every side of `region` in by `d_taper` closes some side (a convex arc under it, a short side
    between two converging ones): the test `drafted` raises on, run on the outline alone (no OCP). `square`: the
    sides drawn square (region segment indices, as `drafted`'s)."""
    if d_taper <= 0:
        return False
    base = 0
    for loop in (*region.outer, *region.holes):
        segments = loop.segments
        base, key = base + len(segments), base
        if len(segments) < 2:
            continue
        ds = [0.0 if key + k in square else d_taper for k in range(len(segments))]
        centres = _centres(segments, ds)
        joins = _joins(segments, ds, centres)
        closed = _collapsed(segments, joins, ds)
        for k, seg in enumerate(segments):
            if k in closed:
                continue
            p0, p1 = joins[k], joins[(k + 1) % len(segments)]
            if p0 is None or p1 is None:
                return True
            p0 = p0[1] if isinstance(p0, tuple) else p0
            p1 = p1[0] if isinstance(p1, tuple) else p1
            if _turned_back(seg, _far(seg, ds[k], p0, p1, centres.get(k)), ds[k]):
                return True
    return False


def split_at_keeps(region: Region, brief: Brief2D) -> Region:
    """The region with each line or arc split where a keep's corner lies on it (to `ON_KEEP`, inside it by more than
    that): a side running on past a keep (a bolt column's seat along the space's edge, on to a member) is then two
    faces, the keep's own one machinable square (`drafted`'s `square`) and the rest drafted. A keep's corner is a
    vertex of its outline turning by more than `CORNER_DEG` (a ring's or a hole's sampled circle has none, nor the
    seam a whole ring's outline runs out and back along, whose points it passes twice); a cut within `ON_KEEP` of a
    segment's end is no cut."""
    corners = [np.asarray(p, float) for k in brief.keep for p in _corners(k)]

    def cuts(seg) -> list:
        return [(s_, p) for s_, p in _cuts(seg)
                if math.dist(p, seg[1]) > ON_KEEP and math.dist(p, _ends(seg)[1]) > ON_KEEP]

    def _cuts(seg) -> list:
        if seg[0] == "line":
            a, b = np.asarray(seg[1], float), np.asarray(seg[2], float)
            length = float(np.linalg.norm(b - a))
            t = (b - a) / length
            out = []
            for p in corners:
                s_ = float((p - a) @ t)
                if ON_KEEP < s_ < length - ON_KEEP and abs(float(t[0] * (p - a)[1] - t[1] * (p - a)[0])) <= ON_KEEP:
                    out.append((s_, tuple(map(float, a + s_ * t))))
            return out
        if seg[0] == "arc":
            c, r = np.asarray(seg[3], float), math.dist(seg[1], seg[3])
            a0, sweep = grow_form._arc_sweep(seg[1], seg[2], seg[3], seg[4])
            out = []
            for p in corners:
                if abs(float(np.linalg.norm(p - c)) - r) > ON_KEEP:
                    continue
                turn = (math.atan2(p[1] - c[1], p[0] - c[0]) - a0) * (1 if sweep >= 0 else -1) % (2 * math.pi)
                if ON_KEEP / r < turn < abs(sweep) - ON_KEEP / r:
                    at = a0 + math.copysign(turn, sweep)
                    out.append((turn, (float(c[0] + r * math.cos(at)), float(c[1] + r * math.sin(at)))))
            return out
        return []

    def split(loop: GrownLoop) -> GrownLoop:
        out = []
        for seg in loop.segments:
            points = [p for _, p in sorted(set(cuts(seg)))]
            start = seg[1]
            for p in points:
                out.append((seg[0], start, p, *seg[3:]))
                start = p
            out.append((seg[0], start, *seg[2:]) if points else seg)
        return GrownLoop(tuple(out))

    if not corners:
        return region
    return Region(tuple(split(x) for x in region.outer), tuple(split(x) for x in region.holes))


CORNER_DEG = 20.0  # a keep's outline turning by more than this at a vertex has a corner there


def _corners(loop) -> list:
    """A keep's corners: the vertices of its outline where it turns by more than `CORNER_DEG`, but a point the
    outline passes twice (a whole ring's seam)."""
    pts = [tuple(map(float, p)) for p in loop]
    seen: dict = {}
    for p in pts:
        key = (round(p[0], 6), round(p[1], 6))
        seen[key] = seen.get(key, 0) + 1
    out = []
    n = len(pts)
    for i, p in enumerate(pts):
        if seen[(round(p[0], 6), round(p[1], 6))] > 1:
            continue
        a, b = np.subtract(p, pts[i - 1]), np.subtract(pts[(i + 1) % n], p)
        la, lb = float(np.hypot(*a)), float(np.hypot(*b))
        if la <= 1e-12 or lb <= 1e-12:
            continue
        if float(a @ b) / (la * lb) < math.cos(math.radians(CORNER_DEG)):
            out.append(p)
    return out


def run_on_keeps(region: Region, on: dict, machined: set) -> dict:
    """`{segment: machined keeps}`: each segment on a machined keep (`on`, `keeps_of_segments`), and each line run on
    in line with one (`_run_on`), with the machined keeps it is on or runs on from: the faces the mill cuts square, so
    a `machined(g.keep[i])` names the run-on faces too."""
    out = {k: tuple(i for i in keeps if i in machined) for k, keeps in on.items() if set(keeps) & machined}
    base = 0
    for loop in (*region.outer, *region.holes):
        segs, n = loop.segments, len(loop.segments)
        grew = True
        while grew:
            grew = False
            for k in range(n):
                if base + k in out or segs[k][0] != "line":
                    continue
                for j in ((k - 1) % n, (k + 1) % n):
                    if base + j in out and segs[j][0] == "line" and _in_line(segs[j], segs[k]):
                        out[base + k] = out[base + j]
                        grew = True
                        break
        base += n
    return out


def _run_on(region: Region, square: set) -> frozenset:
    """`square` with each line running on in line with a square line (the outline carried on past a machined keep's
    corner along its face) made square too: the mill runs on across the same plane, so no step is left there."""
    return frozenset(run_on_keeps(region, {k: (0,) for k in square}, {0}))


def _in_line(a, b) -> bool:
    """Whether two lines lie on one line (to `ON_KEEP`)."""
    p, q = np.asarray(a[1], float), np.asarray(a[2], float)
    t = (q - p) / float(np.linalg.norm(q - p))
    return all(abs(float(t[0] * (x - p)[1] - t[1] * (x - p)[0])) <= ON_KEEP for x in map(np.asarray, b[1:3]))


def keeps_of_segments(region: Region, brief: Brief2D) -> dict:
    """`{segment index: (keep index, ...)}`: each segment lying on a keep's outline (every sample within
    `ON_KEEP`)."""
    outlines = [Polygon(k).exterior for k in brief.keep]
    out: dict = {}
    segments = [s for loop in (*region.outer, *region.holes) for s in loop.segments]
    for i, seg in enumerate(segments):
        samples = points(grow_form.segment_points(seg, 0.25))
        on = tuple(j for j, ring in enumerate(outlines) if float(np.max(distance(samples, ring))) <= ON_KEEP)
        if on:
            out[i] = on
    return out
