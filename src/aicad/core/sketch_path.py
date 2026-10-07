"""`Sketch.path` (spec §3.4, M2b Task 2b): an outline of lines, arcs,
tangent arcs, splines (G1 Task 1) and fillets, built one segment at a time
from a start point.

    Sketch.path(start=(0*mm, 0*mm))
        .line_to((20*mm, 0*mm), key="foot")
        .line_to((20*mm, 2*mm))
        .arc_to((12*mm, 8*mm), radius=13*mm, ccw=False, key="web_fillet")
        .tangent_arc_to((5*mm, 12*mm))
        .fillet(1*mm)
        ...
        .close()            # or .mirror("v") for a half profile

Positions are in the sketch frame's (u, v), relative to its origin (a
path is not centred). Each step returns a new builder (a value); `close()`
and `mirror()` return the `Sketch` (kind `"path"`).

- `line_to(p)` draws a straight segment to `p`.
- `arc_to(p, radius=r, ccw=True)` draws the minor arc (at most a half turn)
  of radius `r` to `p`, turning counterclockwise about n (`ccw=False`:
  clockwise); `arc_to(p, through=q)` the arc through `q` instead;
  `arc_to(p, center=c)` (or `centre=c`) the arc about `c`, of the radius
  from the current point to `c`, counterclockwise unless `ccw=False`,
  through any sweep short of a full turn; `p` is projected onto that
  circle (along the ray from `c`), and may be off it by at most 0.01mm; further
  is `invalid-sketch` naming the point meant (M2 decision, 2026-10-01, M2c Task 1).
  With `center=` the default is counterclockwise (u towards v, seen from n),
  so the arc is the long one when the way you mean is clockwise: from
  (10, 0) to (0, 10) about the origin it is the quarter turn, but from
  (0, 10) to (10, 0) it is three quarters; pass `ccw=False` for the quarter.
  `radius=` is always the minor arc, `ccw=` only choosing its side.
- `tangent_arc_to(p)` draws the arc to `p` tangent to the segment before
  (after a spline, only one given an `end_tangent`).
- `spline_through([p1, p2, ...], start_tangent=None, end_tangent=None)`
  draws a B-spline from the current point through at least 2 more points,
  ending at the last; the tangents are optional (u, v) directions (plain
  numbers, normalised), and without them the kernel's interpolation
  (`GeomAPI_Interpolate`) sets the ends. It is one smooth edge (one face
  when swept). No fillet may round a corner next to it. It is checked as
  its polyline: fewer than 2 points, a repeated point, a non-finite value,
  or a polyline crossing itself or another segment is `invalid-sketch`.
- `fillet(r)` rounds the corner at the current point, between the segment
  before and the one after (the closing line, or segment 0 when the path
  is already back at its start).
- `close()` ends the outline, adding a line back to the start unless the
  path is already there (`close(fillet=r)` also rounds the start corner);
  `mirror("v")` ends a half profile drawn from and back to the v axis
  (u = 0) by adding its mirror image across that axis (`"u"`: across
  v = 0). An end segment that meets its image with no corner (a line
  square to the axis, an arc centred on it) is merged with it into one
  segment keeping its key (M2 decision, 2026-09-30).

Keys: a segment's is the one given (`key="foot"`, a name), else its
0-based index in the order drawn (the closing line counts); a fillet's
`fillet[i]`, i its order among the fillets; a mirrored copy's
`mirror[<key>]`. `sketch.keys` lists them in outline order.

Validation (`invalid-sketch`, the message naming the segment at fault):
an outline that is not closed, a zero-length segment, an arc radius too
small for its chord, a through point in line with its ends, a fillet too
large for its segments (or two overlapping on one), a fillet at a smooth
corner, a segment folding back or meeting another (lines and arcs alike),
a duplicated key. A clockwise outline is kept: its segments are stored
counterclockwise (each reversed) for the kernel, with the same keys.

Every geometric value is resolved here, in pure Python: `dims["segments"]`
holds, in counterclockwise order, `(key, "line", (a, b))`, `(key,
"arc", (a, mid, b), centre, radius, ccw)` and `(key, "spline", points, t0,
t1)` (`points` from its start to its end, `t0`/`t1` unit (u, v) or None; a
clockwise outline's spline is stored reversed: its points reversed, `t0,
t1 = -t1, -t0`), which `kernel.sketch` builds edge by edge."""
import dataclasses
import math
import re
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError, Sketch, _arc_span, _mm, _segments_meet
from aicad.core.units import to_mm, value_text
from aicad.errors import caller_source

Point = tuple[float, float]

TAU = 2 * math.pi
# a key given by the author: a name, as a path writes it inside side[...]
_KEY = re.compile(r"[A-Za-z_+\-][A-Za-z0-9_+\-]*")
# two unit tangents this close (|cross|) are parallel: a smooth corner or a fold
_PARALLEL = 1e-9
# an end segment this close (relative to its size) to square to the mirror line, or centred on it, is merged
_SEAM = 1e-9


def _sub(a: Point, b: Point) -> Point:
    return (a[0] - b[0], a[1] - b[1])


def _add(a: Point, b: Point) -> Point:
    return (a[0] + b[0], a[1] + b[1])


def _mul(a: Point, k: float) -> Point:
    return (a[0] * k, a[1] * k)


def _dot(a: Point, b: Point) -> float:
    return a[0] * b[0] + a[1] * b[1]


def _cross(a: Point, b: Point) -> float:
    return a[0] * b[1] - a[1] * b[0]


def _unit(a: Point) -> Point:
    n = math.hypot(*a)
    return (a[0] / n, a[1] / n)


def _left(a: Point) -> Point:
    return (-a[1], a[0])


def _neg(a: Point | None) -> Point | None:
    return None if a is None else (-a[0], -a[1])


def _angle(p: Point, c: Point) -> float:
    return math.atan2(p[1] - c[1], p[0] - c[0])


def _pt(p: Point) -> str:
    return f"({_mm(p[0] + 0.0)}, {_mm(p[1] + 0.0)})"


def _pair(p: Point) -> str:
    """`(12, 3)mm`: a point with one unit."""
    return f"({p[0] + 0.0:g}, {p[1] + 0.0:g})mm"


