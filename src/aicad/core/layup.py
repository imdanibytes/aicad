"""Layups (the tire example): layers of given thicknesses laid one on another along a curved line, each layer a
closed `Sketch` (a band) to revolve or extrude: a tire's liner, plies and belts, a hose's wall and its braid, a
laminate on a curved shell.

    line = [(300*mm, 0*mm), (299*mm, 40*mm), (292*mm, 83*mm), ...]   # (u, v) points, in order
    stack = Layup(line, [("liner", 1.5*mm), ("ply", 1*mm), ("skim", 0.5*mm, 20*mm)], start=-2*mm)
    self.ply = Revolve(stack.band("ply").on(self.axial))

The line is a smooth curve through its points: a centripetal Catmull-Rom spline (no loops or overshoot between
close points), read at `steps` points between each pair. Each layer is a band between two offsets of it: the first
from `start` to `start + t` (offsets measured to the line's left, u toward v turned a quarter: a line drawn
anticlockwise round a section has its left inside), the next from there on, `gap` beyond it. Layers that touch share
an edge but not its spline (a trimmed layer's runs through its own end points), so their faces only nearly coincide,
which OpenCascade's booleans handle badly (cutting them all from one body, or fusing them): a small `gap` (0.05mm)
keeps them apart. A layer's third value, `trim`, shortens
it by that arc length at each end, as a tire's narrower belt steps off the wider one. `band(name)` is the closed
sketch: a spline along one edge, a line across the end, a spline back along the other and a line closing it; keys
`"left"` and `"right"` (its edges, by the side of the line they lie toward), `"start"` and `"end"` (across its ends,
where the line starts and ends). With `lines=True` each edge is straight lines between its points instead (keys
`"left_0"`, `"left_1"` ...): revolved, cones, whose booleans and volumes are fast and exact, where a many-point spline
revolved is slow to cut and measure (a tire's layers: minutes against seconds) and touches a neighbour's spline only
nearly. `edge(name, side)` is one of its edges as points (lengths), to draw a body that meets
the layer on it. An offset that folds (the line bends tighter than the
offset, or comes back on itself within it) is `invalid-sketch` naming the layer and where.

Pure Python: the kernel draws the splines (`Sketch.path().spline_through`)."""
import math
from dataclasses import dataclass

from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError, Sketch, _segments_meet
from aicad.core.units import Quantity, mm, to_mm, value_text
from aicad.errors import caller_source

Point = tuple[float, float]


def _catmull_rom(points: list[Point], steps: int) -> list[Point]:
    """`points` and `steps - 1` points between each pair on a centripetal Catmull-Rom spline (alpha 1/2), its ends
    extended by a point each, on the parabola through the end's three points (so an end bends as its neighbours do;
    a straight reflection flattened a 50mm quarter circle's ends by 0.1mm)."""
    if len(points) < 3:
        return list(points)
    ext = [_beyond(*points[:3]), *points, _beyond(*points[-1:-4:-1])]
    out = [points[0]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        t0 = 0.0
        t1 = t0 + max(math.dist(p0, p1), 1e-12) ** 0.5
        t2 = t1 + max(math.dist(p1, p2), 1e-12) ** 0.5
        t3 = t2 + max(math.dist(p2, p3), 1e-12) ** 0.5
        for k in range(1, steps + 1):
            t = t1 + (t2 - t1) * k / steps
            a1 = _lerp(p0, p1, t0, t1, t)
            a2 = _lerp(p1, p2, t1, t2, t)
            a3 = _lerp(p2, p3, t2, t3, t)
            b1 = _lerp(a1, a2, t0, t2, t)
            b2 = _lerp(a2, a3, t1, t3, t)
            out.append(_lerp(b1, b2, t1, t2, t))
    out[-1] = points[-1]
    return out


def _beyond(a: Point, b: Point, c: Point) -> Point:
    """`3a - 3b + c`: the point one step before `a` on the parabola through `a`, `b` and `c` (an end's phantom
    neighbour); `2a - b`, the straight reflection, where that falls on `a`."""
    p = (3 * a[0] - 3 * b[0] + c[0], 3 * a[1] - 3 * b[1] + c[1])
    return p if math.dist(p, a) > 1e-9 else (2 * a[0] - b[0], 2 * a[1] - b[1])


def _lerp(a: Point, b: Point, ta: float, tb: float, t: float) -> Point:
    w = (t - ta) / (tb - ta)
    return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w)


