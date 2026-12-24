"""A crossing's hump (crossings spec §2): where one cable's straight lies over another's run, the straight is lifted
over it. Pure Python (numpy): the pieces are `cable_path`'s `PathLine` and `PathArc`, so a crossing is read and laid without
OpenCascade.

Where. Two runs of pieces, a and b, are sampled (arcs at 1mm or 2deg, the finer) and every pair of segments' closest
points found at once. Each pair of pieces with segments nearer than `reach` is then read on the pieces themselves,
over those segments' range: a line against a line in closed form; a pair with an arc at every local minimum of the
distance along one piece's parameter, scanned finer than the sampling and bisected on the sign of its derivative,
the other's closest point exact (a point's foot on a line or an arc). A minimum is an approach where it is under
`reach`, not at the end of a range short of its piece, and not at a joint the distance still falls past; one at a
joint, read on both pieces, is kept once. The derivative changes sign at the minimum to machine precision, so the
points come out the same however the runs were sampled or which way they run.

The lift. `n = t_a × t_b / |t_a × t_b|` is square to both axes, and their nearest points lie apart along it by
`(p_a − p_b)·n`. a is lifted along n by `h = r_a + r_b − |(p_a − p_b)·n|`, on the side its axis already lies.
Lifted that far, a's axis keeps `r_a + r_b` from b's wherever it is over b; off the top, a point `u` along a from
the crossing lies `|u|·sin θ` from b's axis in the plane square to n, so a flat top `2c` long with
`c = (r_a + r_b) / sin θ` keeps the gap whatever the ramps do.

The ramp. An S of two arcs at the span's radius R, each turning φ, rises `2R(1 − cos φ) = h` over a run
`L = 2R sin φ = 2·√(h·(R − h/4))`. Its length is `2Rφ`, so a hump (two ramps) adds `4R(φ − sin φ)`. φ is taken as
`2·asin(√(h/4R))`, the same angle as `acos(1 − h/2R)` without its loss for a small h. Humps whose ends overlap on one
straight are one hump at the higher lift, its top over both tops (`merge`)."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.cards._core import Source
from aicad.errors import AicadError
from aicad.kits.wiring.path import PIECE_TOL, PathArc, PathLine, _arc, _floats
from aicad.core.sources import Factor


class CrossingError(AicadError, ValueError):
    """A lift that can't be signed or laid as asked (a side not one of `SIDES`, or square to the lift; a lift not
    square to its straight): `bad-cable`, where the kernel reads it as a crossing that fails."""

    code = "bad-cable"


AICAD_CROSSING = Source("aicad's own crossing rule", "a wire crossing another at under 15deg runs along it, not "
                        "across: its hump's top (2(r_a + r_b)/sin θ) grows past 7.7 diameters and the two are better "
                        "held together", "typical",
                        note="assumed: no maker or standard gives a least angle for one wire laid over another; 15deg "
                             "keeps the top under about 8 of the pair's diameters")
CROSS_MIN = Factor(math.radians(15.0), AICAD_CROSSING)  # rad: a crossing shallower than this is not laid
SAMPLE_STEP = 1.0  # mm: an arc is sampled at this or ARC_STEP, the finer
ARC_STEP = math.radians(2.0)  # rad
MEET_TOL = 1e-6  # mm: axes nearer than this along n meet; the sign is the declared side's or aicad's
SIGN_TOL = 1e-9  # a component of n under this has no sign
PARALLEL_TOL = 1e-9  # rad: lines nearer than this to parallel have no n
ROOM_TOL = 1e-9  # mm: a hump overrunning its straight by less than this (rounding) still fits
JOINT_TOL = 1e-6  # mm: two minima this near are one, at a joint
H_TOL = 1e-6  # mm: a lift under this is no hump (its arcs would be under PIECE_TOL; OCCT-051)
SIDES = {"+x": (0, 1.0), "-x": (0, -1.0), "+y": (1, 1.0), "-y": (1, -1.0), "+z": (2, 1.0), "-z": (2, -1.0)}
_CHUNK = 1_000_000  # segment pairs computed at once


@dataclass(frozen=True)
class Approach:
    """Where run a comes nearest run b: on a's piece `index`, `x` (mm) along it from its start; `p_a`, `p_b` the
    closest points, `t_a`, `t_b` the unit tangents there, `distance` (mm) between them."""

    index: int
    x: float
    p_a: tuple
    p_b: tuple
    t_a: tuple
    t_b: tuple
    distance: float


@dataclass(frozen=True)
class Lift:
    """A crossing's lift: `n` the unit direction a is lifted along, `h` (mm) how far, `theta` (rad, 0..π/2) the
    angle between the lines, `c` (mm) the top's half length, `chosen` whether aicad picked n's sign. Parallel lines
    have `theta` 0, `n` zero and `c` infinite."""

    n: tuple
    h: float
    theta: float
    c: float
    chosen: bool


@dataclass(frozen=True)
class Hump:
    """A straight humped: its `pieces`, the length they add (`extra`, mm), and `reason`, why it can't be laid (then
    `pieces` is the straight alone and `extra` 0), or None."""

    pieces: tuple
    extra: float
    reason: str | None = None


# --- a piece read by its own parameter: mm along a line, radians round an arc -------------------------------------


def _span_of(piece) -> float:
    return piece.length if isinstance(piece, PathLine) else piece.angle


def _side(arc: PathArc) -> np.ndarray:
    return (np.asarray(arc.centre) - np.asarray(arc.start)) / arc.radius


def _at(piece, s: float) -> np.ndarray:
    if isinstance(piece, PathLine):
        return np.asarray(piece.start, dtype=float) + s * np.asarray(piece.tangent)
    side = _side(piece)
    return np.asarray(piece.centre) - piece.radius * math.cos(s) * side + piece.radius * math.sin(s) * np.asarray(
        piece.tangent)


def _tangent_at(piece, s: float) -> np.ndarray:
    if isinstance(piece, PathLine):
        return np.asarray(piece.tangent, dtype=float)
    t = math.cos(s) * np.asarray(piece.tangent) + math.sin(s) * _side(piece)
    return t / np.linalg.norm(t)


def _along(piece, s: float) -> float:
    """mm from the piece's start at parameter s."""
    return s if isinstance(piece, PathLine) else piece.radius * s