def _args(message: str, source: str | None) -> ModelError:
    return ModelError(message, code="bad-feature-args", source=source)


@dataclass(frozen=True)
class _Seg:
    """A resolved segment: a line from `a` to `b`, or (with a `centre`)
    the arc from `a` to `b` of `radius` about `centre`, turning `ccw`
    (counterclockwise) or not through `sweep` radians, in (0, 2pi), or
    (with `points`) the spline from `a` through `points` to `b`, leaving
    along `t0` and arriving along `t1` when given.
    `name` is how messages call it (`segment foot`, `fillet[0]`)."""

    key: object
    name: str
    source: str | None
    a: Point
    b: Point
    centre: Point | None = None
    radius: float = 0.0
    ccw: bool = True
    sweep: float = 0.0
    # a spline (G1 Task 1): the points it passes through, `a` first and `b` last, and its end tangents (None: free)
    points: tuple[Point, ...] | None = None
    t0: Point | None = None
    t1: Point | None = None

    @property
    def is_arc(self) -> bool:
        return self.centre is not None

    @property
    def is_spline(self) -> bool:
        return self.points is not None

    @property
    def label(self) -> str:
        """The name without its noun: `foot`, `3`, `fillet[0]`."""
        return self.name.removeprefix("segment ")

    def travel(self, p: Point) -> float:
        """The angle (radians, [0, 2pi)) an arc turns from `a` to reach `p`."""
        d = _angle(p, self.centre) - _angle(self.a, self.centre)
        return (d if self.ccw else -d) % TAU

    def tangent(self, p: Point) -> Point:
        """The unit direction of travel at `p` (on the segment; a spline is
        only asked at its ends: its end tangent, else its end chord's)."""
        if self.is_spline:
            if math.dist(p, self.a) <= math.dist(p, self.b):
                return self.t0 or _unit(_sub(self.points[1], self.points[0]))
            return self.t1 or _unit(_sub(self.points[-1], self.points[-2]))
        if not self.is_arc:
            return _unit(_sub(self.b, self.a))
        r = _unit(_sub(p, self.centre))
        return _left(r) if self.ccw else _mul(_left(r), -1)

    @property
    def length(self) -> float:
        if self.is_spline:  # its polyline's
            return sum(math.dist(p, q) for p, q in zip(self.points, self.points[1:]))
        return self.radius * self.sweep if self.is_arc else math.dist(self.a, self.b)

    def on_arc(self, p: Point, eps: float) -> bool:
        """Whether `p` (on the arc's circle) lies within the arc's sweep."""
        t = self.travel(p)
        slack = eps / self.radius
        return t <= self.sweep + slack or t >= TAU - slack

    def mid(self) -> Point:
        if not self.is_arc:
            return _mul(_add(self.a, self.b), 0.5)
        half = self.sweep / 2 if self.ccw else -self.sweep / 2
        start = _angle(self.a, self.centre)
        return (self.centre[0] + self.radius * math.cos(start + half),
                self.centre[1] + self.radius * math.sin(start + half))

    def reversed(self) -> "_Seg":
        if self.is_spline:
            return dataclasses.replace(self, a=self.b, b=self.a, points=self.points[::-1],
                                       t0=_neg(self.t1), t1=_neg(self.t0))
        return dataclasses.replace(self, a=self.b, b=self.a, ccw=not self.ccw)

    def mirrored(self, axis: int, key, name: str) -> "_Seg":
        """Its mirror image across the line where coordinate `axis` is 0,
        traced backwards (the mirror half runs the other way): an arc keeps
        its turning sense (mirroring flips it, reversing flips it back); a
        spline's points are mirrored and reversed, and its end tangents
        swapped, mirrored and turned round."""
        def m(p):
            return (-p[0], p[1]) if axis == 0 else (p[0], -p[1])

        if self.is_spline:
            return dataclasses.replace(
                self, key=key, name=name, a=m(self.b), b=m(self.a), points=tuple(m(p) for p in reversed(self.points)),
                t0=_neg(None if self.t1 is None else m(self.t1)), t1=_neg(None if self.t0 is None else m(self.t0)))
        return dataclasses.replace(
            self, key=key, name=name, a=m(self.b), b=m(self.a), centre=None if self.centre is None else m(self.centre),
        )

    def with_ends(self, a: Point, b: Point) -> "_Seg":
        """The same line or circle, from `a` to `b` (both on it); a spline
        with its first and last points replaced."""
        if self.is_spline:
            return dataclasses.replace(self, a=a, b=b, points=(a, *self.points[1:-1], b))
        if not self.is_arc:
            return dataclasses.replace(self, a=a, b=b)
        moved = dataclasses.replace(self, a=a, b=b)
        return dataclasses.replace(moved, sweep=moved.travel(b) or TAU)

    def entry(self) -> tuple:
        """The stored form (`dims["segments"]`)."""
        if self.is_spline:
            return (self.key, "spline", self.points, self.t0, self.t1)
        if not self.is_arc:
            return (self.key, "line", (self.a, self.b))
        return (self.key, "arc", (self.a, self.mid(), self.b), self.centre, self.radius, self.ccw)


def _crosses_square(s: _Seg, i: int, tol: float, line: str) -> bool:
    """Whether a half profile's end segment `s` (with an end on the mirror
    line, where coordinate `i` is 0) meets its mirror image with no corner:
    a line square to the line, or an arc centred on it (which must turn
    less than half a circle, else it meets its image). Both within 1e-9
    of the segment's size, so float noise (`0.1 + 0.2`) still merges. A
    spline never merges: its end always makes a seam with its image."""
    if s.is_spline:
        return False
    if not s.is_arc:
        return abs(s.b[1 - i] - s.a[1 - i]) <= _SEAM * s.length
    if abs(s.centre[i]) > _SEAM * max(s.radius, s.length):
        return False
    if s.sweep >= math.pi - 1e-9 and not (abs(s.a[i]) <= tol and abs(s.b[i]) <= tol):
        raise InvalidSketchError(
            f"path {s.name} turns half a circle or more about a centre on the mirror line {line}, "
            "so it meets its mirror image", source=s.source)
    return True


