"""A belt's path at its pitch line, in its own plane (G2b spec §2): the tangent spans between its wraps' pitch circles
and its clamps' points, and an arc on each wrap. Pure 2D geometry, in mm and radians: `aicad.kernel.belts` gives it
the circles and points from the wraps' and clamps' frames, and turns the path back into 3D.

A wrap's `sense` is +1 when the belt goes round it counterclockwise (seen from the plane's normal), -1 clockwise: the
wrap's centre lies on the belt's left for +1, on its right for -1. An open belt runs from its first end through its
wraps in order to its second end; a closed one round its wraps and back to the first.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

EPS = 1e-9


TOUCH = 1e-6  # mm: a wrap clear of its neighbours' straight run by more than this does not touch the belt
THROUGH = 1e-6  # mm: a span nearer a wrap's centre than its pitch radius less this runs through it
OVERLAP = 1e-6  # mm: two spans on one line sharing more than this run back over each other


class PathError(ValueError):
    """A path that cannot be solved; `aicad.kits.mech.belt` turns it into `bad-belt` at the belt's line. `wraps`: the
    indices of the wraps it names (the kernel adds their labels)."""

    def __init__(self, message: str, wraps: tuple = ()):
        super().__init__(message)
        self.wraps = tuple(wraps)


@dataclass(frozen=True)
class Circle2:
    """A wrap's pitch circle: `centre` (x, y), radius `r` (mm), `sense` +1 counterclockwise, -1 clockwise."""

    centre: tuple
    r: float
    sense: int


@dataclass(frozen=True)
class Point2:
    """A clamp's point at the pitch line (x, y), and its exit `direction` (a unit vector, or None)."""

    point: tuple
    direction: tuple | None = None


@dataclass(frozen=True)
class Span2:
    """A straight span from `start` to `end`."""

    start: tuple
    end: tuple

    @property
    def length(self) -> float:
        return math.hypot(self.end[0] - self.start[0], self.end[1] - self.start[1])

    @property
    def direction(self) -> tuple:
        L = self.length
        return (1.0, 0.0) if L < EPS else ((self.end[0] - self.start[0]) / L, (self.end[1] - self.start[1]) / L)


@dataclass(frozen=True)
class Arc2:
    """The belt on wrap `index`: about `centre` at radius `r`, from the angle `start` (rad) through `sweep` (rad,
    positive counterclockwise)."""

    index: int
    centre: tuple
    r: float
    start: float
    sweep: float

    @property
    def degrees(self) -> float:
        return math.degrees(abs(self.sweep))

    @property
    def length(self) -> float:
        return self.r * abs(self.sweep)

    def point(self, f: float) -> tuple:
        a = self.start + f * self.sweep
        return (self.centre[0] + self.r * math.cos(a), self.centre[1] + self.r * math.sin(a))


@dataclass(frozen=True)
class Path2:
    """The solved path: `spans` in belt order (open: end -> wrap 0, wrap 0 -> wrap 1, ..., last wrap -> end; closed:
    wrap i -> wrap i + 1, the last back to wrap 0), `arcs` one per wrap in order, `closed`."""

    spans: tuple
    arcs: tuple
    closed: bool

    @property
    def length(self) -> float:
        return sum(s.length for s in self.spans) + sum(a.length for a in self.arcs)

    def pieces(self) -> list:
        """The spans and arcs in belt order: open span 0, arc 0, span 1, ..., span n; closed arc 0, span 0, arc 1,
        span 1, ... (each wrap's arc, then the span that leaves it)."""
        out = []
        if self.closed:
            for arc, span in zip(self.arcs, self.spans):
                out += [arc, span]
            return out
        for span, arc in zip(self.spans, self.arcs):
            out += [span, arc]
        return out + [self.spans[-1]]


def _node(item) -> tuple:
    if isinstance(item, Circle2):
        return item.centre, item.r, item.sense
    return item.point, 0.0, 0


