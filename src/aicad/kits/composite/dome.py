"""Domes (the COPV, 2026-10-28): the meridian of a wound vessel's end, from its equator, where it meets the cylinder,
to its polar opening, where the boss or neck stands and the helical fibres turn.

    DOME = composite.Dome.isotensoid(72.5 * mm, 16 * mm)     # the netting dome: equal fibre stress all over it
    composite.Dome.ellipse(72.5 * mm, 45 * mm, 16 * mm)      # an elliptical end, 45mm deep
    composite.Dome.hemisphere(72.5 * mm, 16 * mm)
    composite.Dome.through([(72.5 * mm, 0 * mm), (60 * mm, 30 * mm), ...])   # any meridian, a smooth curve

A meridian is (r, z) in mm: r from the axis, z from the equator toward the opening. `Dome.points` is it read
densely (about 600 points), `gamma` its tangent's angle from the axis at each (0 on the cylinder, 90deg across the
axis), `curvature` the meridian's curvature there (1/mm, positive bulging out), `outline(n)` about n of its points to
draw it through.

The isotensoid is the netting dome of helical fibres alone, wound on geodesics (Clairaut: r sin a = r0): the shape
on which the fibres carry the pressure at one stress everywhere, with no hoop layer and no load on the resin. Its
meridian has cos(gamma) = Y^3 sqrt(1 - Y0^2) / sqrt(Y^2 - Y0^2), Y = r/R, Y0 = r0/R; it is integrated here along its
arc (its curvature 2 cos(gamma) (1 - tan²a / 2) / r), and it ends just outside the opening, where its tangent is
axial again (Vasiliev and Morozov, Advanced Mechanics of Composite Materials, from memory).

Pure Python: never imports OCP or aicad.kernel."""
import math
from dataclasses import dataclass

from aicad.core.units import Quantity, require, value_text
from aicad.errors import caller_source
from aicad.kits.composite.materials import CompositeError

Point = tuple[float, float]


def _length(value, what: str, source) -> float:
    if not isinstance(value, Quantity):
        raise CompositeError(f"{what} must be a length like 16 * mm, got {value_text(value)}", source=source)
    return require(value, "length", what, source).value