def _joined(before: _Seg, after: _Seg, key_from: _Seg | None = None) -> _Seg:
    """`before` and `after` (its continuation on the same line or circle)
    as one segment, keyed as `key_from` (default: `before`)."""
    owner = key_from or before
    seg = dataclasses.replace(owner, a=before.a, b=after.b)
    if seg.is_arc:
        seg = dataclasses.replace(seg, sweep=before.sweep + after.sweep)
    return seg


def _arc(key, name: str, source: str | None, a: Point, b: Point, centre: Point, ccw: bool) -> _Seg:
    seg = _Seg(key, name, source, a, b, centre, math.dist(a, centre), ccw)
    return dataclasses.replace(seg, sweep=seg.travel(b))


@dataclass(frozen=True)
class _Fillet:
    """A fillet asked for at the corner after outline segment `corner`."""

    name: str
    key: object
    radius: float
    corner: int
    source: str | None


@dataclass(frozen=True)
class SketchPath:
    """The path builder `Sketch.path(start=...)` returns: a value; each
    step returns a new one, and `close()` or `mirror()` the `Sketch`."""

    start: Point
    segs: tuple[_Seg, ...] = ()
    fillets: tuple[_Fillet, ...] = ()
    source: str | None = None

    # --- steps ---------------------------------------------------------------------------------------

    def line_to(self, p, *, key: str | None = None) -> "SketchPath":
        """A straight segment from the current point to `p` (u, v)."""
        source = caller_source()
        key, name = self._key(key, source)
        a, b = self._current, self._point(p, "line_to", name, source)
        self._nonzero(a, b, name, source)
        return self._with(_Seg(key, name, source, a, b))

    def arc_to(self, p, *, radius=None, through=None, center=None, centre=None, ccw: bool | None = None,
               key: str | None = None) -> "SketchPath":
        """An arc from the current point to `p`: of `radius`, the minor arc
        (at most a half turn) turning counterclockwise about n, or
        clockwise with `ccw=False`; or the arc `through` a point; or the arc
        about `center` (`centre=` is the same argument), of the radius from
        the current point to it, turning counterclockwise (`ccw=False`:
        clockwise) through any sweep short of a full turn: counterclockwise
        is the default, so an arc you mean clockwise about the centre (an
        inside curve) comes out the long way round unless you pass
        `ccw=False`. With `center=`,
        `p` only needs to lie on that circle: the arc ends where the circle
        meets the ray from the centre through `p`, which may move `p` by at
        most 0.01mm; further is `invalid-sketch`."""
        source = caller_source()
        key, name = self._key(key, source)
        given = [x is not None for x in (radius, through, center, centre)]
        if sum(given) != 1:
            both = " (centre= is center= spelled another way: give one of them)" if given[2] and given[3] else ""
            raise _args(f"path {name}: arc_to takes radius=, through= or center=, exactly one{both}", source)
        if through is not None and ccw is not None:
            raise _args(f"path {name}: arc_to through= fixes which way the arc turns; ccw= is only for radius= and "
                        "center=", source)
        if ccw is not None and not isinstance(ccw, bool):
            raise _args(f"path {name}: arc_to ccw= must be True or False, got {value_text(ccw)}", source)
        a, b = self._current, self._point(p, "arc_to", name, source)
        if center is not None or centre is not None:
            word = "center" if center is not None else "centre"
            c = self._point(center if center is not None else centre, f"arc_to {word}=", name, source, word)
            return self._with(self._about(key, name, source, a, b, c, ccw is not False))
        if through is not None:
            m = self._point(through, "arc_to through=", name, source, "through")
            self._nonzero(a, b, name, source)
            return self._with(self._three_point(key, name, source, a, m, b))
        r = to_mm(radius, f"Sketch.path {name} radius", source)
        self._nonzero(a, b, name, source)
        if not r > 0:
            raise InvalidSketchError(f"path {name}: arc radius {_mm(r)} must be > 0", source=source)
        chord = math.dist(a, b)
        if 2 * r < chord - self._eps(a, b):
            raise InvalidSketchError(
                f"path {name}: arc radius {_mm(r)} is too small for its {_mm(chord)} chord (at least {_mm(chord / 2)})",
                source=source,
            )
        h = math.sqrt(max(r * r - chord * chord / 4, 0.0))
        side = _left(_unit(_sub(b, a)))
        turn = ccw is not False
        centre = _add(_mul(_add(a, b), 0.5), _mul(side, h if turn else -h))
        seg = _arc(key, name, source, a, b, centre, turn)
        return self._with(dataclasses.replace(seg, radius=r))

    def tangent_arc_to(self, p, *, key: str | None = None) -> "SketchPath":
        """An arc from the current point to `p`, tangent there to the
        segment before it."""
        source = caller_source()
        key, name = self._key(key, source)
        a, b = self._current, self._point(p, "tangent_arc_to", name, source)
        if not self.segs:
            raise InvalidSketchError(f"path {name}: tangent_arc_to needs a segment before it to be tangent to",
                                     source=source)
        self._nonzero(a, b, name, source)
        before = self.segs[-1]
        if before.is_spline and before.t1 is None:
            raise InvalidSketchError(
                f"path {name}: tangent_arc_to after the spline {before.label} needs its end direction: give the "
                "spline end_tangent=(u, v)", source=source)
        t = before.tangent(a)
        n, w = _left(t), _sub(b, a)
        off = _dot(n, w)  # how far b lies off the tangent line
        if abs(off) <= self._eps(a, b):
            where = "straight ahead along" if _dot(t, w) > 0 else "straight behind"
            raise InvalidSketchError(
                f"path {name}: {_pt(b)} lies {where} {before.name}, so no arc is tangent there; use line_to",
                source=source,
            )
        s = _dot(w, w) / (2 * off)  # signed radius: the centre is s along the left normal
        return self._with(_arc(key, name, source, a, b, _add(a, _mul(n, s)), s > 0))

    def spline_through(self, points, *, start_tangent=None, end_tangent=None, key: str | None = None) -> "SketchPath":
        """A B-spline from the current point through `points` [(u, v), ...]
        (at least 2), ending at the last, which becomes the current point.
        `start_tangent`/`end_tangent`: optional (u, v) directions (plain
        numbers, normalised); without them the kernel's interpolation
        (`GeomAPI_Interpolate`) sets the ends. A fillet next to a spline is
        refused; so is a tangent arc after one with no `end_tangent`."""
        source = caller_source()
        key, name = self._key(key, source)
        if not isinstance(points, (list, tuple)):
            raise _args(f"path {name}: spline_through needs a list of points [(u, v), ...], got {value_text(points)}",
                        source)
        if len(points) < 2:
            raise InvalidSketchError(
                f"path {name}: spline_through needs at least 2 points after the current one, got {len(points)}; "
                "a spline to one point is a line: use line_to", source=source)
        pts = [self._current]
        for i, p in enumerate(points):
            q = self._point(p, "spline_through", name, source, f"point {i}")
            if not all(math.isfinite(c) for c in q):
                raise InvalidSketchError(f"path {name}: spline point {i} is not a finite number: {value_text(p)}",
                                         source=source)
            if math.dist(pts[-1], q) <= max(self._eps(pts[-1], q), SPLINE_GAP):
                before = "the current point" if i == 0 else f"point {i - 1}"
                near = "" if math.dist(pts[-1], q) <= self._eps(pts[-1], q) else f" (closer than {SPLINE_GAP:g}mm)"
                raise InvalidSketchError(f"path {name}: spline point {i} {_pt(q)} repeats {before}{near}; drop it",
                                         source=source)
            pts.append(q)
        t0 = _direction(start_tangent, "start_tangent", name, source)
        t1 = _direction(end_tangent, "end_tangent", name, source)
        _own_crossing(pts, name, source)
        return self._with(_Seg(key, name, source, pts[0], pts[-1], points=tuple(pts), t0=t0, t1=t1))

    def fillet(self, r, *, key: str | None = None) -> "SketchPath":
        """Round the corner at the current point with an arc of radius `r`
        tangent to the segment before and the one after."""
        source = caller_source()
        name = f"fillet[{len(self.fillets)}]"
        if key is not None:
            self._check_key(key, name, source)
        radius = to_mm(r, f"Sketch.path {name} r", source)
        if not radius > 0:
            raise InvalidSketchError(f"path {name}: radius {_mm(radius)} must be > 0", source=source)
        if not self.segs:
            raise InvalidSketchError(
                f"path {name}: a fillet rounds the corner after a segment; the path has none yet", source=source)
        corner = len(self.segs) - 1
        for other in self.fillets:
            if other.corner == corner:
                raise InvalidSketchError(
                    f"path {name}: the corner after {self.segs[-1].name} already has {other.name}", source=source)
        return dataclasses.replace(
            self, fillets=(*self.fillets, _Fillet(name, name if key is None else key, radius, corner, source)))

    # --- endings ---------------------------------------------------------------------------------------

    def close(self, *, key: str | None = None, fillet=None) -> Sketch:
        """End the outline: a line from the current point back to the start
        (keyed `key`), unless the path is already there. `fillet=r` rounds
        the corner at the start (the next `fillet[i]`)."""
        source = caller_source()
        if not self.segs:
            raise InvalidSketchError(
                "path has no segments: draw them with line_to, arc_to or tangent_arc_to before close()", source=source)
        segs = list(self.segs)
        end = self._current
        if math.dist(end, self.start) <= self._eps(end, self.start):
            if key is not None:
                raise _args(f"path close(key={value_text(key)}): the path already ends at its start, so close() "
                            "adds no line to key", source)
            segs[-1] = segs[-1].with_ends(segs[-1].a, self.start)
        else:
            key, name = self._key(key, source)
            segs.append(_Seg(key, name, source, end, self.start))
        fillets = list(self.fillets)
        if fillet is not None:
            name = f"fillet[{len(fillets)}]"
            radius = to_mm(fillet, f"Sketch.path close {name} r", source)
            if not radius > 0:
                raise InvalidSketchError(f"path {name}: radius {_mm(radius)} must be > 0", source=source)
            corner = len(segs) - 1  # between the last segment and segment 0
            for other in fillets:
                if other.corner == corner:
                    raise InvalidSketchError(f"path {name}: the corner at the start already has {other.name}",
                                             source=source)
            fillets.append(_Fillet(name, name, radius, corner, source))
        return _finish(segs, fillets, source)

    def mirror(self, axis: str = "v") -> Sketch:
        """End a half profile drawn from and back to the mirror line (the
        v axis, u = 0, for `"v"`; the u axis, v = 0, for `"u"`) by adding
        its mirror image across it. Mirrored segments and fillets are keyed
        `mirror[<key>]`; a fillet at the last point, on the line, rounds
        the corner across it and is not copied."""
        source = caller_source()
        if axis not in ("u", "v"):
            raise _args(f'path mirror axis must be "u" or "v", got {value_text(axis)}', source)
        if not self.segs:
            raise InvalidSketchError(
                "path has no segments: draw them with line_to, arc_to or tangent_arc_to before mirror()",
                source=source)
        i = 0 if axis == "v" else 1
        line = f"{'u' if i == 0 else 'v'} = 0"
        head = f'path is not closed by mirror("{axis}")'
        tol = 1e-9 * max(1.0, *(abs(c) for s in self.segs for p in (s.a, s.b) for c in p))
        if abs(self.start[i]) > tol:
            raise InvalidSketchError(f"{head}: it starts at {_pt(self.start)}, off the mirror line {line}",
                                     source=self.source)
        last = self.segs[-1]
        if abs(last.b[i]) > tol:
            raise InvalidSketchError(f"{head}: {last.name} ends at {_pt(last.b)}, off the mirror line {line}",
                                     source=last.source)
        for s in self.segs:
            if not s.is_arc and not s.is_spline and abs(s.a[i]) <= tol and abs(s.b[i]) <= tol:
                raise InvalidSketchError(
                    f'path {s.name} lies on the mirror line {line}, where mirror("{axis}") would fold it back onto '
                    "itself", source=s.source)

        def snap(p):  # exactly on the line, so the mirror image meets it exactly
            return (0.0, p[1]) if i == 0 else (p[0], 0.0)

        half = list(self.segs)
        half[0] = half[0].with_ends(snap(half[0].a), half[0].b)
        half[-1] = half[-1].with_ends(half[-1].a, snap(half[-1].b))
        m = len(half)
        copies = [s.mirrored(i, f"mirror[{s.key}]", f"segment mirror[{s.key}]") for s in reversed(half)]
        fillets = list(self.fillets)
        for f in self.fillets:
            if f.corner < m - 1:
                # the corner after half segment k (before k+1) mirrors to the one after mirror[k+1] (before mirror[k])
                fillets.append(dataclasses.replace(
                    f, name=f"mirror[{f.name}]", key=f"mirror[{f.key}]", corner=2 * m - 2 - f.corner))
        # (M2 decision, 2026-09-30) a segment meeting its image without a corner, a line square to the mirror
        # line or an arc centred on it, is one segment with one key: a later fuse would merge the two faces
        first, last = _crosses_square(half[0], i, tol, line), _crosses_square(half[-1], i, tol, line)
        if m == 1 and first:
            raise InvalidSketchError(f"path {half[0].name} and its mirror image make a whole circle: use Sketch.circle",
                                     source=half[0].source)
        full = half + copies
        where = list(range(2 * m))  # old position -> the position of the segment it becomes part of
        if last:
            full[m - 1] = _joined(half[-1], copies[0])
            where[m] = m - 1
        if first:
            full[0] = _joined(copies[-1], half[0], key_from=half[0])
            where[2 * m - 1] = 0
        kept = [p for p in range(2 * m) if where[p] == p]
        new = {p: kept.index(where[p]) for p in range(2 * m)}
        placed = []
        for f in fillets:
            if last and f.corner == m - 1:
                raise InvalidSketchError(
                    f"path {f.name}: {half[-1].name} meets its mirror image "
                    f"{'in a smooth arc' if half[-1].is_arc else 'in a straight line'} across the mirror line; "
                    "there is no corner to round", source=f.source)
            placed.append(dataclasses.replace(f, corner=new[f.corner]))
        return _finish([full[p] for p in kept], placed, source)

    def on(self, *args, **kwargs):
        """Not for an open path: close it first (`.close().on(...)`)."""
        raise self.not_closed(caller_source())

    def at(self, *args, **kwargs):
        """Not for an open path: close it first (`.close().at(...)`)."""
        raise self.not_closed(caller_source())

    def at_each(self, *args, **kwargs):
        """Not for an open path: close it first (`.close().at_each(...)`)."""
        raise self.not_closed(caller_source())

    def not_closed(self, source: str | None) -> InvalidSketchError:
        """The error for this builder used as a sketch: its outline is open."""
        if not self.segs:
            return InvalidSketchError("path has no segments and is not closed: end it with .close()", source=source)
        last = self.segs[-1]
        return InvalidSketchError(
            f"path is not closed: {last.name} ends at {_pt(last.b)}, not at its start {_pt(self.start)}; "
            'end it with .close() or .mirror("u" | "v")', source=source,
        )

    # --- helpers ---------------------------------------------------------------------------------------

    @property
    def _current(self) -> Point:
        return self.segs[-1].b if self.segs else self.start

    def _with(self, seg: _Seg) -> "SketchPath":
        return dataclasses.replace(self, segs=(*self.segs, seg))

    @staticmethod
    def _eps(*points: Point) -> float:
        return 1e-9 * max(1.0, *(abs(c) for p in points for c in p))

    def _used_keys(self) -> dict:
        """{key: name} of every key the author gave so far."""
        used = {s.key: f"segment {i}" for i, s in enumerate(self.segs) if isinstance(s.key, str)}
        used.update({f.key: f.name for f in self.fillets})
        return used

    def _check_key(self, key, name: str, source: str | None) -> None:
        if not isinstance(key, str) or not _KEY.fullmatch(key):
            raise _args(
                f"path {name}: key must be a name (letters, digits, _, + or -, not starting with a digit), "
                f"got {value_text(key)}", source)
        owner = self._used_keys().get(key)
        if owner is not None:
            raise InvalidSketchError(f"path {name}: key {key} is already {owner}'s", source=source)

    def _key(self, key, source: str | None) -> tuple[object, str]:
        """`(key, name)` of the next segment: the key given, checked, or its index."""
        index = len(self.segs)
        if key is None:
            return index, f"segment {index}"
        self._check_key(key, f"segment {index}", source)
        return key, f"segment {key}"

    def _point(self, p, method: str, name: str, source: str | None, what: str | None = None) -> Point:
        """`p` in mm; `what` names the argument it came from (`center`,
        `through`) in a unit mismatch, which otherwise names the segment's end."""
        if not isinstance(p, (tuple, list)) or len(p) != 2:
            raise _args(f"path {name}: {method} needs a point (u, v) of lengths, got {value_text(p)}", source)
        label = f"Sketch.path {name}" + (f" {what}" if what else "")
        return (to_mm(p[0], f"{label} u", source), to_mm(p[1], f"{label} v", source))

    def _nonzero(self, a: Point, b: Point, name: str, source: str | None) -> None:
        if math.dist(a, b) <= self._eps(a, b):
            raise InvalidSketchError(f"path {name} has zero length: it ends where it starts, at {_pt(a)}",
                                     source=source)

    def _about(self, key, name: str, source: str | None, a: Point, p: Point, c: Point, ccw: bool) -> _Seg:
        """The arc about `c` from `a` to `p` projected onto its circle
        (`arc_to(p, center=c)`)."""
        r = math.dist(a, c)
        if r <= self._eps(a, c):
            raise InvalidSketchError(
                f"path {name}: arc_to center {_pair(c)} is the current point, so the arc has zero radius",
                source=source)
        d = math.dist(p, c)
        if d == 0 or abs(d - r) > _ARC_TOL:
            meant = "" if d == 0 else f"; did you mean {_pair(_add(c, _mul(_sub(p, c), r / d)))}?"
            raise InvalidSketchError(
                f"path {name}: arc_to end {_pair(p)} is {_mm(d)} from the center {_pair(c)}; radius {_mm(r)}"
                f"{meant} (an arc about a center keeps one radius; the end may be off the circle by at most "
                f"0.01mm)", source=source)
        b = p if d == r else _add(c, _mul(_sub(p, c), r / d))
        if math.dist(a, b) <= self._eps(a, b):
            raise InvalidSketchError(
                f"path {name}: arc_to end {_pair(p)} is on its start, so the arc about {_pair(c)} is a full circle: "
                "use Sketch.circle", source=source)
        seg = _Seg(key, name, source, a, b, c, r, ccw)
        return dataclasses.replace(seg, sweep=seg.travel(b))

    def _three_point(self, key, name: str, source: str | None, a: Point, m: Point, b: Point) -> _Seg:
        chord = _sub(b, a)
        if abs(_cross(chord, _sub(m, a))) / math.hypot(*chord) <= self._eps(a, m, b):
            raise InvalidSketchError(f"path {name}: its through point {_pt(m)} is in line with its ends; use line_to",
                                     source=source)
        centre = _circumcentre(a, m, b)
        return _arc(key, name, source, a, b, centre, _cross(_sub(m, a), _sub(b, m)) > 0)


