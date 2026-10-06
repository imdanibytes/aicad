"""Hole-pattern geometry for card rules (M2e): plain 3-vectors over what a `Measure` returns, and the fitting of hole
centres to a nominal rectangle. Shared by every card whose rule checks a bolt pattern (VESA, NEMA motors, Arca
plates, Gridfinity bases).

Every value here is a plain float in millimetres, a vector a `tuple[float, float, float]`: rules turn `Measure`'s
`Quantity` triples into vectors with `xyz()`, do the geometry, and turn the answer back into text with `mm_text()`
or into a `Quantity` for an `Outcome`.

It also holds the shared countersink check (`countersink_fault`), and the text a rule's message shows of a point or a
length.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass

from aicad.core.units import Quantity

Vec = tuple[float, float, float]
_EPS = 1e-9  # mm: below this a length is nothing (coincident points, collinear corners)


# --- vectors -------------------------------------------------------------------------------------------------------

def xyz(point) -> Vec:
    """A `Measure` point (three `Quantity`, mm) as a plain vector."""
    return tuple(q.value for q in point)


def as_point(v: Vec) -> tuple[Quantity, Quantity, Quantity]:
    """A plain vector (mm) as a `Measure` point, three lengths: for `Measure.inside` and `Measure.in_body`."""
    return tuple(Quantity(c, "length") for c in v)


def add(a: Vec, b: Vec) -> Vec:
    return tuple(x + y for x, y in zip(a, b))


def sub(a: Vec, b: Vec) -> Vec:
    return tuple(x - y for x, y in zip(a, b))


def scale(a: Vec, k: float) -> Vec:
    return tuple(x * k for x in a)


def dot(a: Vec, b: Vec) -> float:
    return sum(x * y for x, y in zip(a, b))


def cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a: Vec) -> float:
    """The vector's length."""
    return math.sqrt(dot(a, a))


def unit_vector(a: Vec) -> Vec:
    """`a` made a unit vector (a non-zero `a`)."""
    return scale(a, 1 / norm(a))


def perpendiculars(n: Vec) -> tuple[Vec, Vec]:
    """Two unit vectors square to the unit `n` and to each other, `(p, n x p)`: any pair, for a round feature, where
    the direction across it does not matter."""
    p = unit_vector(cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0)))
    return p, cross(n, p)


def mean(points: Sequence[Vec]) -> Vec:
    """The points' mean (at least one point)."""
    return tuple(sum(p[i] for p in points) / len(points) for i in range(3))


def in_plane_distance(a: Vec, b: Vec, normal: Vec) -> float:
    """The distance from `a` to `b` in the plane with unit normal `normal`, their offset along it left out: a hole
    centre on the plate's far side compared with a point on the pad."""
    d = sub(a, b)
    return norm(sub(d, scale(normal, dot(d, normal))))


def onto_plane(p: Vec, on: Vec, normal: Vec) -> Vec:
    """`p` moved along the unit `normal` into the plane through `on`."""
    return sub(p, scale(normal, dot(sub(p, on), normal)))


def box_middle(box: dict) -> Vec:
    """The middle of a `Measure.bbox` (`{"min", "max", ...}`): for a centrally symmetric outline its centre at any
    turn, and moved by no cut-out inside it, unlike `Measure.center`."""
    return tuple((lo.value + hi.value) / 2 for lo, hi in zip(box["min"], box["max"]))


def mm_text(x: float) -> str:
    """A length in mm as a rule's message shows it, to 0.01mm: `1.13mm`, `0mm` (never `-0mm`)."""
    return f"{round(x, 2) + 0.0:g}mm"


def point_text(v: Vec) -> str:
    """A point (mm) as a rule's message shows it, to 0.1mm: `(-50.0, -50.0, 8.0)mm`."""
    return f"({', '.join(f'{c + 0.0:.1f}' for c in v)})mm"


# --- countersinks --------------------------------------------------------------------------------------------------