def _normals(pts: list[Point], source: str | None) -> list[Point]:
    """The unit left normal at each point, from its neighbours; at an end, from the parabola through the end's three
    points (the chord to the next point leans half a step off the curve's tangent, which tilted a band's end), or the
    chord where that parabola stands still. A line that turns straight back on itself is `invalid-sketch`."""
    out = []
    last = len(pts) - 1
    for i in range(len(pts)):
        if 0 < i < last or len(pts) < 3:
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, last)]
            du, dv = b[0] - a[0], b[1] - a[1]
        else:
            k = 1 if i == 0 else -1
            p0, p1, p2 = pts[i], pts[i + k], pts[i + 2 * k]
            du, dv = (k * (-3 * p0[0] + 4 * p1[0] - p2[0]), k * (-3 * p0[1] + 4 * p1[1] - p2[1]))
            if math.hypot(du, dv) <= 1e-9 * math.dist(p0, p1):
                du, dv = k * (p1[0] - p0[0]), k * (p1[1] - p0[1])
        n = math.hypot(du, dv)
        if n <= 1e-9:
            raise InvalidSketchError(f"Layup line turns straight back on itself at ({pts[i][0]:g}mm, {pts[i][1]:g}mm), "
                                     f"so it has no side to lay a layer on", source=source)
        out.append((-dv / n, du / n))
    return out


def _arc_lengths(pts: list[Point]) -> list[float]:
    out = [0.0]
    for a, b in zip(pts, pts[1:]):
        out.append(out[-1] + math.dist(a, b))
    return out


@dataclass(frozen=True)
class Layer:
    """One layer: its `name`, `thickness` (mm), `trim` (mm off each end) and its offsets from the line, `lo` to `hi`
    (mm, to the line's left)."""

    name: str
    thickness: float
    trim: float
    lo: float
    hi: float