# mm: consecutive spline points closer than this are a repeat (the kernel's interpolation, at 1e-7mm, would fail)
SPLINE_GAP = 1e-6
_ARC_TOL = 0.01  # mm: an `arc_to(center=)` end this near its circle is projected onto it (8um was the friction-10 case)


def _circumcentre(a: Point, m: Point, b: Point) -> Point:
    ax, ay = a
    bx, by = m[0] - ax, m[1] - ay
    cx, cy = b[0] - ax, b[1] - ay
    d = 2 * (bx * cy - by * cx)
    ux = (cy * (bx * bx + by * by) - by * (cx * cx + cy * cy)) / d
    uy = (bx * (cx * cx + cy * cy) - cx * (bx * bx + by * by)) / d
    return (ax + ux, ay + uy)


def _direction(value, what: str, name: str, source: str | None) -> Point | None:
    """A spline's end tangent `value`, a direction (u, v) of plain numbers,
    as a unit pair; None for None."""
    if value is None:
        return None
    if not (isinstance(value, (tuple, list)) and len(value) == 2
            and all(isinstance(c, (int, float)) and not isinstance(c, bool) for c in value)):
        raise _args(f"path {name}: {what} is a direction (u, v) of plain numbers, like (1, 0), got "
                    f"{value_text(value)}", source)
    d = (float(value[0]), float(value[1]))
    n = math.hypot(*d)
    if not (math.isfinite(n) and n > 0):
        raise InvalidSketchError(f"path {name}: {what} ({value[0]:g}, {value[1]:g}) has no direction", source=source)
    return (d[0] / n, d[1] / n)