@dataclass(frozen=True)
class Dome:
    """A dome's meridian (the module's docstring): `kind`, the equator's `radius` and the `polar` opening's radius
    (mm), and `points`, the meridian read densely from (radius, 0) to the opening."""

    kind: str
    radius: float
    polar: float
    points: tuple[Point, ...]

    @classmethod
    def isotensoid(cls, radius, polar) -> "Dome":
        """The netting dome for helical fibres alone, on geodesics turning at the `polar` opening."""
        source = caller_source()
        R, r0 = _length(radius, "Dome radius", source), _length(polar, "Dome polar", source)
        _check(R, r0, source)
        return cls("isotensoid", R, r0, tuple(_isotensoid(R, r0)))

    @classmethod
    def ellipse(cls, radius, depth, polar) -> "Dome":
        """An elliptical dome `depth` deep (an ellipse's quarter, cut off at the `polar` opening)."""
        source = caller_source()
        R, h, r0 = (_length(radius, "Dome radius", source), _length(depth, "Dome depth", source),
                    _length(polar, "Dome polar", source))
        _check(R, r0, source)
        if not h > 0:
            raise CompositeError(f"Dome depth {h:g}mm must be more than 0", source=source)
        end = math.acos(r0 / R)
        n = 600
        pts = [(R * math.cos(end * i / n), h * math.sin(end * i / n)) for i in range(n + 1)]
        return cls("ellipse", R, r0, tuple(pts))

    @classmethod
    def hemisphere(cls, radius, polar) -> "Dome":
        """A hemispherical dome, cut off at the `polar` opening."""
        source = caller_source()
        R = _length(radius, "Dome radius", source)
        _check(R, _length(polar, "Dome polar", source), source)
        dome = cls.ellipse(radius, radius, polar)
        return cls("hemisphere", dome.radius, dome.polar, dome.points)

    @classmethod
    def through(cls, points) -> "Dome":
        """A dome through (r, z) `points` (lengths), from the equator (its first: r the radius, z 0, where the
        tangent is axial) to the opening (its last: r the polar radius), as a cubic spline along its chords, whose
        curvature is continuous; each point's r below the one before and its z above."""
        source = caller_source()
        if not isinstance(points, (list, tuple)) or len(points) < 3 or not all(
                isinstance(p, (list, tuple)) and len(p) == 2 for p in points):
            raise CompositeError(f"Dome.through takes at least 3 (r, z) points of lengths, got {value_text(points)}",
                                 source=source)
        pts = [(_length(r, f"Dome point {i} r", source), _length(z, f"Dome point {i} z", source))
               for i, (r, z) in enumerate(points)]
        R, r0 = pts[0][0], pts[-1][0]
        _check(R, r0, source)
        if pts[0][1] != 0:
            raise CompositeError(f"Dome.through's first point is the equator, at z 0, got z {pts[0][1]:g}mm",
                                 source=source)
        for (r1, z1), (r2, z2) in zip(pts, pts[1:]):
            if r2 >= r1 or z2 <= z1:
                raise CompositeError(f"Dome.through: the meridian turns back near ({r1:.4g}, {z1:.4g})mm; a dome's r "
                                     "falls and its z rises from the equator to the opening", source=source)
        return cls("through", R, r0, tuple(_smooth(pts, source)))

    @property
    def depth(self) -> float:
        """How far the dome rises from the equator to its opening (mm)."""
        return self.points[-1][1]

    @property
    def end(self) -> float:
        """The meridian's radius where it ends (mm): the opening's, or just outside it (an isotensoid)."""
        return self.points[-1][0]

    @property
    def gamma(self) -> list[float]:
        """The tangent's angle from the axis at each point (radians): central differences, three-point one-sided ones
        at the ends."""
        pts = self.points
        last = len(pts) - 1
        out = []
        for i in range(len(pts)):
            if 0 < i < last:
                a, b = pts[i - 1], pts[i + 1]
                dr, dz = b[0] - a[0], b[1] - a[1]
            else:
                k = 1 if i == 0 else -1
                p0, p1, p2 = pts[i], pts[i + k], pts[i + 2 * k]
                dr = k * (-3 * p0[0] + 4 * p1[0] - p2[0])
                dz = k * (-3 * p0[1] + 4 * p1[1] - p2[1])
            out.append(math.atan2(-dr, dz))
        return out

    @property
    def curvature(self) -> list[float]:
        """The meridian's curvature at each point (1/mm, positive where the dome bulges out): the turning of its
        tangent over the arc between its neighbours; at an end, its neighbour's."""
        g, pts = self.gamma, self.points
        last = len(pts) - 1
        out = []
        for i in range(1, last):
            ds = math.dist(pts[i - 1], pts[i]) + math.dist(pts[i], pts[i + 1])
            out.append((g[i + 1] - g[i - 1]) / ds if ds > 0 else 0.0)
        return [out[0], *out, out[-1]]

    @property
    def volume(self) -> float:
        """The volume (mm³) the dome holds inside its meridian, above the equator (a disc of the opening's radius
        closing it)."""
        pts = self.points
        return sum(math.pi * (z2 - z1) * (r1 * r1 + r1 * r2 + r2 * r2) / 3 for (r1, z1), (r2, z2) in zip(pts, pts[1:]))

    def outline(self, n: int = 24) -> list[Point]:
        """About `n` points of the meridian to draw it through: spaced by its arc and its turning, so a bend gets its
        share. The last 2% of the radius before the end (where an isotensoid turns axial in a fraction of a mm) is
        left to the curve: no two points closer than that."""
        return [self.points[i] for i in self.outline_index(n)]

    def outline_index(self, n: int = 24) -> list[int]:
        """`outline(n)`'s points as indices into `points`."""
        gap = 0.02 * self.radius
        last = self.points[-1]
        upto = [i for i, p in enumerate(self.points) if math.dist(p, last) >= gap] or [0]
        pts, g = self.points, self.gamma
        weight = [0.0]
        for i in range(1, len(upto)):
            weight.append(weight[-1] + math.dist(pts[i - 1], pts[i]) / self.radius + abs(g[i] - g[i - 1]))
        total = weight[-1]
        out, k = [0], 0
        for j in range(1, n):
            target = total * j / n
            while k < len(upto) - 1 and weight[k] < target:
                k += 1
            if math.dist(pts[k], pts[out[-1]]) > gap:
                out.append(k)
        out.append(len(pts) - 1)
        return out