class Layup:
    """Layers stacked along a line (the module's docstring): `Layup(line, [(name, thickness), (name, thickness,
    trim), ...], start=0*mm, gap=0*mm, steps=8, lines=False)`."""

    def __init__(self, line: list, layers: list, *, start: Quantity = 0 * mm, gap: Quantity = 0 * mm, steps: int = 8,
                 lines: bool = False):
        source = caller_source()
        self.source = source
        if not isinstance(line, (list, tuple)) or len(line) < 3 or not all(
                isinstance(p, (list, tuple)) and len(p) == 2 for p in line):
            raise ModelError(f"Layup line must be a list of at least 3 (u, v) points of lengths, got "
                             f"{value_text(line)}", code="bad-feature-args", source=source)
        pts = [(to_mm(u, f"Layup line point {i} u", source), to_mm(v, f"Layup line point {i} v", source))
               for i, (u, v) in enumerate(line)]
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            if math.dist(a, b) <= 1e-6:
                raise InvalidSketchError(f"Layup line points {i} and {i + 1} coincide", source=source)
        if isinstance(steps, bool) or not isinstance(steps, int) or not 1 <= steps <= 64:
            raise ModelError(f"Layup steps must be a whole number from 1 to 64, got {value_text(steps)}",
                             code="bad-feature-args", source=source)
        if not isinstance(layers, (list, tuple)) or not layers:
            raise ModelError("Layup needs at least one layer, like [(\"ply\", 1*mm)]", code="bad-feature-args",
                             source=source)
        at = to_mm(start, "Layup start", source)
        apart = to_mm(gap, "Layup gap", source)
        if apart < 0:
            raise InvalidSketchError(f"Layup gap {apart:g}mm must be 0 or more", source=source)
        out: list[Layer] = []
        for i, layer in enumerate(layers):
            if not isinstance(layer, (list, tuple)) or len(layer) not in (2, 3) or not isinstance(layer[0], str):
                raise ModelError(f"Layup layer {i} must be (name, thickness) or (name, thickness, trim), got "
                                 f"{value_text(layer)}", code="bad-feature-args", source=source)
            name = layer[0]
            if any(other.name == name for other in out):
                raise ModelError(f"Layup layer {i}: the name {value_text(name)} is used twice", code="bad-feature-args",
                                 source=source)
            t = to_mm(layer[1], f"Layup layer {value_text(name)} thickness", source)
            if not t > 0:
                raise InvalidSketchError(f"Layup layer {value_text(name)}: thickness {t:g}mm must be > 0", source=source)
            trim = to_mm(layer[2], f"Layup layer {value_text(name)} trim", source) if len(layer) == 3 else 0.0
            if trim < 0:
                raise InvalidSketchError(f"Layup layer {value_text(name)}: trim {trim:g}mm must be 0 or more", source=source)
            out.append(Layer(name, t, trim, at, at + t))
            at += t + apart
        if not isinstance(lines, bool):
            raise ModelError(f"Layup lines must be True or False, got {value_text(lines)}", code="bad-feature-args",
                             source=source)
        self.steps = steps
        self.lines = lines
        self.points = _catmull_rom(pts, steps)
        self.normals = _normals(self.points, source)
        self.lengths = _arc_lengths(self.points)
        self.layers = tuple(out)
        for layer in out:
            if 2 * layer.trim >= self.lengths[-1]:
                raise InvalidSketchError(f"Layup layer {value_text(layer.name)}: trimming {layer.trim:g}mm off each end leaves "
                                         f"nothing of the line's {self.lengths[-1]:.4g}mm", source=source)
            for d in (layer.lo, layer.hi):
                self._check_fold(layer, d)

    @property
    def length(self) -> float:
        """The line's length (mm), as read through its points."""
        return self.lengths[-1]

    def along(self, i: int) -> float:
        """How far along the line (mm, its arc length from the start) its point `i` lies: a trim that ends a layer
        there is `along(i)` (or `length - along(i)` from the other end)."""
        n = (len(self.lengths) - 1) // self.steps + 1  # the line's own points
        if isinstance(i, bool) or not isinstance(i, int) or not -n <= i < n:
            raise ModelError(f"Layup.along takes the index of one of the line's {n} points, got {value_text(i)}",
                             code="bad-feature-args", source=caller_source())
        return self.lengths[(i % n) * self.steps]

    def layer(self, name: str) -> Layer:
        for layer in self.layers:
            if layer.name == name:
                return layer
        raise ModelError(f"Layup has no layer {value_text(name)} (layers: {', '.join(x.name for x in self.layers)})",
                         code="bad-feature-args", source=caller_source())

    def offset(self, d: float, trim: float = 0.0) -> list[Point]:
        """The line offset `d` mm to its left (mm points), `trim` mm of arc length off each end."""
        pts = [(p[0] + d * n[0], p[1] + d * n[1]) for p, n in zip(self.points, self.normals)]
        if not trim:
            return pts
        total = self.lengths[-1]
        keep = [i for i, s in enumerate(self.lengths) if trim <= s <= total - trim]
        first, last = self._at(trim, d), self._at(total - trim, d)
        inner = [pts[i] for i in keep if trim + 1e-6 < self.lengths[i] < total - trim - 1e-6]
        return [first, *inner, last]

    def _at(self, s: float, d: float) -> Point:
        """The point of the offset `d` (its polyline, through each point's own normal) across from `s` mm along the
        line: so a trimmed layer's end lies on its untrimmed neighbour's edge, not off it where the line bends."""
        i = max(0, min(len(self.lengths) - 2, next((k for k, x in enumerate(self.lengths) if x > s), len(self.lengths)) - 1))
        w = (s - self.lengths[i]) / max(self.lengths[i + 1] - self.lengths[i], 1e-12)
        (pa, pb), (na, nb) = self.points[i:i + 2], self.normals[i:i + 2]
        a = (pa[0] + d * na[0], pa[1] + d * na[1])
        b = (pb[0] + d * nb[0], pb[1] + d * nb[1])
        return (a[0] + (b[0] - a[0]) * w, a[1] + (b[1] - a[1]) * w)

    def _check_fold(self, layer: Layer, d: float) -> None:
        """`invalid-sketch` when the offset `d` folds: a segment turned back against the line's, or two segments that
        are not neighbours meeting."""
        pts = self.offset(d, layer.trim)
        line = self.offset(0.0, layer.trim)
        for i, (a, b) in enumerate(zip(pts, pts[1:])):
            p, q = line[i], line[i + 1]
            if (b[0] - a[0]) * (q[0] - p[0]) + (b[1] - a[1]) * (q[1] - p[1]) <= 0:
                raise InvalidSketchError(
                    f"Layup layer {value_text(layer.name)}: its edge {d:g}mm off the line folds near ({p[0]:.4g}, {p[1]:.4g})mm, "
                    f"where the line bends tighter than {abs(d):g}mm; ease the bend or thin the layers",
                    source=self.source)
        segs = list(zip(pts, pts[1:]))
        for i in range(len(segs)):
            for j in range(i + 2, len(segs)):
                if _segments_meet(*segs[i], *segs[j], 1e-9, 1e-12):
                    p = segs[i][0]
                    raise InvalidSketchError(
                        f"Layup layer {value_text(layer.name)}: its edge {d:g}mm off the line crosses itself near "
                        f"({p[0]:.4g}, {p[1]:.4g})mm: the line comes back within {abs(d):g}mm of itself",
                        source=self.source)

    def edge(self, name: str, side: str = "left") -> list:
        """One edge of layer `name` as (u, v) points (lengths), in the line's order: `"left"` the one further to the
        line's left, `"right"` the other."""
        if side not in ("left", "right"):
            raise ModelError(f"Layup edge side must be \"left\" or \"right\", got {value_text(side)}",
                             code="bad-feature-args", source=caller_source())
        layer = self.layer(name)
        pts = self.offset(layer.hi if side == "left" else layer.lo, layer.trim)
        return [(u * mm, v * mm) for u, v in pts]

    def band(self, name: str) -> Sketch:
        """Layer `name` as a closed sketch, counterclockwise: keys `"left"` and `"right"` (splines along its edges),
        `"start"` and `"end"` (lines across its ends)."""
        layer = self.layer(name)
        left = self.offset(layer.hi, layer.trim)
        right = list(reversed(self.offset(layer.lo, layer.trim)))
        ring = [*left, *right]
        area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, [*ring[1:], ring[0]]))
        if area > 0:  # counterclockwise as drawn: the left edge, across the end, the right edge back, the start
            runs = ((left, "left"), (right, "right"))
            across = ("end", "start")
        else:  # the other way round, so the outline is counterclockwise: the right edge first
            runs = ((list(reversed(right)), "right"), (list(reversed(left)), "left"))
            across = ("end", "start")
        (first, k1), (second, k2) = runs
        path = Sketch.path(start=(first[0][0] * mm, first[0][1] * mm))
        path = self._run(path, first[1:], k1)
        path = path.line_to((second[0][0] * mm, second[0][1] * mm), key=across[0])
        path = self._run(path, second[1:], k2)
        return path.close(key=across[1])

    def _run(self, path, points, key):
        """`path` on through `points`: one spline keyed `key`, or with `lines`, a line to each (keyed `key` and its
        index from 0, `"left_0"` ...)."""
        if not self.lines:
            return path.spline_through([(u * mm, v * mm) for u, v in points], key=key)
        for i, (u, v) in enumerate(points):
            path = path.line_to((u * mm, v * mm), key=f"{key}_{i}")
        return path