def _own_crossing(pts: list[Point], name: str, source: str | None) -> None:
    """`invalid-sketch` when a spline's polyline (the current point, then
    its points) crosses itself: two pieces that are not neighbours meet, or
    two neighbours fold straight back along each other. The message names
    the stretch of points the loop lies between. A spline ending on its
    own start (closing on itself) is refused by name first."""
    eps = 1e-9 * max(1.0, *(abs(c) for p in pts for c in p))
    if math.dist(pts[0], pts[-1]) <= max(eps, SPLINE_GAP):
        raise InvalidSketchError(
            f"path {name} ends on its own start {_pt(pts[0])}: a spline that closes on itself is not supported: end "
            "it short and close() with a line, or split it in two", source=source)

    def where(i: int) -> str:  # piece i runs from pts[i] (point i-1; pts[0] is the current point) to pts[i + 1]
        return "the current point" if i == 0 else f"point {i - 1}"

    for j in range(1, len(pts) - 1):
        for i in range(j):
            a, b, c, d = pts[i], pts[i + 1], pts[j], pts[j + 1]
            if j == i + 1:  # neighbours, sharing b == c: they meet elsewhere only by folding straight back
                u, v = _sub(a, b), _sub(d, b)
                meets = abs(_cross(_unit(u), _unit(v))) <= _PARALLEL and _dot(u, v) > 0
            else:
                meets = _segments_meet(a, b, c, d, eps, eps * eps)
            if meets:
                raise InvalidSketchError(
                    f"path {name} crosses itself between {where(i)} and point {j}: a spline through its points in "
                    "this order loops; reorder or move them", source=source)