def _foot(piece, q) -> float:
    """The parameter of the point of `piece` nearest q."""
    q = np.asarray(q, dtype=float)
    if isinstance(piece, PathLine):
        return min(max(float(np.dot(q - piece.start, piece.tangent)), 0.0), piece.length)
    v = q - np.asarray(piece.centre)
    s = math.atan2(float(np.dot(v, piece.tangent)), float(-np.dot(v, _side(piece))))
    if 0.0 <= s <= piece.angle:
        return s
    ends = (0.0, piece.angle)
    return min(ends, key=lambda e: float(np.linalg.norm(_at(piece, e) - q)))


def _samples(piece) -> np.ndarray:
    """The parameters `piece` is sampled at, its ends included."""
    if isinstance(piece, PathLine):
        return np.array([0.0, piece.length])
    m = max(1, math.ceil(max(piece.length / SAMPLE_STEP, piece.angle / ARC_STEP)))
    return np.linspace(0.0, piece.angle, m + 1)


def _polyline(pieces):
    """Each segment's ends (two arrays of points), and its piece and parameters at its ends."""
    p0, p1, which, s0, s1 = [], [], [], [], []
    for k, piece in enumerate(pieces):
        ss = _samples(piece)
        pts = np.array([_at(piece, s) for s in ss])
        p0.append(pts[:-1])
        p1.append(pts[1:])
        which += [k] * (len(ss) - 1)
        s0.append(ss[:-1])
        s1.append(ss[1:])
    return (np.concatenate(p0), np.concatenate(p1), np.array(which), np.concatenate(s0), np.concatenate(s1))