def tangent(a, b) -> tuple:
    """The span from `a` to `b` (each a `Circle2` or a `Point2`): it leaves a's circle and meets b's tangentially,
    each wrap's centre on the side its sense puts it (left for +1). `PathError` when they are too close."""
    ca, ra, sa = _node(a)
    cb, rb, sb = _node(b)
    dx, dy = cb[0] - ca[0], cb[1] - ca[1]
    L = math.hypot(dx, dy)
    k = sb * rb - sa * ra
    if L <= abs(k) + EPS:
        raise PathError(f"two wraps (or a clamp and a wrap) {L:.3g}mm apart are too close for a belt between them in "
                        f"these senses (it needs more than {abs(k):.3g}mm)")
    beta = math.atan2(dy, dx) - math.asin(k / L)
    left = (-math.sin(beta), math.cos(beta))
    p = (ca[0] - sa * ra * left[0], ca[1] - sa * ra * left[1])
    q = (cb[0] - sb * rb * left[0], cb[1] - sb * rb * left[1])
    return p, q


def _arc(index: int, c: Circle2, arrive: tuple, leave: tuple) -> Arc2:
    a0 = math.atan2(arrive[1] - c.centre[1], arrive[0] - c.centre[0])
    a1 = math.atan2(leave[1] - c.centre[1], leave[0] - c.centre[0])
    turn = ((a1 - a0) if c.sense > 0 else (a0 - a1)) % (2 * math.pi)
    if turn > 2 * math.pi - 1e-7:
        turn = 0.0
    return Arc2(index, c.centre, c.r, a0, c.sense * turn)


def _span_text(k: int, n: int, closed: bool) -> str:
    """Span `k` of a path round `n` wraps, by what it joins: "span 0 (from end 0 to wrap 0)"."""
    if closed:
        return f"span {k} (from wrap {k} to wrap {(k + 1) % n})"
    a = "end 0" if k == 0 else f"wrap {k - 1}"
    b = "end 1" if k == n else f"wrap {k}"
    return f"span {k} (from {a} to {b})"


def _span_wraps(k: int, n: int, closed: bool) -> set:
    """The wraps at span `k`'s two ends."""
    return {k, (k + 1) % n} if closed else {k - 1, k} & set(range(n))


def solve(wraps: list, ends: tuple | None) -> Path2:
    """The path round `wraps` (`Circle2`s in belt order) from `ends[0]` to `ends[1]` (`Point2`s), or closed (`ends`
    None). `PathError`: fewer than two wraps, wraps too close, a wrap the belt does not touch, spans that cross or run
    back over each other, a span through a wrap it does not meet."""
    if len(wraps) < 2:
        raise PathError(f"a belt wraps two pulleys or idlers at least, got {len(wraps)}")
    n, closed = len(wraps), ends is None
    nodes = list(wraps) if closed else [ends[0], *wraps, ends[1]]
    pairs = list(zip(nodes, nodes[1:])) + ([(nodes[-1], nodes[0])] if closed else [])
    spans = [Span2(*tangent(a, b)) for a, b in pairs]
    arcs = []
    for i, c in enumerate(wraps):
        if closed:
            arrive, leave = spans[i - 1].end, spans[i].start
        else:
            arrive, leave = spans[i].end, spans[i + 1].start
        arcs.append(_arc(i, c, arrive, leave))
    path = Path2(tuple(spans), tuple(arcs), closed)
    _untouched(wraps, nodes, closed)
    crossed = crossing(path)
    if crossed is not None:
        i, j = crossed
        a, b = _span_text(i, n, closed), _span_text(j, n, closed)
        if _overlap(spans[i], spans[j]):
            raise PathError(f"its {a} and {b} run back over each other along one line: the belt doubles back on "
                            f"itself. On an open belt, ends[0] is the clamp the belt leaves toward its first wrap and "
                            f"ends[1] the one it reaches from its last: swap the ends, or change a wrap's sense")
        raise PathError(f"its {a} and {b} cross: aicad models a flat belt in one plane, its spans apart (a crossed "
                        f"or CoreXY belt is not modelled yet): change a wrap's sense so the belt runs on its other "
                        f"side, or reorder the wraps along the belt")
    _through(path, wraps)
    return path