def path(start=None) -> SketchPath:
    """`Sketch.path(start=(u, v))`: a new path builder at `start`."""
    source = caller_source()
    if start is None:
        return SketchPath((0.0, 0.0), source=source)
    if not isinstance(start, (tuple, list)) or len(start) != 2:
        raise _args(f"Sketch.path start must be a point (u, v) of lengths, got {value_text(start)}", source)
    return SketchPath((to_mm(start[0], "Sketch.path start u", source), to_mm(start[1], "Sketch.path start v", source)),
                      source=source)


# --- finishing: fillets, checks, orientation ------------------------------------------------------------


def _offset_hits(a: _Seg, b: _Seg, side: float, r: float, eps: float) -> list[Point]:
    """Centres of circles of radius `r` tangent to both `a`'s and `b`'s
    curves on their `side` (+1 left of travel, -1 right): where the
    curves offset by `r` toward that side meet."""
    def offset(s: _Seg):
        if not s.is_arc:
            n = _left(_unit(_sub(s.b, s.a)))
            return ("line", _add(s.a, _mul(n, side * r)), _unit(_sub(s.b, s.a)))
        # an arc's left is toward its centre when it turns ccw
        radius = s.radius - side * (1 if s.ccw else -1) * r
        return ("circle", s.centre, radius)

    oa, ob = offset(a), offset(b)
    if (oa[0] == "circle" and oa[2] <= eps) or (ob[0] == "circle" and ob[2] <= eps):
        return []
    if oa[0] == "line" and ob[0] == "line":
        p, d, q, e = oa[1], oa[2], ob[1], ob[2]
        den = _cross(d, e)
        if abs(den) <= _PARALLEL:
            return []
        t = _cross(_sub(q, p), e) / den
        return [_add(p, _mul(d, t))]
    if oa[0] == "line" or ob[0] == "line":
        line, circle = (oa, ob) if oa[0] == "line" else (ob, oa)
        return _line_circle(line[1], line[2], circle[1], circle[2], eps)
    return _circle_circle(oa[1], oa[2], ob[1], ob[2], eps)


