"""The angles a propeller's sections work at, against those they stand at, because its blades are wide: `aicad.kits.aero.wing_surface` solved for a blade
that turns, its wake a plain helix that sinks at the speed the momentum theory gives.

SI units. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from functools import lru_cache, partial

import numpy as np

from aicad.kits.aero.wing_surface import Lattice, VortexSheet

ALONG, ACROSS = 18, 3  # panels along the blade, and across it: twice as many move no answer by a hundredth of the lift
SPIN = 100.0  # rad/s: the answer is the same at any speed
BACK = np.radians(np.r_[np.arange(0, 60, 6), np.arange(60, 1441, 20)])  # how far back along the wake its corners are


def _turned(angle: float, points) -> np.ndarray:
    c, s = math.cos(angle), math.sin(angle)
    x, y, z = np.moveaxis(points, -1, 0)
    return np.stack([x * c - y * s, x * s + y * c, z], axis=-1)


def _lattice(blade) -> Lattice:
    """`blade` along x, turning counter-clockwise about z with its leading edge ahead."""
    hub, tip = blade.hub / 2000, blade.diameter / 2000
    edges = hub + (tip - hub) * (1 - np.cos(np.linspace(0, math.pi, ALONG + 1))) / 2
    r = (edges[1:] + edges[:-1]) / 2
    chord, pitch, *_ = blade.at(r * 1000)
    slope = blade.blades * chord / 1000 / (8 * r)  # of sections that lift 2 pi a radian
    pushed = np.sqrt(slope**2 + 2 * slope * np.maximum(pitch - blade.zero_lift(r * 1000), 0)) - slope
    sinks = SPIN * float(np.average(r * pushed, weights=r * np.diff(edges)))

    def surface(r, share) -> np.ndarray:
        chord, pitch, *_ = blade.at(r * 1000)
        back, up = (share - 0.25) * chord / 1000, blade.mean_line(r * 1000, share) * chord / 1000
        return np.stack([r, -back * np.cos(pitch) - up * np.sin(pitch), up * np.cos(pitch) - back * np.sin(pitch)], axis=-1)

    def met(points) -> np.ndarray:
        return SPIN * np.stack([points[:, 1], -points[:, 0], np.zeros(len(points))], axis=1)

    def wake(tail) -> np.ndarray:
        reach, start = np.hypot(tail[:, 0], tail[:, 1])[:, None], np.arctan2(tail[:, 1], tail[:, 0])[:, None]
        return np.stack([reach * np.cos(start - BACK), reach * np.sin(start - BACK), tail[:, 2:] - sinks * BACK / SPIN], axis=-1)
    return Lattice((VortexSheet(surface, edges),), met, wake,
                   tuple((partial(_turned, 2 * math.pi * k / blade.blades), 1.0) for k in range(blade.blades)))


@lru_cache(maxsize=256)
def _solved(blade) -> tuple:
    lattice = _lattice(blade)
    r = lattice.sheets[0].middles * 1000
    return r, *lattice.works(ACROSS, blade.zero_lift(r))


def works(blade, r) -> tuple:
    """`(kept, raised)` at the radii `r` (mm) of `blade` (`BladeShape`): `Lattice.works`."""
    at, kept, raised = _solved(blade)
    return np.interp(r, at, kept), np.interp(r, at, raised)


__all__ = ["works"]
