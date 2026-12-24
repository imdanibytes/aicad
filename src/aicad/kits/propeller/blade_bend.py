"""How a turning blade bends, twists and vibrates, and the stress in it: a twisted beam fast at the hub, pulled taut by its own
spin.

Each ring's section is the blade's own outline. The beam bends both ways at once (its stiff way turns with its pitch), the
spin's pull holds it straight, and its fibres carry both. In torsion the spin flattens the blade's pitch (its leading and
trailing edges are thrown outward), the pull unwinds its twist, and the air pushes on it ahead of its centroid. A blade that
unwinds shortens along its edges, which stiffens it and leaves the pull to its middle. The blade is
solid and of one material, alike in every direction; the corner where it meets the hub is not read.

SI units. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

import numpy as np
from scipy.linalg import eigh

from aicad.kits.propeller.blade_air import Blown, rings_of
from aicad.kits.propeller.blade_sections import fourth, polygon

GAUSS = ((0.5 - math.sqrt(0.15), 5 / 18), (0.5, 8 / 18), (0.5 + math.sqrt(0.15), 5 / 18))  # along an element, and its weight


@dataclass(frozen=True)
class Matter:
    """A blade's material: `modulus` (Pa), `density` (kg/m³) and `poisson`."""

    modulus: float
    density: float
    poisson: float


@dataclass(eq=False)
class BladeBeam:
    """A blade's sections at its rings (`radii`, `widths`, m): `area` (m²), `second` (rings, 3) the integrals of t², tz and z² (m⁴; t along
    the turn, z along the thrust), `wind` its torsion constant (m⁴), `points` its outline (rings, n, 2), `slope`, how its pitch
    changes along it (rad/m), and `edges`, how much further its edges lie from its centroid than all of it does (m⁶)."""

    radii: np.ndarray
    widths: np.ndarray
    area: np.ndarray
    second: np.ndarray
    wind: np.ndarray
    points: np.ndarray
    slope: np.ndarray
    edges: np.ndarray

    @classmethod
    def of(cls, blade) -> "BladeBeam":
        r, dr = rings_of(blade)
        points = np.array([blade.section(x * 1000) for x in r]) / 1000
        area, second = zip(*((a, s) for a, _, s in map(polygon, points)))
        area, second = np.array(area), np.array(second)
        chord, pitch, _, _ = blade.at(r * 1000)
        middle, half = (second[:, 0] + second[:, 2]) / 2, np.hypot((second[:, 0] - second[:, 2]) / 2, second[:, 1])
        thin = middle - half
        wind = 4 * thin / (1 + 16 * thin / (area * (chord / 1000) ** 2))  # Roark: a slender solid section
        return cls(r, dr, area, second, wind, points, np.gradient(pitch, r),
                   np.array([fourth(p) for p in points]) - (second[:, 0] + second[:, 2]) ** 2 / area)

    def mass(self, matter: Matter) -> float:
        return float((self.area * self.widths).sum() * matter.density)


def _outboard(values, widths) -> np.ndarray:
    """At each ring's middle, the sum of `values` (per metre) from there to the tip."""
    whole = values * widths
    return whole[::-1].cumsum()[::-1] - whole / 2


def twisted(beam: BladeBeam, blown: Blown, rpm: float, matter: Matter) -> tuple:
    """`(turned, rate)`: how far each ring turns nose up (rad) under `blown`'s air and the spin at `rpm`, and how fast that
    grows along the blade (rad/m)."""
    spin = (rpm * math.pi / 30) ** 2
    pull = _outboard(matter.density * beam.area * spin * beam.radii, beam.widths)
    turns = _outboard(blown.twists - matter.density * spin * beam.second[:, 1], beam.widths)
    taut = pull * (beam.second[:, 0] + beam.second[:, 2]) / beam.area
    shear = matter.modulus / (2 * (1 + matter.poisson))
    rate = (turns - taut * beam.slope) / (shear * beam.wind + taut + matter.modulus * beam.slope**2 * beam.edges)
    return np.cumsum(rate * beam.widths) - rate * beam.widths / 2, rate


