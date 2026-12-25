"""The soft form's free runs drawn as tangent-continuous lines and arcs (grown bodies spec §5c item 3): an evened
outline (`aicad.kits.grown.kernel.even`, a polyline of points about an edge size apart) fitted with exact segments that join
tangent everywhere, so the drawn outline is straight where a member is in plain tension or compression and bends
smoothly where the load turns, never kinked. Pure numerics (numpy, scipy): never imports OCP.

Segments are `aicad.kits.grown.kernel.form`'s: `("line", p0, p1)` and `("arc", p0, p1, centre, ccw)`.

**The curve fitted.** The run's points are interpolated by a cubic through them (chord-length, periodic for a closed
loop): the evened outline is the curve, its points samples of it. **Straight stretches** first: maximal stretches of
the curve lying within `tol` of one line and at least `STRAIGHT_MIN` long become lines (the line through them by least
squares, its ends the feet of the stretch's ends). **Between them** (and between a run's ends and its first and last
line), biarcs (two arcs meeting tangent, each tangent to the curve at its outer end, the equal-tangent-length biarc),
split in two at the middle by arc length (with the curve's tangent there) until each lies within `tol` of the
curve. A biarc between two lines is tangent to both, so every join is tangent: G1 by construction, exactly, not to a
tolerance.

**Equivariance** (spec §5b item 3). Nothing depends on where a loop's list starts or which way a run is listed: an
open run is split at its middle by arc length (the same from either end), straight stretches are found from the
curve's own curvature (each maximal), and a closed loop starts at its canonical point (`canonical`: the point
farthest from its centroid, ties broken by the least angle about it measured from the loop's own principal axis).
A mirrored or turned outline gives the mirrored or turned segments, to the fit's tolerance."""
import itertools
import math

import numpy as np
from scipy.interpolate import CubicSpline

from aicad.kits.grown.kernel import form as grow_form

TOL = 0.05           # mm: the fitted segments' largest distance from the curve (the form's own drawing tolerance)
STRAIGHT_MIN = 2.0   # mm: a straight stretch at least this long is a line
SAMPLE = 0.1         # mm: the curve is sampled this finely
LINE_R = 1e5         # mm: an arc flatter than this is a line
MIN_PIECE = 0.5      # mm: a biarc is not split into pieces shorter than this


def _unit(v) -> np.ndarray:
    v = np.asarray(v, float)
    return v / max(float(np.hypot(*v)), 1e-300)


def _pt(p) -> tuple:
    return (float(p[0]), float(p[1]))