def _line_circle(p: Point, d: Point, c: Point, r: float, eps: float) -> list[Point]:
    """Points where the line p + t d (d a unit vector) meets the circle."""
    f = _sub(p, c)
    bb = _dot(f, d)
    disc = bb * bb - (_dot(f, f) - r * r)
    if disc < -eps * max(r, 1.0):
        return []
    root = math.sqrt(max(disc, 0.0))
    return [_add(p, _mul(d, -bb - root)), _add(p, _mul(d, -bb + root))]


def _circle_circle(c1: Point, r1: float, c2: Point, r2: float, eps: float) -> list[Point]:
    d = math.dist(c1, c2)
    if d <= eps or d > r1 + r2 + eps or d < abs(r1 - r2) - eps:
        return []
    a = (r1 * r1 - r2 * r2 + d * d) / (2 * d)
    h = math.sqrt(max(r1 * r1 - a * a, 0.0))
    e = _unit(_sub(c2, c1))
    base = _add(c1, _mul(e, a))
    return [_add(base, _mul(_left(e), h)), _add(base, _mul(_left(e), -h))]


def _foot(s: _Seg, centre: Point) -> Point:
    """Where a circle centred `centre`, tangent to `s`'s curve, touches it."""
    if not s.is_arc:
        d = _unit(_sub(s.b, s.a))
        return _add(s.a, _mul(d, _dot(_sub(centre, s.a), d)))
    return _add(s.centre, _mul(_unit(_sub(centre, s.centre)), s.radius))


def _before_end(s: _Seg, p: Point, eps: float) -> float:
    """How far along `s` (mm) `p` lies before its end (negative: past it)."""
    if not s.is_arc:
        return _dot(_sub(s.b, p), _unit(_sub(s.b, s.a)))
    turn = (s.travel(s.b) - s.travel(p)) % TAU
    return 0.0 if turn > TAU - eps / s.radius else turn * s.radius


def _after_start(s: _Seg, p: Point, eps: float) -> float:
    """How far along `s` (mm) `p` lies after its start (negative: before it)."""
    if not s.is_arc:
        return _dot(_sub(p, s.a), _unit(_sub(s.b, s.a)))
    turn = s.travel(p)
    return 0.0 if turn > TAU - eps / s.radius else turn * s.radius


def _fold(a: _Seg, b: _Seg) -> InvalidSketchError:
    return InvalidSketchError(f"path {b.name} folds back along {a.name}", source=b.source)


def _round(f: _Fillet, a: _Seg, b: _Seg, eps: float) -> tuple[_Seg, float, float]:
    """The fillet `f` between `a` (ending at the corner) and `b` (starting
    there): its arc, and how much of `a` and of `b` it takes (mm)."""
    for s in (a, b):
        if s.is_spline:
            raise InvalidSketchError(
                f"path {f.name}: segment {s.label} is a spline; a fillet rounds only lines and arcs: draw the round "
                "with arc_to(..., center=), or end the spline where the round starts", source=f.source)
    ta, tb = a.tangent(a.b), b.tangent(b.a)
    turn = _cross(ta, tb)
    if abs(turn) <= _PARALLEL:
        if _dot(ta, tb) > 0:
            raise InvalidSketchError(
                f"path {f.name}: segments {a.label} and {b.label} meet smoothly (tangent); there is no corner to round",
                source=f.source)
        raise _fold(a, b)
    side = 1.0 if turn > 0 else -1.0
    best = None
    for centre in _offset_hits(a, b, side, f.radius, eps):
        p, q = _foot(a, centre), _foot(b, centre)
        need_a, need_b = _before_end(a, p, eps), _after_start(b, q, eps)
        if need_a < -eps or need_b < -eps:
            continue
        arc = _arc(f.key, f.name, f.source, p, q, centre, side > 0)
        arc = dataclasses.replace(arc, radius=f.radius)
        if not arc.sweep < math.pi + 1e-9:
            continue
        if best is None or need_a + need_b < best[1] + best[2]:
            best = (arc, max(need_a, 0.0), max(need_b, 0.0))
    if best is None:
        raise InvalidSketchError(
            f"path {f.name}: radius {_mm(f.radius)} does not fit between segments {a.label} and {b.label}",
            source=f.source)
    return best


def _finish(outline: list[_Seg], fillets: list[_Fillet], source: str | None) -> Sketch:
    """The `Sketch` of a closed outline: fillets applied, every segment
    checked, stored counterclockwise."""
    n = len(outline)
    scale = max(1.0, *(abs(c) for s in outline for p in (s.points or (s.a, s.b)) for c in p))
    eps = 1e-9 * scale
    at_corner = {f.corner % n: f for f in fillets}
    rounded: dict[int, tuple[_Fillet, _Seg, float, float]] = {}
    for corner, f in sorted(at_corner.items()):
        arc, need_a, need_b = _round(f, outline[corner], outline[(corner + 1) % n], eps)
        rounded[corner] = (f, arc, need_a, need_b)
    trimmed = []
    for i, s in enumerate(outline):
        head, tail = rounded.get((i - 1) % n), rounded.get(i)
        use_start = head[3] if head else 0.0
        use_end = tail[2] if tail else 0.0
        length = s.length
        for fillet, use in ((head, use_start), (tail, use_end)):
            if fillet and use >= length - eps:
                raise InvalidSketchError(
                    f"path {fillet[0].name}: radius {_mm(fillet[0].radius)} is too large for {s.name}: "
                    f"it needs {_mm(use)} of it, which is {_mm(length)} long", source=fillet[0].source)
        if head and tail and use_start + use_end >= length - eps:
            raise InvalidSketchError(
                f"path {head[0].name} and {tail[0].name} overlap on {s.name}: they need {_mm(use_start)} and "
                f"{_mm(use_end)} of it, which is {_mm(length)} long", source=tail[0].source)
        trimmed.append(s.with_ends(head[1].b if head else s.a, tail[1].a if tail else s.b))
    final = []
    for i, s in enumerate(trimmed):
        final.append(s)
        if i in rounded:
            final.append(rounded[i][1])
    _check_simple(final, eps)
    keys = tuple(s.key for s in final)
    area = sum(_area_term(s) for s in final)
    stored = final if area > 0 else [s.reversed() for s in reversed(final)]
    dims = {"segments": tuple(s.entry() for s in stored), "fillets": tuple(r[1].key for r in rounded.values())}
    return Sketch("path", dims, keys, source=source)