@dataclass(eq=False)
class Bent:
    """`stress` (Pa), the highest along the blade, at the radius `at` (m); `moves` (m), its tip along the thrust; `pull` (Pa), the
    spin's share of the stress there; `modes` (Hz), its slowest three at this speed."""

    stress: float
    at: float
    moves: float
    pull: float
    modes: tuple


def _shapes(length: float, x: float) -> tuple:
    """A Hermite element's `(shape, slope, curvature)` at the share `x` of its `length`."""
    h = length
    return (np.array([1 - 3 * x**2 + 2 * x**3, h * (x - 2 * x**2 + x**3), 3 * x**2 - 2 * x**3, h * (x**3 - x**2)]),
            np.array([(6 * x**2 - 6 * x) / h, 1 - 4 * x + 3 * x**2, (6 * x - 6 * x**2) / h, 3 * x**2 - 2 * x]),
            np.array([(12 * x - 6) / h**2, (6 * x - 4) / h, (6 - 12 * x) / h**2, (6 * x - 2) / h]))


def bent(beam: BladeBeam, blown: Blown, rpm: float, matter: Matter) -> Bent:
    """`beam` of `matter` under `blown`'s air, turning at `rpm`."""
    _, rate = twisted(beam, blown, rpm, matter)
    spin = (rpm * math.pi / 30) ** 2
    n = len(beam.radii)
    pulls = _outboard(matter.density * beam.area * spin * beam.radii, beam.widths)
    stiff, heavy, load = np.zeros((4 * n + 4,) * 2), np.zeros((4 * n + 4,) * 2), np.zeros(4 * n + 4)
    ways = (np.array([0, 1, 4, 5]), np.array([2, 3, 6, 7]))  # an element's freedoms along the turn, and along the thrust
    for e in range(n):
        length, tt, tz, zz = beam.widths[e], *beam.second[e]
        at = 4 * e + np.arange(8)
        line = matter.density * beam.area[e]
        for x, weight in GAUSS:
            shape, slope, curve = _shapes(length, x)
            w = weight * length
            for i, j, bend in ((0, 0, tt), (0, 1, tz), (1, 0, tz), (1, 1, zz)):
                stiff[np.ix_(at[ways[i]], at[ways[j]])] += w * matter.modulus * bend * np.outer(curve, curve)
            for i, across in ((0, -blown.drags[e]), (1, blown.lifts[e])):
                own = np.ix_(at[ways[i]], at[ways[i]])
                stiff[own] += w * pulls[e] * np.outer(slope, slope) - (w * line * spin * np.outer(shape, shape) if i == 0 else 0)
                heavy[own] += w * line * np.outer(shape, shape)
                load[at[ways[i]]] += w * across * shape
    stiff, heavy, load = stiff[4:, 4:], heavy[4:, 4:], load[4:]  # fast at the hub
    moves = np.concatenate([np.zeros(4), np.linalg.solve(stiff, load)])
    worst = (0.0, 0.0, 0.0)
    for e in range(n):
        own = moves[4 * e:4 * e + 8]
        for x in (0.0, 0.5, 1.0) if e == 0 else (0.5,):
            curve = _shapes(beam.widths[e], x)[2]
            t, z = beam.points[e].T
            straight = pulls[e] / beam.area[e]
            level = (beam.second[e, 0] + beam.second[e, 2]) / beam.area[e]
            unwound = matter.modulus * beam.slope[e] * rate[e] * (t * t + z * z - level)
            fibres = np.abs(straight + unwound - matter.modulus * (t * (curve @ own[ways[0]]) + z * (curve @ own[ways[1]])))
            if fibres.max() > worst[0]:
                worst = float(fibres.max()), float(beam.radii[e] + (x - 0.5) * beam.widths[e]), float(straight)
    square = eigh(stiff, heavy, eigvals_only=True, subset_by_index=(0, 2))
    return Bent(worst[0], worst[1], float(moves[-2]), worst[2], tuple(float(math.sqrt(max(v, 0.0)) / (2 * math.pi)) for v in square))


__all__ = ["Bent", "BladeBeam", "Matter", "bent", "twisted"]