def countersink_fault(seats: Sequence[dict | None], normal: Vec, on: Vec, angles: tuple[float, float],
                      widths: tuple[float, float | None], flush: float) -> tuple[int, str, float, float] | None:
    """The first of `seats` (`Measure.countersinks`, numbered from 1) that is not a countersink in the band, as `(k,
    why, angle, x)`, or None when every one is. In order: `"none"` (no cone; `angle` and `x` 0), `"angle"` (its
    included angle, deg, outside `angles`), `"off"` (its mouth further than `flush` mm off the plane through `on` with
    unit `normal`: `x` is that distance), `"narrow"` or `"wide"` (its widest, `x` mm, outside `widths`; `hi` None
    for no upper limit). The angle and the width hold within 1e-6."""
    lo_a, hi_a = angles
    lo_w, hi_w = widths
    for k, seat in enumerate(seats, start=1):
        if seat is None:
            return k, "none", 0.0, 0.0
        angle, across = seat["angle"].value, seat["diameter"].value
        if not lo_a - 1e-6 <= angle <= hi_a + 1e-6:
            return k, "angle", angle, across
        off = abs(dot(sub(xyz(seat["mouth"]), on), normal))
        if off > flush:
            return k, "off", angle, off
        if across < lo_w - 1e-6:
            return k, "narrow", angle, across
        if hi_w is not None and across > hi_w + 1e-6:
            return k, "wide", angle, across
    return None


def countersinks_text(seats: Sequence[dict]) -> str:
    """Each countersink's angle and width: `82deg, 8.73mm across; 82deg, 8.73mm across`."""
    return "; ".join(f"{s['angle'].value:g}deg, {mm_text(s['diameter'].value)} across" for s in seats)


# --- the rectangle a hole pattern lies on --------------------------------------------------------------------------