def _check(R: float, r0: float, source) -> None:
    if not R > 0:
        raise CompositeError(f"Dome radius {R:g}mm must be more than 0", source=source)
    if not 0 < r0 < 0.9 * R:
        raise CompositeError(f"Dome polar opening {r0:g}mm must be more than 0 and under 0.9 of its radius {R:g}mm "
                             "(the helical fibres turn there)", source=source)


def _smooth(pts: list[Point], source) -> list[Point]:
    """About 600 points along the cubic spline through `pts`, axial at the first."""
    import numpy as np
    from scipy.interpolate import CubicSpline

    at = np.r_[0.0, np.cumsum(np.hypot(*np.diff(np.array(pts), axis=0).T))]
    n = max(2, 600 // (len(pts) - 1))
    dense = np.r_[np.concatenate([np.linspace(a, b, n, endpoint=False) for a, b in zip(at, at[1:])]), at[-1]]
    curve = CubicSpline(at, np.array(pts), bc_type=((1, (0.0, 1.0)), (2, (0.0, 0.0))))(dense)
    back = np.diff(curve[:, 0]) >= 0
    if back.any():
        r, z = curve[int(np.argmax(back))]
        raise CompositeError(f"Dome.through: a smooth curve through the points turns back near ({r:.4g}, {z:.4g})mm; "
                             "points closer together there, or evener ones", source=source)
    curve[:: n] = pts  # the points themselves, to the last digit
    return [(float(r), float(z)) for r, z in curve]


def _isotensoid(R: float, r0: float) -> list[Point]:
    """The isotensoid's meridian, integrated along its arc by RK4 from (R, 0), axial, to where its tangent is axial
    again just outside r0."""

    def f(state):
        r, _, g = state
        t2 = r0 * r0 / max(r * r - r0 * r0, 1e-12)
        return (-math.sin(g), math.cos(g), 2 * math.cos(g) * (1 - t2 / 2) / r)

    state = (R, 0.0, 0.0)
    pts = [(R, 0.0, 0.0)]
    h0 = R / 1500
    rose = False
    for _ in range(200000):
        r = state[0]
        h = min(h0, max((r - r0) / 8, R * 1e-7))
        k1 = f(state)
        k2 = f(tuple(s + h / 2 * k for s, k in zip(state, k1)))
        k3 = f(tuple(s + h / 2 * k for s, k in zip(state, k2)))
        k4 = f(tuple(s + h * k for s, k in zip(state, k3)))
        nxt = tuple(s + h / 6 * (a + 2 * b + 2 * c + d) for s, a, b, c, d in zip(state, k1, k2, k3, k4))
        rose = rose or nxt[2] > 1e-3
        if (rose and nxt[2] <= 0) or nxt[0] <= r0 * (1 + 1e-6):
            break
        state = nxt
        pts.append((state[0], state[1], state[2]))
    # keep a point every R/600 of arc or 0.005 rad of turning, and the last
    out = [pts[0]]
    for p in pts[1:]:
        if math.dist(p[:2], out[-1][:2]) >= R / 600 or abs(p[2] - out[-1][2]) >= 0.005:
            out.append(p)
    if out[-1] is not pts[-1]:
        out.append(pts[-1])
    return [(r, z) for r, z, _ in out]
