"""Spines: the 3D paths a `Sweep` carries its profile along (a bent tube's centreline, a handle's arc, a rail).

    Spine.lines([(0*mm, 0*mm, 0*mm), (0*mm, 0*mm, 120*mm), (40*mm, 0*mm, 200*mm)], bend=60*mm)
    Spine.spline([(0*mm, 0*mm, 0*mm), (20*mm, 5*mm, 40*mm), (30*mm, 0*mm, 90*mm)], start_tangent=(0, 0, 1))
    Spine.spline([...], closed=True)

- `Spine.lines(points, bend=r)`: straight legs from point to point, each corner rounded by a tangent arc of
  centreline radius `bend`, as a tube bender makes it. Two points need no `bend`; more do. Every leg keeps a
  straight stretch of at least 0 (its two bends' tangent lengths, `r·tan(θ/2)` each, fit inside it), and a
  corner may not fold back on itself (180deg).
- `Spine.spline(points, start_tangent=None, end_tangent=None, closed=False)`: the B-spline through the points
  (`GeomAPI_Interpolate`, chord-length parameters), its end tangents optional (x, y, z) directions, plain numbers.
  `closed=True` is a periodic spline through them, back to the first point with no seam or corner (no tangents).

Points are in the owner's own axes, as `.at(x, y, z)` places a feature. Pure Python: the kernel builds the wire
(`aicad.kernel.spines`). A `lines` spine's geometry is resolved here, with the frame it carries (`frames`), which
the weld kit reads without the kernel."""
import math
from dataclasses import dataclass, field

from aicad.core.graph import ModelError
from aicad.core.units import Quantity, to_mm, value_text
from aicad.errors import caller_source

Vec = tuple[float, float, float]

GAP = 1e-6  # mm: two points of a spine closer than this are one


def _sub(a: Vec, b: Vec) -> Vec:
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _add(a: Vec, b: Vec, k: float = 1.0) -> Vec:
    return (a[0] + k * b[0], a[1] + k * b[1], a[2] + k * b[2])


def dot(a: Vec, b: Vec) -> float:
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a: Vec, b: Vec) -> Vec:
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a: Vec) -> float:
    return math.sqrt(dot(a, a))


def unit(a: Vec) -> Vec:
    n = norm(a)
    return (a[0] / n, a[1] / n, a[2] / n)


def rotate(v: Vec, axis: Vec, angle: float) -> Vec:
    """`v` turned `angle` radians about the unit `axis` (Rodrigues)."""
    c, s = math.cos(angle), math.sin(angle)
    k = cross(axis, v)
    d = dot(axis, v)
    return tuple(v[i] * c + k[i] * s + axis[i] * d * (1 - c) for i in range(3))


def transport(v: Vec, d0: Vec, d1: Vec) -> Vec:
    """`v` carried from tangent `d0` to tangent `d1` by the least rotation (about `d0 × d1`): how a sweep's profile
    frame turns through a circular bend (a rotation-minimising frame; OCCT's corrected Frenet agrees on lines and
    arcs)."""
    axis = cross(d0, d1)
    s = norm(axis)
    if s < 1e-15:
        return v
    return rotate(v, unit(axis), math.atan2(s, dot(d0, d1)))


def square_to(v: Vec, n: Vec) -> Vec | None:
    """`v` made square to the unit `n` and unit, or None when it runs along `n`."""
    w = _add(v, n, -dot(v, n))
    return None if norm(w) < 1e-9 else unit(w)


def _args(message: str, source: str | None) -> ModelError:
    return ModelError(message, code="bad-feature-args", source=source)


def _point(p, what: str, source: str | None) -> Vec:
    if not (isinstance(p, (tuple, list)) and len(p) == 3):
        raise _args(f"{what} is a point (x, y, z) of lengths, like (0*mm, 0*mm, 10*mm), got {value_text(p)}", source)
    return tuple(to_mm(c, what, source) + 0.0 for c in p)


def _direction(d, what: str, source: str | None) -> Vec | None:
    if d is None:
        return None
    if not (isinstance(d, (tuple, list)) and len(d) == 3 and all(
            isinstance(c, (int, float)) and not isinstance(c, bool) and math.isfinite(c) for c in d)):
        raise _args(f"{what} is a direction (x, y, z) of plain numbers, like (0, 0, 1), got {value_text(d)}", source)
    if norm(tuple(float(c) for c in d)) < 1e-12:
        raise _args(f"{what} {value_text(d)} has no direction: give x, y and z, not all zero", source)
    return unit(tuple(float(c) for c in d))


