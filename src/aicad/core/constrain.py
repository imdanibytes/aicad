"""An outline drawn by what must be true of it, not by where its corners are: points, lines and arcs, each near where
it should end up, and the relations and dimensions between them, solved (`Constrained`).

    k = Constrained()
    o, c = k.point(0*mm, 0*mm, fixed=True), k.point(70*mm, 0*mm)
    ...
    k.horizontal(o, c); k.distance(o, c, self.reach)
    big = k.arc(a, b, about=o, key="big"); k.radius(big, 30*mm)
    top = k.line(b, d, key="top"); k.tangent(top, big)
    self.body = Extrude(k.close(), 12*mm)
    self.eye = Holes(8*mm, at=[k.at(c)]).through(self.body.end)

It gives an ordinary path `Sketch`, so all that takes a sketch takes it. Every segment has a name, and a swept face is
named by it whatever the solution looks like: there is no "segment 3" for an edit to renumber.

What a solver can get wrong without saying so, this says:
- `sketch-free`: something can still move. It names the points and which way: a shape resting on a guess would change
  with the guess.
- `sketch-conflict`: the relations cannot all hold. It names the smallest set that cannot.
- `sketch-flipped`: the relations hold, but with a corner turned the other way than drawn (the mirror image that
  also meets every dimension). The solver follows the drawn shape from its own sizes to the asked ones, step by step,
  so this happens only when the drawn way round is impossible.

The guesses only choose among mirror images; no size comes from them. Residuals are lengths (mm); derivatives are by
complex step, so ranks are read from exact slopes."""
import cmath
import math
from dataclasses import dataclass, field

from aicad.core.graph import ModelError, bad_feature_args
from aicad.core.sketch import Sketch
from aicad.core.sketch_path import _cross, _dot
from aicad.core.units import mm, require, to_mm, value_text
from aicad.errors import caller_source

TOL = 1e-9  # mm: a relation holds
RANK = 1e-7  # a slope this small against the largest is none
STEPS = 12  # from the drawn sizes to the asked ones


@dataclass(frozen=True, eq=False)
class SketchPoint:
    n: int
    near: tuple[float, float]
    name: str


@dataclass(frozen=True, eq=False)
class SketchLine:
    a: SketchPoint
    b: SketchPoint
    key: str | None  # None: construction, no edge of the outline


@dataclass(frozen=True, eq=False)
class SketchArc:
    a: SketchPoint
    b: SketchPoint
    centre: SketchPoint
    ccw: bool
    key: str | None


@dataclass(frozen=True, eq=False)
class SketchRelation:
    """One thing that must hold: `residual(x, value)` is 0 when it does, `value` its dimension (None: it has none)."""

    text: str
    residual: object
    source: str | None
    value: float | None = None
    drawn: object = None  # x -> the dimension's value as drawn