def _closest(p1, q1, p2, q2):
    """Segment against segment (Ericson §5.1.9), broadcast: the fractions s, t along each and the distance."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a = np.einsum("...i,...i", d1, d1)
    e = np.einsum("...i,...i", d2, d2)
    f = np.einsum("...i,...i", d2, r)
    c = np.einsum("...i,...i", d1, r)
    b = np.einsum("...i,...i", d1, d2)
    denom = a * e - b * b
    tiny = 1e-300
    s = np.where(denom > 1e-12 * a * e, np.clip((b * f - c * e) / np.maximum(denom, tiny), 0, 1), 0.0)
    t = (b * s + f) / np.maximum(e, tiny)
    s = np.where(t < 0, np.clip(-c / np.maximum(a, tiny), 0, 1), np.where(t > 1, np.clip((b - c) / np.maximum(
        a, tiny), 0, 1), s))
    t = np.clip(t, 0, 1)
    gap = p1 + d1 * s[..., None] - (p2 + d2 * t[..., None])
    return s, t, np.linalg.norm(gap, axis=-1)


def _gap(outer, inner, s: float) -> float:
    p = _at(outer, s)
    return float(np.linalg.norm(p - _at(inner, _foot(inner, p))))


def _slope(outer, inner, s: float) -> float:
    """Half the derivative of the squared distance from `outer` at s to `inner` (its foot exact)."""
    p = _at(outer, s)
    return float(np.dot(p - _at(inner, _foot(inner, p)), _tangent_at(outer, s)))


def _bisect(outer, inner, lo: float, hi: float) -> float:
    """The parameter of `outer` in [lo, hi] nearest `inner`: a zero of the distance's derivative, found by bisection
    on its sign, or the nearer end where it has none."""
    if _slope(outer, inner, lo) >= 0 or _slope(outer, inner, hi) <= 0:
        return min((lo, hi), key=lambda s: _gap(outer, inner, s))
    for _ in range(200):
        mid = 0.5 * (lo + hi)
        if mid <= lo or mid >= hi:
            break
        if _slope(outer, inner, mid) < 0:
            lo = mid
        else:
            hi = mid
    return min((lo, hi), key=lambda s: _gap(outer, inner, s))


def _minima(outer, inner, rng) -> list:
    """Each local minimum of the distance from `outer` (parameters in `rng`) to `inner`: scanned at a quarter of
    the sampling step, each bisected."""
    lo, hi = rng
    step = min(SAMPLE_STEP / outer.radius, ARC_STEP) / 4
    m = max(8, math.ceil((hi - lo) / step))
    ss = np.linspace(lo, hi, m + 1)
    g = [_gap(outer, inner, s) for s in ss]
    out = []
    for k in range(m + 1):
        if (k == 0 or g[k] <= g[k - 1]) and (k == m or g[k] < g[k + 1]):
            out.append(_bisect(outer, inner, float(ss[max(k - 1, 0)]), float(ss[min(k + 1, m)])))
    return out


def _refine(pa, pb, range_a, range_b) -> list:
    """The local closest points of piece `pa` (parameters in `range_a`) and `pb` (in `range_b`): their parameters
    on each."""
    if isinstance(pa, PathLine) and isinstance(pb, PathLine):
        s, t, _ = _closest(np.asarray(pa.start, dtype=float), np.asarray(pa.end, dtype=float),
                           np.asarray(pb.start, dtype=float), np.asarray(pb.end, dtype=float))
        return [(float(s) * pa.length, float(t) * pb.length)]
    if isinstance(pa, PathLine):  # search round b's arc; a's foot is exact
        return [(_foot(pa, _at(pb, t)), t) for t in _minima(pb, pa, range_b)]
    return [(s, _foot(pb, _at(pa, s))) for s in _minima(pa, pb, range_a)]


def _past_joint(run, k: int, s: float, other) -> bool:
    """Whether a closest point at parameter s of `run[k]`, at one of its ends, is no minimum: the distance to
    `other` still falls into the next piece of the run there."""
    tol = 1e-12
    if s >= _span_of(run[k]) - tol and k + 1 < len(run):
        return _slope(run[k + 1], other, 0.0) < -tol
    if s <= tol and k > 0:
        return _slope(run[k - 1], other, _span_of(run[k - 1])) > tol
    return False


def _inside(piece, s: float, rng) -> bool:
    """Whether s is no end of `rng` short of the piece's own ends (a minimum there lies outside the range)."""
    tol = 1e-12
    return not ((s <= rng[0] + tol and rng[0] > tol) or (s >= rng[1] - tol and rng[1] < _span_of(piece) - tol))