class Curve:
    """The cubic through a run's points by chord length: `at(s)` points, `tangent(s)` unit tangents, `length`."""

    def __init__(self, pts, closed: bool):
        p = np.asarray(pts, float)
        keep = np.concatenate([[True], np.hypot(*np.diff(p, axis=0).T) > 1e-9])
        p = p[keep]
        if closed:
            if np.hypot(*(p[-1] - p[0])) <= 1e-9:
                p = p[:-1]
            p = np.vstack([p, p[:1]])
        s = np.concatenate([[0.0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
        bc = "periodic" if closed else ("not-a-knot" if len(p) >= 4 else "natural")
        self.cs = CubicSpline(s, p, bc_type=bc)
        self.d = self.cs.derivative()
        self.length = float(s[-1])
        self.closed = closed

    def at(self, s):
        return self.cs(s)

    def tangent(self, s) -> np.ndarray:
        return _unit(self.d(s))


def canonical(ring: np.ndarray) -> np.ndarray:
    """A closed ring's points (no repeat) rolled to start at its canonical point: the farthest from its centroid
    (to 1e-6 of the farthest), and among ties the first counter-clockwise from the ring's principal axis."""
    p = np.asarray(ring, float)
    c = p.mean(axis=0)
    d = np.hypot(*(p - c).T)
    far = np.flatnonzero(d >= d.max() * (1 - 1e-6))
    if len(far) > 1:
        q = p - c
        _, v = np.linalg.eigh(q.T @ q)
        axis = v[:, -1]
        ang = (np.arctan2(q[far, 1], q[far, 0]) - math.atan2(axis[1], axis[0])) % (2 * math.pi)
        far = far[np.argsort(np.round(ang, 9))]
    return np.roll(p, -int(far[0]), axis=0)


def _arc_to(p, t, q):
    """The arc from `p` leaving along unit `t` to `q`: a segment, or a line where it is flat."""
    c = q - p
    n = np.array([-t[1], t[0]])
    den = 2 * float(n @ c)
    cc = float(c @ c)
    if cc < 1e-24:
        return None
    if abs(den) < 1e-12 * math.sqrt(cc) or abs(cc / den) > LINE_R:
        return ("line", _pt(p), _pt(q))
    r = cc / den
    centre = p + r * n
    return ("arc", _pt(p), _pt(q), _pt(centre), bool(r > 0))


def biarc(p0, t0, p1, t1):
    """The equal-tangent-length biarc from `p0` along unit `t0` to `p1` arriving along unit `t1`: two segments, or
    None where there is none forward."""
    p0, p1, t0, t1 = (np.asarray(x, float) for x in (p0, p1, t0, t1))
    v = p1 - p0
    t = t0 + t1
    vt, vv = float(v @ t), float(v @ v)
    a = 2 * (float(t0 @ t1) - 1)
    if abs(a) < 1e-12:
        if vt <= 1e-12:
            return None
        d = vv / (2 * vt)
    else:
        disc = vt * vt - a * vv
        roots = [x for x in ((vt + math.sqrt(disc)) / a, (vt - math.sqrt(disc)) / a) if x > 1e-12]
        if not roots:
            return None
        d = min(roots)
    q0, q1 = p0 + d * t0, p1 - d * t1
    j = (q0 + q1) / 2
    tj = _unit(q1 - q0)
    first, second = _arc_to(p0, t0, j), _arc_to(j, tj, p1)
    if first is None or second is None:
        return None
    return [first, second]


def _points(seg, step=SAMPLE / 2) -> np.ndarray:
    return grow_form.segment_points(seg, step)


def _deviation(segs, curve: Curve, s0: float, s1: float) -> float:
    """The largest distance between the segments and the curve from `s0` to `s1`, both ways."""
    from shapely import distance, points
    from shapely.geometry import LineString
    n = max(4, math.ceil((s1 - s0) / SAMPLE))
    there = curve.at(np.linspace(s0, s1, n + 1))
    drawn = np.vstack([_points(x) for x in segs])
    a = float(distance(points(there), LineString(drawn)).max())
    b = float(distance(points(drawn), LineString(there)).max())
    return max(a, b)


def _fit(curve: Curve, s0: float, s1: float, p0, t0, p1, t1, tol: float, depth: int = 0) -> list:
    """Biarcs from `p0` (unit tangent `t0`) to `p1` (`t1`) along the curve's stretch s0..s1, split at its middle until
    each is within `tol`."""
    segs = biarc(p0, t0, p1, t1)
    if segs is not None and _deviation(segs, curve, s0, s1) <= tol:
        return segs
    if s1 - s0 < 2 * MIN_PIECE or depth > 24:
        return segs if segs is not None else [("line", _pt(p0), _pt(p1))]
    sm = (s0 + s1) / 2
    pm, tm = curve.at(sm), curve.tangent(sm)
    return (_fit(curve, s0, sm, p0, t0, pm, tm, tol, depth + 1)
            + _fit(curve, sm, s1, pm, tm, p1, t1, tol, depth + 1))


def _straights(curve: Curve, tol: float) -> list:
    """The curve's maximal straight stretches at least `STRAIGHT_MIN` long: [(s0, s1, point on the line, unit
    direction)], in order along it, none overlapping. A stretch is grown from each sample both ways while the samples
    stay within `tol` / 2 of their least-squares line; the longest first, then the longest left clear of it, and so
    on (order-free: the result does not depend on where the scan starts)."""
    n = max(8, math.ceil(curve.length / SAMPLE))
    s = np.linspace(0, curve.length, n + 1)
    p = curve.at(s)
    if curve.closed:
        s, p = s[:-1], p[:-1]
    m = len(s)
    step = curve.length / n

    def line_dev(idx):
        q = p[idx]
        c = q.mean(axis=0)
        d = np.linalg.svd(q - c, full_matrices=False)[2][0]
        return float(np.abs((q - c) @ np.array([-d[1], d[0]])).max()), c, d

    # seeds: each sample's stretch grown both ways (galloping is not monotone here; grow one sample at a time over a
    # coarse stride, then refine)
    found = []
    least = max(3, math.ceil(STRAIGHT_MIN / step))
    taken = np.zeros(m, bool)
    stride = max(1, least // 4)
    for i0 in range(0, m, stride):
        lo, hi = i0, i0 + least
        if not curve.closed and hi >= m:
            continue
        idx = np.arange(lo, hi + 1) % m
        if line_dev(idx)[0] > tol / 2:
            continue
        while True:
            grew = False
            for nlo, nhi in ((lo - 1, hi), (lo, hi + 1)):
                if not curve.closed and (nlo < 0 or nhi >= m):
                    continue
                if nhi - nlo >= m - 1:
                    continue
                idx2 = np.arange(nlo, nhi + 1) % m
                if line_dev(idx2)[0] <= tol / 2:
                    lo, hi, grew = nlo, nhi, True
            if not grew:
                break
        found.append((hi - lo, lo, hi))
    found.sort(key=lambda x: (-x[0], x[1]))
    out = []
    for length, lo, hi in found:
        idx = np.arange(lo, hi + 1) % m
        if taken[idx].any():
            continue
        taken[idx] = True
        _, c, d = line_dev(idx)
        a, b = p[lo % m], p[hi % m]
        if (b - a) @ d < 0:
            d = -d
        out.append((s[lo % m] if lo >= 0 else s[lo % m] - curve.length, s[lo % m] + (hi - lo) * step, c, d))
    out.sort(key=lambda x: x[0] % curve.length if curve.closed else x[0])
    return out


def _foot(c, d, x) -> np.ndarray:
    return c + float((np.asarray(x, float) - c) @ d) * d


def fit_open(pts, t0=None, t1=None, tol: float = TOL) -> list:
    """Tangent-continuous lines and arcs along the open run `pts` (its first and last points kept exactly), leaving
    along `t0` and arriving along `t1` where given (unit tangents: a neighbour's, so the run joins it tangent), else
    along the curve's own."""
    pts = np.asarray(pts, float)
    curve = Curve(pts, False)
    if curve.length < 1e-6:
        return []
    a, b = pts[0], pts[-1]
    ta = _unit(t0) if t0 is not None else curve.tangent(0.0)
    tb = _unit(t1) if t1 is not None else curve.tangent(curve.length)
    stretches = [x for x in _straights(curve, tol) if x[0] > MIN_PIECE and x[1] < curve.length - MIN_PIECE]
    segs, s_at, p_at, t_at = [], 0.0, a, ta
    for s0, s1, c, d in stretches:
        f0, f1 = _foot(c, d, curve.at(s0)), _foot(c, d, curve.at(s1))
        segs += _fit(curve, s_at, s0, p_at, t_at, f0, d, tol)
        segs.append(("line", _pt(f0), _pt(f1)))
        s_at, p_at, t_at = s1, f1, d
    segs += _fit(curve, s_at, curve.length, p_at, t_at, b, tb, tol)
    return _merged(segs)


def fit_closed(pts, tol: float = TOL) -> list:
    """Tangent-continuous lines and arcs round the closed loop `pts` (no repeat), from its canonical point."""
    p = canonical(np.asarray(pts, float))
    curve = Curve(p, True)
    stretches = _straights(curve, tol)
    if not stretches:
        quarter = [curve.length * k / 4 for k in range(5)]
        segs = []
        for s0, s1 in itertools.pairwise(quarter):
            segs += _fit(curve, s0, s1, curve.at(s0), curve.tangent(s0), curve.at(s1), curve.tangent(s1 % curve.length),
                         tol)
        return _closed_up(_merged(segs))
    segs = []
    k = len(stretches)
    for i, (s0, s1, c, d) in enumerate(stretches):
        f0, f1 = _foot(c, d, curve.at(s0 % curve.length)), _foot(c, d, curve.at(s1 % curve.length))
        segs.append(("line", _pt(f0), _pt(f1)))
        n0, _, cn, dn = stretches[(i + 1) % k]
        g0 = _foot(cn, dn, curve.at(n0 % curve.length))
        end = n0 if i + 1 < k else n0 + curve.length
        segs += _fit(_Wrapped(curve), s1, end, f1, d, g0, dn, tol)
    return _closed_up(_merged(segs))


class _Wrapped:
    """A closed curve read past its length (s mod length)."""

    def __init__(self, curve: Curve):
        self.c = curve

    def at(self, s):
        return self.c.at(np.mod(s, self.c.length))

    def tangent(self, s):
        return self.c.tangent(np.mod(s, self.c.length))


def _closed_up(segs: list) -> list:
    if segs and segs[-1][2] != segs[0][1]:
        last = segs[-1]
        segs[-1] = (last[0], last[1], segs[0][1], *last[3:])
    return segs


def _merged(segs: list) -> list:
    """Neighbouring arcs on one circle (to 1e-9 relative) made one, and zero-length pieces dropped."""
    out = []
    for seg in segs:
        if math.dist(seg[1], seg[2]) < 1e-9:
            continue
        if out and seg[0] == "arc" and out[-1][0] == "arc" and seg[4] == out[-1][4]:
            r0, r1 = math.dist(out[-1][1], out[-1][3]), math.dist(seg[1], seg[3])
            if math.dist(out[-1][3], seg[3]) <= 1e-9 * (1 + r0) and abs(r0 - r1) <= 1e-9 * (1 + r0):
                prev = out[-1]
                sweep = abs(grow_form._arc_sweep(prev[1], prev[2], prev[3], prev[4])[1]) + abs(
                    grow_form._arc_sweep(seg[1], seg[2], seg[3], seg[4])[1])
                if sweep < math.pi:
                    out[-1] = ("arc", prev[1], seg[2], prev[3], prev[4])
                    continue
        if out and seg[0] == "line" and out[-1][0] == "line":
            a, b, c = (np.asarray(x, float) for x in (out[-1][1], out[-1][2], seg[2]))
            if abs(float(np.cross(b - a, c - b))) <= 1e-12 * (1 + float(np.hypot(*(c - a)))) ** 2:
                out[-1] = ("line", out[-1][1], seg[2])
                continue
        out.append(seg)
    return out