@dataclass
class Constrained:
    """An outline by its relations (the module says how). Make points, then segments between them, then relations."""

    points: list = field(default_factory=list)
    segments: list = field(default_factory=list)
    relations: list = field(default_factory=list)
    _solved: object = None

    # --- what is drawn ---------------------------------------------------------------------------

    def point(self, u, v, name: str | None = None, *, fixed: bool = False) -> SketchPoint:
        """A point near (u, v); `fixed`: exactly there."""
        source = caller_source()
        near = (to_mm(u, "point u", source), to_mm(v, "point v", source))
        p = SketchPoint(len(self.points), near, name or f"p{len(self.points)}")
        self.points.append(p)
        if fixed:
            self._add(f"{p.name} fixed", lambda x, _: x[2 * p.n] - near[0], source)
            self._add(f"{p.name} fixed", lambda x, _: x[2 * p.n + 1] - near[1], source)
        return p

    def line(self, a: SketchPoint, b: SketchPoint, key: str | None = None) -> SketchLine:
        """A straight segment; with no `key`, a construction line: related to, never an edge."""
        s = SketchLine(a, b, key)
        self._segment(s)
        return s

    def arc(self, a: SketchPoint, b: SketchPoint, about: SketchPoint, key: str | None = None, *, ccw: bool = True) -> SketchArc:
        """The arc from `a` to `b` about `about`, counterclockwise unless `ccw=False`."""
        s = SketchArc(a, b, about, ccw, key)
        self._segment(s)
        self._add(f"{key or 'an arc'} is round", lambda x, _: _dist(x, a, about) - _dist(x, b, about), caller_source())
        return s

    def _segment(self, s) -> None:
        if s.key is not None:
            if any(o.key == s.key for o in self.segments):
                raise bad_feature_args(f"two segments are called {value_text(s.key)}: each names a face", caller_source())
            self.segments.append(s)

    # --- what must hold --------------------------------------------------------------------------

    def _add(self, text, residual, source, value=None, drawn=None) -> None:
        self._solved = None
        self.relations.append(SketchRelation(text, residual, source, value, drawn))

    def _dimension(self, text, measure, value: float, source) -> None:
        self._add(f"{text} = {value:g}", lambda x, want: measure(x) - want, source, value, measure)

    def distance(self, a: SketchPoint, b, d) -> None:
        """`d` from point `a` to point `b`, or to a line (square to it, on the side drawn)."""
        source = caller_source()
        want = to_mm(d, "distance", source)
        if isinstance(b, SketchLine):
            side = math.copysign(1.0, _off(self._near(), a, b).real)
            self._dimension(f"{a.name} to line {b.key or ''}", lambda x: side * _off(x, a, b), want, source)
        else:
            self._dimension(f"{a.name} to {b.name}", lambda x: _dist(x, a, b), want, source)

    def across(self, a: SketchPoint, b: SketchPoint, d) -> None:
        """`d` from `a` to `b` along u, either sign: `b` lies at +d."""
        source = caller_source()
        self._dimension(f"{a.name} to {b.name} along u", lambda x: x[2 * b.n] - x[2 * a.n],
                        to_mm(d, "across", source), source)

    def up(self, a: SketchPoint, b: SketchPoint, d) -> None:
        """`d` from `a` to `b` along v, either sign."""
        source = caller_source()
        self._dimension(f"{a.name} to {b.name} along v", lambda x: x[2 * b.n + 1] - x[2 * a.n + 1],
                        to_mm(d, "up", source), source)

    def radius(self, arc: SketchArc, r) -> None:
        source = caller_source()
        self._dimension(f"radius of {arc.key or 'an arc'}", lambda x: _dist(x, arc.a, arc.centre),
                        to_mm(r, "radius", source), source)

    def angle(self, a: SketchLine, b: SketchLine, angle) -> None:
        """The turn from `a`'s direction to `b`'s, counterclockwise."""
        source = caller_source()
        want = math.radians(require(angle, "angle", "angle", source).value)
        size = self._size()

        def residual(x, want):
            (au, av), (bu, bv) = _along(x, a), _along(x, b)
            return size * ((au * bv - av * bu) * math.cos(want) - (au * bu + av * bv) * math.sin(want))

        def drawn(x):
            (au, av), (bu, bv) = _along(x, a), _along(x, b)
            now = math.atan2((au * bv - av * bu).real, (au * bu + av * bv).real)
            return want + math.remainder(now - want, math.tau)

        self._add(f"{a.key or 'a line'} to {b.key or 'a line'} = {math.degrees(want):g}deg", residual, source, want, drawn)

    def horizontal(self, a, b: SketchPoint | None = None) -> None:
        a, b = (a.a, a.b) if isinstance(a, SketchLine) else (a, b)
        self._add(f"{a.name}, {b.name} level", lambda x, _: x[2 * a.n + 1] - x[2 * b.n + 1], caller_source())

    def vertical(self, a, b: SketchPoint | None = None) -> None:
        a, b = (a.a, a.b) if isinstance(a, SketchLine) else (a, b)
        self._add(f"{a.name}, {b.name} upright", lambda x, _: x[2 * a.n] - x[2 * b.n], caller_source())

    def parallel(self, a: SketchLine, b: SketchLine) -> None:
        size = self._size()
        self._add(f"{a.key} parallel to {b.key}", lambda x, _: size * _cross(_along(x, a), _along(x, b)), caller_source())

    def square(self, a: SketchLine, b: SketchLine) -> None:
        size = self._size()
        self._add(f"{a.key} square to {b.key}", lambda x, _: size * _dot(_along(x, a), _along(x, b)), caller_source())

    def equal(self, a, b) -> None:
        """Two lines as long, or two arcs of one radius."""
        def of(s):
            return (lambda x: _dist(x, s.a, s.b)) if isinstance(s, SketchLine) else (lambda x: _dist(x, s.a, s.centre))
        fa, fb = of(a), of(b)
        self._add(f"{a.key} equal to {b.key}", lambda x, _: fa(x) - fb(x), caller_source())

    def on(self, p: SketchPoint, s) -> None:
        """`p` on a line (as far as it runs on) or on an arc's circle."""
        if isinstance(s, SketchLine):
            self._add(f"{p.name} on {s.key or 'a line'}", lambda x, _: _off(x, p, s), caller_source())
        else:
            self._add(f"{p.name} on {s.key or 'an arc'}", lambda x, _: _dist(x, p, s.centre) - _dist(x, s.a, s.centre),
                      caller_source())

    def tangent(self, a, b) -> None:
        """Two segments touching without a corner: a line and an arc, or two arcs (inside or outside, as drawn)."""
        near, text, source = self._near(), f"{a.key or 'a line'} tangent to {b.key or 'a line'}", caller_source()
        if isinstance(a, SketchArc) and isinstance(b, SketchLine):
            a, b = b, a
        ends = {a.a, a.b} & {b.a, b.b}
        if isinstance(a, SketchLine) and isinstance(b, SketchArc):
            if ends:  # at the point they share, the radius stands square to the line: exact where the distance is flat
                p = next(iter(ends))
                self._add(text, lambda x, _: _dot(_along(x, a), _sub(x, p, b.centre)), source)
            else:
                side = math.copysign(1.0, _off(near, b.centre, a).real)
                self._add(text, lambda x, _: side * _off(x, b.centre, a) - _dist(x, b.a, b.centre), source)
        elif isinstance(a, SketchArc) and isinstance(b, SketchArc):
            if ends:
                p, size = next(iter(ends)), self._size()
                self._add(text, lambda x, _: _cross(_sub(x, p, a.centre), _sub(x, p, b.centre)) / size, source)
            else:
                ra, rb = (abs(_dist(near, s.a, s.centre)) for s in (a, b))
                d = abs(_dist(near, a.centre, b.centre))
                sign = 1.0 if abs(d - (ra + rb)) <= abs(d - abs(ra - rb)) else -1.0
                big = 1.0 if ra >= rb or sign > 0 else -1.0
                self._add(text, lambda x, _: _dist(x, a.centre, b.centre) - big * (
                    _dist(x, a.a, a.centre) + sign * _dist(x, b.a, b.centre)), source)
        else:
            raise bad_feature_args("tangent() takes a line and an arc, or two arcs; two lines are parallel()", source)

    def mirrored(self, a: SketchPoint, b: SketchPoint, axis: SketchLine) -> None:
        """`b` is `a`'s mirror image across `axis`."""
        self._add(f"{a.name}, {b.name} mirrored", lambda x, _: _off(x, a, axis) + _off(x, b, axis), caller_source())
        self._add(f"{a.name}, {b.name} mirrored", lambda x, _: _dot(_along(x, axis), _sub(x, a, b)), caller_source())

    # --- solving ---------------------------------------------------------------------------------

    def _near(self) -> list:
        return [complex(c) for p in self.points for c in p.near]

    def _size(self) -> float:
        cs = [c for p in self.points for c in p.near]
        return max(max(cs) - min(cs), 1.0) if cs else 1.0

    def solve(self) -> list[float]:
        """Every point's u, v (mm), in the order made; what is wrong is refused, named (the module)."""
        if self._solved is not None:
            return self._solved
        import numpy as np

        near = np.array([c.real for c in self._near()])
        size = self._size()
        x, off = self._follow(self.relations, near)
        if off > TOL * max(size, 1.0):
            self._refuse_conflict(near, size)
        _, slopes = _system(self.relations, x, [r.value for r in self.relations])
        _, s, vt = np.linalg.svd(slopes)
        rank = int((s > RANK * s[0]).sum()) if len(s) else 0
        if rank < len(x):
            self._refuse_free(vt[rank:], len(x) - rank)
        self._solved = [float(c) for c in x]
        self._refuse_flipped(near, x)
        return self._solved

    def _follow(self, relations: list, near):
        """The drawn shape carried to the asked sizes, and how far off the worst relation then is (mm)."""
        want = [r.value for r in relations]
        x, off = _newton(relations, near, want)
        if off <= TOL * self._size() and not self._flips(near, x):
            return x, off
        straight = (x, off)
        start = [None if r.value is None else complex(r.drawn(near.astype(complex))).real for r in relations]
        x = near
        for i in range(STEPS + 1):
            t = i / STEPS
            x, off = _newton(relations, x, [None if w is None else s + (w - s) * t for s, w in zip(start, want)])
        return (x, off) if off <= straight[1] or off <= TOL * self._size() else straight

    def _refuse_conflict(self, near, size: float) -> None:
        kept, i = list(self.relations), 0
        while i < len(kept):  # drop each relation the rest conflict without
            rest = kept[:i] + kept[i + 1:]
            if self._follow(rest, near)[1] > 1e-6 * size:
                kept = rest
            else:
                i += 1
        texts = list(dict.fromkeys(r.text for r in kept))
        raise ModelError(f"these cannot all hold: {'; '.join(texts)}", code="sketch-conflict", source=kept[-1].source)

    def _refuse_free(self, moves, n: int) -> None:
        import numpy as np

        free = []
        for p in self.points:
            m = moves[:, 2 * p.n:2 * p.n + 2]
            _, s, vt = np.linalg.svd(m)
            if s[0] > 1e-6:
                both = len(s) > 1 and s[1] > 1e-6 * s[0]
                u, v = vt[0]
                way = "any way" if both else f"along ({u:.3g}, {v:.3g})"
                free.append(f"{p.name} (near {p.near[0]:g}, {p.near[1]:g}) {way}")
        shown = "; ".join(free[:6]) + (f"; and {len(free) - 6} more" if len(free) > 6 else "")
        raise ModelError(f"{n} more {'relation is' if n == 1 else 'relations are'} needed, these can still move: {shown}",
                         code="sketch-free", source=self.relations[-1].source if self.relations else None)

    def _corners(self, x) -> list[tuple]:
        """Which way each corner between two segments turns, and each arc's bulge lies."""
        out = []
        for s, t in zip(segs := self._round(), segs[1:] + segs[:1]):
            turn = _cross(_leaves(x, s, True), _leaves(x, t, False)).real
            out.append((f"the corner between {s.key} and {t.key}", turn))
        return out

    def _flips(self, near, x) -> list[str]:
        return [what for (what, was), (_, now) in zip(self._corners(near), self._corners(x))
                if was * now < 0 and abs(was) > 0.05 and abs(now) > 0.05]

    def _refuse_flipped(self, near, x) -> None:
        flips = self._flips(near, x)
        if flips:
            raise ModelError(f"every relation holds, but {flips[0]} turns the other way than drawn"
                             f"{f' ({len(flips)} do)' if len(flips) > 1 else ''}: the drawn way round is not possible at "
                             "these sizes, or its points are drawn far from it", code="sketch-flipped")

    # --- what it gives ---------------------------------------------------------------------------

    def at(self, p: SketchPoint) -> tuple:
        """Where point `p` ends up, (u, v): a hole at an arc's centre."""
        x = self.solve()
        return x[2 * p.n] * mm, x[2 * p.n + 1] * mm

    def close(self) -> Sketch:
        """The outline as a `Sketch`: the named segments, from the first drawn, each going on where one before ends."""
        path = Sketch.path(start=self.at(self._round()[0].a))
        for s in self._round():
            path = (path.line_to(self.at(s.b), key=s.key) if isinstance(s, SketchLine) else
                    path.arc_to(self.at(s.b), center=self.at(s.centre), ccw=s.ccw, key=s.key))
        return path.close()

    def _round(self) -> list:
        """The named segments in order round the outline."""
        left, source = list(self.segments), caller_source()
        if len(left) < 2:
            raise bad_feature_args(f"an outline has at least 2 named segments, got {len(left)}", source)
        out = [left.pop(0)]
        while left:
            after = [s for s in left if s.a is out[-1].b]
            if len(after) != 1:
                raise bad_feature_args(f"{out[-1].key} ends at {out[-1].b.name}, where {len(after) or 'no'} segments "
                                       "start: an outline is one loop, each segment drawn the way round it", source)
            out.append(after[0])
            left.remove(after[0])
        if out[-1].b is not out[0].a:
            raise bad_feature_args(f"{out[-1].key} ends at {out[-1].b.name}, not where {out[0].key} starts "
                                   f"({out[0].a.name}): the outline is open", source)
        return out