def approaches(pieces_a, pieces_b, reach: float) -> list:
    """Each place run a (a sequence of `PathLine`/`PathArc`) comes within `reach` of run b, axis to axis, in order along a:
    each local minimum of the distance under `reach`, one where it falls at a joint."""
    pieces_a, pieces_b = list(pieces_a), list(pieces_b)
    if not pieces_a or not pieces_b:
        return []
    (lo_a, hi_a), (lo_b, hi_b) = _box(pieces_a), _box(pieces_b)
    if np.any(lo_a - reach > hi_b) or np.any(lo_b - reach > hi_a):
        return []  # their boxes more than reach apart: nothing to sample
    a0, a1, wa, sa0, sa1 = _polyline(pieces_a)
    b0, b1, wb, sb0, sb1 = _polyline(pieces_b)
    ranges = {}  # (piece of a, piece of b) -> the parameter ranges of their segments in reach
    rows = max(1, _CHUNK // len(b0))
    for i0 in range(0, len(a0), rows):
        _, _, d = _closest(a0[i0:i0 + rows, None, :], a1[i0:i0 + rows, None, :], b0[None, :, :], b1[None, :, :])
        for i, j in zip(*np.nonzero(d < reach)):
            i, j = int(i) + i0, int(j)
            key = (int(wa[i]), int(wb[j]))
            ra, rb = ranges.get(key, ((math.inf, -math.inf), (math.inf, -math.inf)))
            ranges[key] = ((min(ra[0], sa0[i]), max(ra[1], sa1[i])), (min(rb[0], sb0[j]), max(rb[1], sb1[j])))
    found = []
    for (ka, kb), (ra, rb) in sorted(ranges.items()):
        pa, pb = pieces_a[ka], pieces_b[kb]
        ra, rb = _widened(pa, ra), _widened(pb, rb)
        for s, t in _refine(pa, pb, ra, rb):
            p, q = _at(pa, s), _at(pb, t)
            d = float(np.linalg.norm(p - q))
            if d >= reach or not (_inside(pa, s, ra) and _inside(pb, t, rb)):
                continue
            if _past_joint(pieces_a, ka, s, pb) or _past_joint(pieces_b, kb, t, pa):
                continue
            found.append((d, ka, kb, s, t, p, q))
    kept = []
    for d, ka, kb, s, t, p, q in sorted(found, key=lambda f: f[0]):  # one minimum at a joint, read on two pieces
        if any(np.linalg.norm(p - k[5]) < JOINT_TOL and np.linalg.norm(q - k[6]) < JOINT_TOL for k in kept):
            continue
        kept.append((d, ka, kb, s, t, p, q))
    out = [Approach(ka, float(_along(pieces_a[ka], s)), _floats(p), _floats(q),
                    _floats(_tangent_at(pieces_a[ka], s)), _floats(_tangent_at(pieces_b[kb], t)), d)
           for d, ka, kb, s, t, p, q in kept]
    return sorted(out, key=lambda ap: (ap.index, ap.x))


def _box(pieces) -> tuple:
    """A box holding every piece: a line's two ends, an arc's whole circle's (its centre ± its radius each way)."""
    pts = []
    for piece in pieces:
        if isinstance(piece, PathLine):
            pts += [np.asarray(piece.start, dtype=float), np.asarray(piece.end, dtype=float)]
        else:
            c = np.asarray(piece.centre, dtype=float)
            pts += [c - piece.radius, c + piece.radius]
    pts = np.array(pts)
    return pts.min(axis=0), pts.max(axis=0)


def _widened(piece, rng):
    """`rng` grown by one sample step each way, within the piece."""
    step = 0.0 if isinstance(piece, PathLine) else min(SAMPLE_STEP / piece.radius, ARC_STEP)
    return max(0.0, rng[0] - step), min(_span_of(piece), rng[1] + step)


# --- the lift ------------------------------------------------------------------------------------------------------


def lift_of(approach: Approach, r_a: float, r_b: float, side: str | None = None) -> Lift:
    """The lift over an approach (spec §2): n signed by the side a's axis lies on; where the axes meet, by `side`
    (one of `SIDES`); otherwise toward +z, then +y, then +x, `chosen`."""
    if side is not None and side not in SIDES:
        raise CrossingError(f"side {side!r} is not one of {', '.join(SIDES)}")
    ta, tb = np.asarray(approach.t_a, dtype=float), np.asarray(approach.t_b, dtype=float)
    cross = np.cross(ta, tb)
    sin = float(np.linalg.norm(cross))
    theta = math.atan2(sin, abs(float(np.dot(ta, tb))))
    if theta < PARALLEL_TOL:
        return Lift((0.0, 0.0, 0.0), max(0.0, r_a + r_b - approach.distance), 0.0, math.inf, False)
    n = cross / sin
    apart = float(np.dot(np.subtract(approach.p_a, approach.p_b), n))
    chosen = False
    if abs(apart) > MEET_TOL:
        sign = math.copysign(1.0, apart)
    elif side is not None:
        axis, want = SIDES[side]
        if abs(n[axis]) <= SIGN_TOL:
            raise CrossingError(f"side {side!r} can't sign the lift: the lift is square to both cables, "
                             f"n = ±({n[0]:.3f}, {n[1]:.3f}, {n[2]:.3f}), and has no {side[1]} component; give "
                             f"a side along it")
        sign = want * math.copysign(1.0, n[axis])
    else:
        k = next(k for k in (2, 1, 0) if abs(n[k]) > SIGN_TOL)
        sign, chosen = math.copysign(1.0, n[k]), True
    n = sign * n
    h = r_a + r_b - abs(apart)
    return Lift(_floats(n), h if h > 0 else 0.0, theta, (r_a + r_b) / math.sin(theta), chosen)


# --- the hump ------------------------------------------------------------------------------------------------------


def ramp_run(h: float, R: float) -> float:
    """L, the run of a ramp rising h at R."""
    return 2.0 * math.sqrt(h * (R - h / 4.0))


def _phi(h: float, R: float) -> float:
    return 2.0 * math.asin(math.sqrt(h / (4.0 * R)))


def merge(spans, R: float) -> list:
    """Intervals `(lo, hi, h)` on one line (`lo = x − c − L`, `hi = x + c + L`, L at h and R) merged where they
    overlap: one interval at the higher lift whose top runs from the first top's start to the last top's end, its
    ramps recomputed at that lift, and merged again while any overlap. In order along the line."""
    out = sorted((float(lo), float(hi), float(h)) for lo, hi, h in spans)
    while True:
        merged, changed = [], False
        for lo, hi, h in out:
            if merged and lo < merged[-1][1]:
                plo, phi_, ph = merged.pop()
                top0 = min(plo + ramp_run(ph, R), lo + ramp_run(h, R))
                top1 = max(phi_ - ramp_run(ph, R), hi - ramp_run(h, R))
                hh = max(h, ph)
                L = ramp_run(hh, R)
                merged.append((top0 - L, top1 + L, hh))
                changed = True
            else:
                merged.append((lo, hi, h))
        out = sorted(merged)
        if not changed:
            return out


def _unit_square(n, t) -> np.ndarray:
    n = np.asarray(n, dtype=float)
    n = n - float(np.dot(n, t)) * t
    size = float(np.linalg.norm(n))
    if size < 1e-9:
        raise CrossingError("a hump's lift must be square to its straight")
    return n / size


def hump_many(line: PathLine, humps_wanted, n, R: float) -> Hump:
    """The humps `(x, c, h)` laid on `line`, all lifted along `n` at R, overlapping ones merged; each with h under
    H_TOL, or arcs under PIECE_TOL, left out. All or none: one that can't be laid gives the reason and the straight alone."""
    wanted = [(float(x), float(c), float(h)) for x, c, h in humps_wanted
              if h >= H_TOL and (h > 2 * R or R * _phi(h, R) >= PIECE_TOL)]
    if not wanted:
        return Hump((line,), 0.0)
    for x, c, h in wanted:
        if h > 2 * R:
            return Hump((line,), 0.0, f"h > 2R: the lift {h:.2f}mm is over twice the bend radius {R:.2f}mm")
    t = np.asarray(line.tangent, dtype=float)
    n = _unit_square(n, t)
    spans = merge([(x - c - ramp_run(h, R), x + c + ramp_run(h, R), h) for x, c, h in wanted], R)
    length = line.length
    for lo, hi, h in spans:
        if lo < -ROOM_TOL or hi > length + ROOM_TOL:  # a hump that just fits, less rounding
            mid = 0.5 * (lo + hi)
            return Hump((line,), 0.0, f"no room: the hump needs {hi - lo:.1f}mm of straight centred {mid:.1f}mm "
                                      f"along it; the straight is {length:.1f}mm ({max(mid, 0):.1f}mm before, "
                                      f"{max(length - mid, 0):.1f}mm after)")
    start = np.asarray(line.start, dtype=float)
    pieces, here, extra = [], start, 0.0
    for lo, hi, h in spans:
        ground = start + lo * t
        if float(np.linalg.norm(ground - here)) >= PIECE_TOL:
            pieces.append(PathLine(_floats(here), _floats(ground)))
            here = ground
        phi, L = _phi(h, R), ramp_run(h, R)
        top = hi - lo - 2 * L
        for k, tw in enumerate((n, -n)):  # up, then down
            first = _arc(here, t, tw, phi, R)
            back = -(-math.sin(phi) * t + math.cos(phi) * tw)  # square to its tangent, the far side
            second = _arc(first.end, first.end_tangent, back, phi, R)
            pieces += [first, second]
            here = np.asarray(second.end)
            if k == 0 and top >= PIECE_TOL:
                there = here + top * t
                pieces.append(PathLine(_floats(here), _floats(there)))
                here = there
        extra += 4 * R * (phi - math.sin(phi))
    if float(np.linalg.norm(np.asarray(line.end) - here)) >= PIECE_TOL:
        pieces.append(PathLine(_floats(here), _floats(line.end)))
    return Hump(tuple(pieces), extra)


def hump(line: PathLine, x: float, c: float, h: float, n, R: float) -> Hump:
    """One hump on `line`: its top centred `x` along it, `2c` long, lifted h along n (a unit vector square to the
    line), each ramp an S of two arcs at R."""
    return hump_many(line, [(x, c, h)], n, R)