def _points(points, what: str, least: int, source: str | None) -> tuple[Vec, ...]:
    if not isinstance(points, (list, tuple)):
        raise _args(f"{what} takes a list of points (x, y, z), got {value_text(points)}", source)
    if len(points) < least:
        raise _args(f"{what} needs at least {least} points, got {len(points)}", source)
    pts = tuple(_point(p, f"{what} point {i}", source) for i, p in enumerate(points))
    for i, (a, b) in enumerate(zip(pts, pts[1:])):
        if norm(_sub(b, a)) <= GAP:
            raise _args(f"{what} points {i} and {i + 1} are the same point {value_text(points[i])}", source)
    return pts


@dataclass(frozen=True)
class Bend:
    """One rounded corner of a `lines` spine: the arc from `a` (where the leg before leaves off) through `mid` to
    `b`, about `centre`, of `radius`, turning `angle` radians; `d0` and `d1` the tangents before and after."""

    a: Vec
    mid: Vec
    b: Vec
    centre: Vec
    radius: float
    angle: float
    d0: Vec
    d1: Vec


@dataclass(frozen=True)
class Spine:
    """A 3D path (`Spine.lines`, `Spine.spline`): its `kind` ("lines" or "spline"), `points` (mm, owner's axes),
    and for lines the `bend` radius (mm, 0 for two points), for a spline its unit end tangents `t0`, `t1` (None:
    free) and whether it is `closed` (periodic)."""

    kind: str
    points: tuple[Vec, ...]
    bend: float = 0.0
    t0: Vec | None = None
    t1: Vec | None = None
    closed: bool = False
    source: str | None = field(default=None, compare=False, repr=False)

    # --- constructors ------------------------------------------------------------------------------------------

    @classmethod
    def lines(cls, points: list, *, bend: Quantity | None = None) -> "Spine":
        """Straight legs through `points` (x, y, z), each corner rounded by a tangent arc of centreline radius
        `bend` (a tube bender's die radius): what a bent tube's centreline is. Two points are one straight leg."""
        source = caller_source()
        pts = _points(points, "Spine.lines", 2, source)
        r = 0.0
        if bend is not None:
            r = to_mm(bend, "Spine.lines bend", source)
            if not r > 0:
                raise _args(f"Spine.lines bend is the bends' centreline radius, more than 0mm, got {value_text(bend)}",
                            source)
        if len(pts) > 2 and bend is None:
            raise _args(f"Spine.lines through {len(pts)} points has {len(pts) - 2} corner(s): give bend= their "
                        f"centreline radius (a tube bender's die, often 2 to 3 times the tube's OD)", source)
        spine = cls("lines", pts, r, source=source)
        spine._check_bends()
        return spine

    @classmethod
    def spline(cls, points: list, *, start_tangent=None, end_tangent=None, closed: bool = False) -> "Spine":
        """The B-spline through `points` (x, y, z), optionally leaving along `start_tangent` and arriving along
        `end_tangent` (directions, plain numbers). `closed=True`: a periodic spline back through the first point,
        smooth all round (at least 3 points; no tangents, no repeated last point)."""
        source = caller_source()
        if not isinstance(closed, bool):
            raise _args(f"Spine.spline closed= is True or False, got {value_text(closed)}", source)
        pts = _points(points, "Spine.spline", 3 if closed else 2, source)
        t0 = _direction(start_tangent, "Spine.spline start_tangent", source)
        t1 = _direction(end_tangent, "Spine.spline end_tangent", source)
        if closed:
            if t0 is not None or t1 is not None:
                raise _args("a closed Spine.spline has no ends, so no start_tangent or end_tangent", source)
            if norm(_sub(pts[0], pts[-1])) <= GAP:
                raise _args("a closed Spine.spline returns to its first point by itself: leave the repeated last "
                            "point out", source)
        for i in range(len(pts)):
            for j in range(i + 2, len(pts)):
                if norm(_sub(pts[i], pts[j])) <= GAP and not (closed and i == 0 and j == len(pts) - 1):
                    raise _args(f"Spine.spline points {i} and {j} are the same point: a spline through a point "
                                f"twice crosses itself", source)
        return cls("spline", pts, 0.0, t0, t1, closed, source=source)

    # --- geometry (lines) --------------------------------------------------------------------------------------

    def _corners(self) -> list[tuple[float, float, Vec, Vec]]:
        """`(angle, tangent length, d0, d1)` at each inner point of a `lines` spine."""
        out = []
        p = self.points
        for i in range(1, len(p) - 1):
            d0, d1 = unit(_sub(p[i], p[i - 1])), unit(_sub(p[i + 1], p[i]))
            angle = math.atan2(norm(cross(d0, d1)), dot(d0, d1))
            out.append((angle, self.bend * math.tan(angle / 2) if angle < math.pi - 1e-9 else math.inf, d0, d1))
        return out

    def _check_bends(self) -> None:
        corners = self._corners()
        for i, (angle, t, _, _) in enumerate(corners):
            if angle >= math.pi - 1e-6:
                raise _args(f"Spine.lines folds back on itself at point {i + 1}: a bend turns less than 180deg",
                            self.source)
        p = self.points
        for i in range(len(p) - 1):
            leg = norm(_sub(p[i + 1], p[i]))
            used = (corners[i - 1][1] if i > 0 else 0.0) + (corners[i][1] if i < len(corners) else 0.0)
            if used > leg + 1e-9:
                raise _args(f"Spine.lines leg {i} (points {i} to {i + 1}) is {leg:.4g}mm long, but its bends of "
                            f"radius {self.bend:g}mm take {used:.4g}mm of it (r·tan(θ/2) at each end): a smaller "
                            f"bend, or points further apart", self.source)

    def bends(self) -> list[Bend]:
        """Each corner of a `lines` spine as its `Bend` (none with no corner or a zero angle)."""
        if self.kind != "lines":
            raise ModelError(f"a {self.kind} spine has no bends", code="bad-feature-args")
        out = []
        for i, (angle, t, d0, d1) in enumerate(self._corners()):
            if angle < 1e-12:
                continue
            c = self.points[i + 1]
            a, b = _add(c, d0, -t), _add(c, d1, t)
            centre = _add(a, unit(_add(d1, d0, -dot(d1, d0))), self.bend)  # square to d0, toward the turn
            mid = _add(centre, unit(_sub(c, centre)), self.bend)
            out.append(Bend(a, mid, b, centre, self.bend, angle, d0, d1))
        return out

    def legs(self) -> list[tuple[Vec, Vec]]:
        """The straight stretches of a `lines` spine, `(start, end)` each (a leg's ends where its bends leave
        off), in order: one more than its bends. A stretch may be empty (two bends meeting)."""
        bends = self.bends()
        starts = [self.points[0]] + [b.b for b in bends]
        ends = [b.a for b in bends] + [self.points[-1]]
        return list(zip(starts, ends))

    @property
    def length(self) -> float:
        """The length along a `lines` spine (mm): its straight stretches and its arcs."""
        if self.kind != "lines":
            raise ModelError("a spline spine's length is read by the kernel", code="bad-feature-args")
        return (sum(norm(_sub(b, a)) for a, b in self.legs())
                + sum(b.radius * b.angle for b in self.bends()))

    @property
    def start(self) -> Vec:
        return self.points[0]

    @property
    def end(self) -> Vec:
        return self.points[0] if self.closed else self.points[-1]

    def start_tangent(self) -> Vec | None:
        """The unit tangent where a `lines` spine (or a spline given one) starts; None for a spline left free
        (the kernel reads it)."""
        if self.kind == "lines":
            return unit(_sub(self.points[1], self.points[0]))
        return self.t0

    def end_tangent(self) -> Vec | None:
        if self.kind == "lines":
            return unit(_sub(self.points[-1], self.points[-2]))
        return self.t1

    def frames(self, u0: Vec) -> list[tuple[Vec, Vec]]:
        """`(tangent, u)` along each straight stretch of a `lines` spine, the profile's u starting as `u0` (square
        to the first leg) and carried through each bend by the least rotation (`transport`): where a sweep's
        profile, or a bent tube's 0deg line, lies on each leg."""
        out = []
        d = self.start_tangent()
        u = u0
        out.append((d, u))
        for b in self.bends():
            u = transport(u, b.d0, b.d1)
            out.append((b.d1, u))
        return out

    def describe(self) -> str:
        """`lines through 4 points, bend 60mm` / `spline through 5 points, closed`."""
        if self.kind == "lines":
            return f"lines through {len(self.points)} points" + (f", bend {self.bend:g}mm" if self.bend else "")
        return f"spline through {len(self.points)} points" + (", closed" if self.closed else "")