# --- geometry over complex coordinates (the complex step) -----------------------------------------


def _dist(x, a: SketchPoint, b: SketchPoint):
    du, dv = x[2 * a.n] - x[2 * b.n], x[2 * a.n + 1] - x[2 * b.n + 1]
    return cmath.sqrt(du * du + dv * dv)


def _sub(x, a: SketchPoint, b: SketchPoint) -> tuple:
    return x[2 * a.n] - x[2 * b.n], x[2 * a.n + 1] - x[2 * b.n + 1]


def _along(x, line: SketchLine) -> tuple:
    (du, dv), d = _sub(x, line.b, line.a), _dist(x, line.a, line.b)
    return du / d, dv / d


def _off(x, p: SketchPoint, line: SketchLine):
    """How far `p` lies to the left of `line`."""
    return _cross(_along(x, line), _sub(x, p, line.a))


def _leaves(x, s, end: bool) -> tuple:
    """The unit direction of travel along `s` at its end, or at its start."""
    x = [complex(c) for c in x]
    if isinstance(s, SketchLine):
        return _along(x, s)
    p = s.b if end else s.a
    (du, dv), r = _sub(x, p, s.centre), _dist(x, p, s.centre)
    return (-dv / r, du / r) if s.ccw else (dv / r, -du / r)