def _untouched(wraps: list, nodes: list, closed: bool) -> None:
    """`PathError` for a wrap the belt would run straight past: on the straight run between its two neighbours, its
    centre lies more than its radius (and `TOUCH`) on the side away from the one its sense puts it, so it deflects
    nothing (the tangents would loop the belt round it the wrong way)."""
    n = len(wraps)
    if closed and n < 3:
        return
    for i, c in enumerate(wraps):
        before, after = (wraps[i - 1], wraps[(i + 1) % n]) if closed else (nodes[i], nodes[i + 2])
        try:
            p, q = tangent(before, after)
        except PathError:
            continue
        L = math.hypot(q[0] - p[0], q[1] - p[1])
        if L < EPS:
            continue
        d = ((q[0] - p[0]) / L, (q[1] - p[1]) / L)
        rel = (c.centre[0] - p[0], c.centre[1] - p[1])
        along, left = rel[0] * d[0] + rel[1] * d[1], d[0] * rel[1] - d[1] * rel[0]
        gap = c.sense * left - c.r
        if 0.0 <= along <= L and gap > TOUCH:
            side = "left" if c.sense > 0 else "right"
            raise PathError(f"wrap {i} does not touch the belt: the belt runs straight past it between its neighbours, "
                            f"{gap:.3g}mm clear (its sense puts its centre on the belt's {side}): move it {gap:.3g}mm "
                            f"or more into the run so it deflects the belt, change its sense if the belt runs on its "
                            f"other side, or leave it out", wraps=(i,))


def _through(path: Path2, wraps: list) -> None:
    """`PathError` for a span that runs through a wrap other than the two it joins: nearer that wrap's centre than
    its pitch radius (less `THROUGH`)."""
    n = len(wraps)
    for k, span in enumerate(path.spans):
        mine = _span_wraps(k, n, path.closed)
        for i, c in enumerate(wraps):
            if i in mine:
                continue
            d = _distance(c.centre, span)
            if d < c.r - THROUGH:
                raise PathError(f"its {_span_text(k, n, path.closed)} passes {d:.3g}mm from wrap {i}'s centre, inside "
                                f"its pitch circle ({c.r:.3g}mm): the belt would run through it. Move wrap {i} clear "
                                f"of that span, put it where the belt meets it in the wraps' order, or change its "
                                f"sense", wraps=(i,))


def _distance(point, span: Span2) -> float:
    """`point`'s distance from the span (a segment)."""
    L = span.length
    if L < EPS:
        return math.hypot(point[0] - span.start[0], point[1] - span.start[1])
    d = span.direction
    t = min(L, max(0.0, (point[0] - span.start[0]) * d[0] + (point[1] - span.start[1]) * d[1]))
    return math.hypot(point[0] - span.start[0] - t * d[0], point[1] - span.start[1] - t * d[1])


def _cross(o, a, b) -> float:
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def _intersect(s: Span2, t: Span2) -> bool:
    """Whether two spans cross at a point inside both (touching at an end is not a crossing), or run back over each
    other along one line (`_overlap`)."""
    if s.length < EPS or t.length < EPS:
        return False
    d1, d2 = _cross(t.start, t.end, s.start), _cross(t.start, t.end, s.end)
    d3, d4 = _cross(s.start, s.end, t.start), _cross(s.start, s.end, t.end)
    return (d1 * d2 < -EPS and d3 * d4 < -EPS) or _overlap(s, t)


def _overlap(s: Span2, t: Span2) -> bool:
    """Whether two spans lie on one line (each end of `t` within `OVERLAP` of `s`'s line) and share more than
    `OVERLAP` of it: a belt doubling back (an open belt's ends swapped)."""
    if s.length < EPS or t.length < EPS:
        return False
    d = s.direction
    off = [d[0] * (p[1] - s.start[1]) - d[1] * (p[0] - s.start[0]) for p in (t.start, t.end)]
    if any(abs(o) > OVERLAP for o in off):
        return False
    a, b = ((p[0] - s.start[0]) * d[0] + (p[1] - s.start[1]) * d[1] for p in (t.start, t.end))
    return min(s.length, max(a, b)) - max(0.0, min(a, b)) > OVERLAP


def crossing(path: Path2) -> tuple | None:
    """The first two spans that cross or run back over each other, as their indices, or None. Neighbours meet only at
    a wrap's arc, so any two spans crossing inside both is a figure-eight or a crossed belt."""
    n = len(path.spans)
    for i in range(n):
        for j in range(i + 1, n):
            if _intersect(path.spans[i], path.spans[j]):
                return i, j
    return None


def wrap_degrees(path: Path2) -> list:
    """Each wrap's arc of contact, degrees."""
    return [a.degrees for a in path.arcs]


def teeth_in_mesh(arc_deg: float, teeth: int) -> int:
    """Gates' teeth in mesh: the arc's share of the teeth, the fraction dropped (pp. 103-104)."""
    return int(math.floor(arc_deg * teeth / 360.0 + 1e-9))