def _area_term(s: _Seg) -> float:
    """`s`'s share of the outline's signed area (the shoelace term of its
    chord, plus an arc's segment of circle; a spline's polyline's terms)."""
    if s.is_spline:
        return sum(_cross(p, q) / 2 for p, q in zip(s.points, s.points[1:]))
    if s.is_arc:
        return _cross(s.a, s.b) / 2 + (1 if s.ccw else -1) * s.radius ** 2 / 2 * (s.sweep - math.sin(s.sweep))
    return _cross(s.a, s.b) / 2


# --- simple: no segment folds back or meets another -----------------------------------------------------


def _hits(s: _Seg, t: _Seg, eps: float) -> list[Point]:
    """Points where two segments (a line or arc each) meet, not both lines."""
    if s.is_arc and t.is_arc:
        pts = _circle_circle(s.centre, s.radius, t.centre, t.radius, eps)
    else:
        line, arc = (s, t) if not s.is_arc else (t, s)
        d = _unit(_sub(line.b, line.a))
        pts = [p for p in _line_circle(line.a, d, arc.centre, arc.radius, eps)
               if -eps <= _dot(_sub(p, line.a), d) <= math.dist(line.a, line.b) + eps]
    return [p for p in pts if all(not x.is_arc or x.on_arc(p, eps) for x in (s, t))]


def _same_circle(s: _Seg, t: _Seg, eps: float) -> bool:
    return (s.is_arc and t.is_arc and math.dist(s.centre, t.centre) <= eps
            and abs(s.radius - t.radius) <= eps)


def _meet(s: _Seg, t: _Seg, shared: list[Point], eps: float) -> bool:
    """Whether `s` and `t` share a point other than their `shared`
    vertices (adjacent segments), or any point at all (others)."""
    if not s.is_arc and not t.is_arc:
        if shared:
            return False  # two lines through a common vertex meet only there (a fold is caught before)
        return _segments_meet(s.a, s.b, t.a, t.b, eps, eps * eps)
    if _same_circle(s, t, eps):
        if shared:
            return s.sweep + t.sweep > TAU + 1e-9
        return any(x.on_arc(p, eps) for x, y in ((s, t), (t, s)) for p in (y.a, y.b))
    near = 1e3 * eps  # a crossing this close to a shared vertex is that vertex, found twice by rounding
    return any(all(math.dist(p, v) > near for v in shared) for p in _hits(s, t, eps))


def _pieces(s: _Seg) -> list[_Seg]:
    """A spline as the lines of its polyline; any other segment as itself."""
    if not s.is_spline:
        return [s]
    return [_Seg(s.key, s.name, s.source, p, q) for p, q in zip(s.points, s.points[1:])]


def _meet_any(s: _Seg, t: _Seg, shared: list[Point], eps: float) -> bool:
    """`_meet`, a spline taken as its polyline (the kernel's curve passes
    through the same points; a curve that strays across another segment
    between them is not caught here). Two lines of it through a shared
    vertex meet when one runs back along the other (for whole segments the
    corner check finds that first; a spline's end chord is not its end
    tangent, so it is checked here)."""
    if not (s.is_spline or t.is_spline):
        return _meet(s, t, shared, eps)
    for p in _pieces(s):
        for q in _pieces(t):
            here = [v for v in shared if v in (p.a, p.b) and v in (q.a, q.b)]
            if here and not p.is_arc and not q.is_arc and len(here) == 1:
                v = here[0]
                u, w = _sub(p.b if p.a == v else p.a, v), _sub(q.b if q.a == v else q.a, v)
                if abs(_cross(_unit(u), _unit(w))) <= _PARALLEL and _dot(u, w) > 0:
                    return True
            if _meet(p, q, here, eps):
                return True
    return False


def _box(s: _Seg, eps: float) -> tuple[float, float, float, float]:
    """`(u0, v0, u1, v1)` holding `s`, widened by `eps`: a line's ends, an
    arc's ends and the extremes of its circle it passes (`_arc_span`), a
    spline's points. (The arc's own box, not its whole circle's: a gear's
    root and tip arcs about its centre would otherwise each box the
    whole gear.)"""
    if s.is_arc:
        (u0, u1), (v0, v1) = (_arc_span(s.a, s.b, s.centre, s.radius, s.ccw, k) for k in (0, 1))
        return u0 - eps, v0 - eps, u1 + eps, v1 + eps
    pts = s.points or (s.a, s.b)
    us, vs = [p[0] for p in pts], [p[1] for p in pts]
    return min(us) - eps, min(vs) - eps, max(us) + eps, max(vs) + eps


def _check_simple(segs: list[_Seg], eps: float) -> None:
    """`invalid-sketch` naming the later segment of the first pair that
    folds back at a shared vertex or meets anywhere else. A pair that is
    not adjacent and whose boxes (`_box`) do not touch is skipped."""
    n = len(segs)
    boxes = [_box(s, eps) for s in segs]
    for j in range(1, n):
        for i in range(j):
            s, t = segs[i], segs[j]
            joins = []  # (the segment arriving, the one leaving, the vertex)
            if j == i + 1:
                joins.append((s, t, s.b))
            if i == 0 and j == n - 1:
                joins.append((t, s, t.b))
            if not joins:
                (a0, b0, a1, b1), (c0, d0, c1, d1) = boxes[i], boxes[j]
                if a1 < c0 or c1 < a0 or b1 < d0 or d1 < b0:
                    continue
            smooth = False
            for before, after, _ in joins:
                ta, tb = before.tangent(before.b), after.tangent(after.a)
                if abs(_cross(ta, tb)) <= _PARALLEL:
                    if _dot(ta, tb) < 0:
                        raise InvalidSketchError(f"path {t.name} folds back along {s.name}", source=t.source)
                    smooth = True
            if smooth and not _same_circle(s, t, eps) and len(joins) == 1 and not (s.is_spline or t.is_spline):
                continue  # tangent at their one shared vertex: two different lines or circles touch only there
            if _meet_any(s, t, [v for _, _, v in joins], eps):
                raise InvalidSketchError(f"path {t.name} meets {s.name}", source=t.source)