def _system(relations: list, x, values: list):
    """The residuals at `x` and their slopes."""
    import numpy as np

    h = 1e-30
    z = x.astype(complex)
    f = np.array([complex(r.residual(z, v)).real for r, v in zip(relations, values)])
    slopes = np.zeros((len(relations), len(x)))
    for j in range(len(x)):
        z[j] += 1j * h
        slopes[:, j] = [complex(r.residual(z, v)).imag / h for r, v in zip(relations, values)]
        z[j] = x[j]
    return f, slopes


def _newton(relations: list, x, values: list, tries: int = 60):
    """`x` moved the least that makes every relation hold, and the worst residual left (mm)."""
    import numpy as np

    if not relations:
        return x, 0.0
    size = max(float(np.ptp(x)), 1.0)
    damp = 0.0
    with np.errstate(all="ignore"):
        try:
            f, slopes = _system(relations, x, values)
            for _ in range(tries):
                worst = float(np.abs(f).max())
                if worst <= 1e-12 * size:
                    break
                step = np.linalg.lstsq(np.vstack([slopes, damp * np.eye(len(x))]) if damp else slopes,
                                       np.concatenate([-f, np.zeros(len(x))]) if damp else -f, rcond=1e-10)[0]
                far = float(np.abs(step).max())
                step *= min(1.0, 0.25 * size / far) if far else 1.0
                new, new_slopes = _system(relations, x + step, values)
                if not np.isfinite(new).all():
                    damp = max(4 * damp, 1e-3)
                elif float(new @ new) < float(f @ f):
                    x, f, slopes, damp = x + step, new, new_slopes, damp / 4 if damp > 1e-6 else 0.0
                else:
                    damp = max(4 * damp, 1e-3)
                    if damp > 1e6:
                        break
        except (ZeroDivisionError, np.linalg.LinAlgError):
            return x, math.inf
    return x, float(np.abs(f).max())


__all__ = ["Constrained"]