def _hull(points: list[tuple[float, float]]) -> list[tuple[float, float]]:
    """The 2D convex hull's corners, counter-clockwise, points on its edges left out (Andrew's monotone chain)."""
    pts = sorted(set(points))
    if len(pts) < 3:
        return pts

    def turn(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    lower, upper = [], []
    for chain, seq in ((lower, pts), (upper, reversed(pts))):
        for p in seq:
            while len(chain) >= 2 and turn(chain[-2], chain[-1], p) <= _EPS:
                chain.pop()
            chain.append(p)
    return lower[:-1] + upper[:-1]


def rectangle_corners(points: Sequence[Vec]) -> list[Vec] | None:
    """The four points at the corners of the rectangle the (coplanar) `points` lie on, counter-clockwise about the
    plane's normal, or None for fewer than four points, collinear ones, or no four distinct corners.

    The rectangle is the smallest-area one round the points' convex hull (rotating calipers over the hull's edges),
    and each of its corners takes the nearest point. Holes along the edges (MIS-F's 100mm steps, MIS-E's mid-sides),
    however lopsided, lie on the hull's edges and never move it, where "the four furthest from the mean" would."""
    pts = list(points)
    if len(pts) < 4:
        return None
    middle = mean(pts)
    a = max(pts, key=lambda p: norm(sub(p, middle)))
    b = max(pts, key=lambda p: norm(sub(p, a)))
    e1 = sub(b, a)
    if norm(e1) < _EPS:
        return None
    normal = max((cross(e1, sub(p, a)) for p in pts), key=norm)
    if norm(normal) < _EPS * max(1.0, norm(e1)):
        return None  # collinear
    e1, normal = scale(e1, 1 / norm(e1)), scale(normal, 1 / norm(normal))
    e2 = cross(normal, e1)
    flat = [(dot(sub(p, middle), e1), dot(sub(p, middle), e2)) for p in pts]
    hull = _hull(flat)
    if len(hull) < 3:
        return None
    best = None
    for i, p in enumerate(hull):
        q = hull[(i + 1) % len(hull)]
        d = (q[0] - p[0], q[1] - p[1])
        length = math.hypot(*d)
        if length < _EPS:
            continue
        d = (d[0] / length, d[1] / length)
        n = (-d[1], d[0])
        along = [h[0] * d[0] + h[1] * d[1] for h in hull]
        across = [h[0] * n[0] + h[1] * n[1] for h in hull]
        area = (max(along) - min(along)) * (max(across) - min(across))
        if best is None or area < best[0] - _EPS:
            best = (area, d, n, min(along), max(along), min(across), max(across))
    _, d, n, lo_d, hi_d, lo_n, hi_n = best
    box = [(lo_d, lo_n), (hi_d, lo_n), (hi_d, hi_n), (lo_d, hi_n)]  # counter-clockwise: n is d turned +90deg
    picked = []
    for s, t in box:
        corner = (s * d[0] + t * n[0], s * d[1] + t * n[1])
        picked.append(min(range(len(pts)), key=lambda i: math.hypot(flat[i][0] - corner[0], flat[i][1] - corner[1])))
    if len(set(picked)) < 4:
        return None
    return [pts[i] for i in picked]


@dataclass(frozen=True)
class RectangleFit:
    """Hole centres fitted to a nominal `w` x `h` rectangle. `centre` is the corners' mean; `u` and `v` are unit
    axes in the holes' plane, `w` along `u` and `h` along `v` (the nominal sizes, swapped from the asked `width` x
    `height` when the pattern lies turned); `sides` the measured sides, the asked `width`'s first; `worst` the furthest
    any corner, or any other hole on an allowed place, lies from its place; `stray` the distances of the holes on
    no allowed place from the nearest one, the furthest first."""

    centre: Vec
    u: Vec
    v: Vec
    w: float
    h: float
    sides: tuple[float, float]
    worst: float
    stray: tuple[float, ...]

    def at(self, x: float, y: float) -> Vec:
        """The point `x` along `u` and `y` along `v` from the centre."""
        return add(self.centre, add(scale(self.u, x), scale(self.v, y)))


def fit_rectangle(points: Sequence[Vec], width: float, height: float, tolerance: float,
                  extra_places: Callable[[float, float], Iterable[tuple[float, float]]] | None = None
                  ) -> RectangleFit | None:
    """`points` fitted to a `width` x `height` rectangle (mm), in any orientation, or None when they lie on no
    rectangle (`rectangle_corners`). The corners are compared with the nominal corners; every other point with the
    corners and the allowed places `extra_places(width, height)` gives, each `(along width, along height)` from the
    centre in the orientation asked: within `tolerance` it is on that place (`worst`), beyond it a `stray`.

    The fit owns the orientation: when the pattern lies turned (the asked `width` along `v`), it maps each extra
    place `(x, y)` to `(y, x)` along `(u, v)` itself, so the callable never sees how the holes lie. A rectangle has
    no handedness, though: the signs of `u` and `v` are the fit's own, so a place is matched up to the rectangle's
    mirror symmetry, and a one-sided place (`(0, +h/2)` alone) may be checked against the opposite side."""
    corners = rectangle_corners(points)
    if corners is None:
        return None
    c = mean(corners)
    k0, k1, k2, k3 = corners
    along, across = add(sub(k1, k0), sub(k2, k3)), add(sub(k3, k0), sub(k2, k1))
    if norm(along) < _EPS:
        return None
    u = scale(along, 1 / norm(along))
    across = sub(across, scale(u, dot(across, u)))
    if norm(across) < _EPS:
        return None
    v = scale(across, 1 / norm(across))
    lu = (norm(sub(k1, k0)) + norm(sub(k2, k3))) / 2
    lv = (norm(sub(k3, k0)) + norm(sub(k2, k1))) / 2
    turned = abs(lu - height) + abs(lv - width) < abs(lu - width) + abs(lv - height)  # the asked width along v
    w, h, sides = (height, width, (lv, lu)) if turned else (width, height, (lu, lv))
    worst = 0.0
    for k in corners:
        d = sub(k, c)
        place = add(c, add(scale(u, math.copysign(w / 2, dot(d, u))), scale(v, math.copysign(h / 2, dot(d, v)))))
        worst = max(worst, norm(sub(k, place)))
    extra = [(y, x) if turned else (x, y) for x, y in (extra_places(width, height) if extra_places else ())]
    nominal = [(x * w / 2, y * h / 2) for x in (-1, 1) for y in (-1, 1)] + extra
    places = [add(c, add(scale(u, x), scale(v, y))) for x, y in nominal]
    stray = []  # two holes on one place would overlap, which the kernel refuses
    for p in points:
        if any(p is k for k in corners):
            continue
        off = min(norm(sub(p, q)) for q in places)
        if off > tolerance + _EPS:
            stray.append(off)
        else:
            worst = max(worst, off)
    return RectangleFit(c, u, v, w, h, sides, worst, tuple(sorted(stray, reverse=True)))
