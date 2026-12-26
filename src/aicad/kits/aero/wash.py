"""What stands in the air a propeller drives: how hard that air pushes on it, and how much it eases the blades.

`Wash` is how a part says it drives air. Under it the air speeds up as under a ring of vortices, by `1 + sinks` where `sinks = z / hypot(z, R)` at a
depth z, and narrows to keep its flow (Johnson, Helicopter Theory, chapter 2). A thing in it is pushed by a bar's drag over its shadow, 1.2 for a round
one and 2.0 for a flat top with sharp edges (Hoerner, Fluid-Dynamic Drag, chapter 3), between them by how flat its top is. The air leaves with the
momentum the blades give it less what the thing takes, so it goes slower through the blades and they lift more, by a part of that push that fades with
the depth as `1 - sinks`.

Held against the wing of a V-22 under its rotor and five drones (`tests/aero/test_wash.py`). Left out: propellers beside each other, the swirl, what
stands above the propeller, a wind. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass

import numpy as np

from aicad.core.graph import ModelError

ROUND, FLAT = 1.2, 2.0  # the drag coefficients of a bar across the air
ROUND_TOP = math.pi / 4  # how far up a round bar's top faces, the mean over its width
BINS = 24  # over the propeller's radius


@dataclass(frozen=True)
class Wash:
    """The air a part drives along its axis. `radius` (mm) of the blades, `at` the middle of their disc and `along` the way the air goes, both in the
    part's own axes."""

    radius: float
    at: tuple = (0.0, 0.0, 0.0)
    along: tuple = (0.0, 0.0, -1.0)

    def __post_init__(self):
        if not self.radius > 0 or not np.linalg.norm(self.along) > 0:
            raise ModelError("an aero.Wash takes a radius over 0mm and the way its air goes", code="bad-feature-args")

    def box(self) -> tuple:
        """`(low corner, high corner)` of its disc, mm in the part's own axes."""
        along = np.array(self.along, float) / np.linalg.norm(self.along)
        reach = self.radius * np.sqrt(np.maximum(1 - along**2, 0))
        return self.at - reach, self.at + reach


@dataclass(frozen=True, eq=False)
class Standing:
    """What stands in a wash, ring by ring over the propeller's radius, both over 2 rho v², v the air's speed through that ring: `takes`, how hard the
    air pushes on it, and `eases`, how much of that the blades feel."""

    middles: np.ndarray  # shares of the propeller's radius
    takes: np.ndarray
    eases: np.ndarray

    def at(self, shares) -> tuple:
        """`(takes, eases)` at `shares` of the propeller's radius."""
        return np.interp(shares, self.middles, self.takes), np.interp(shares, self.middles, self.eases)


def standing(radius: float, out, depths, facing, area: float) -> Standing:
    """`Standing` of the shadow made of small patches, each `area`: `out` from the axis and `depths` under a propeller of `radius`, all in one unit;
    `facing`, how far up its top faces there, 0 to 1."""
    sinks = depths / np.hypot(depths, radius)
    from_ring = out * np.sqrt(1 + sinks) / radius  # the ring its air came through
    edges = np.linspace(0, 1, BINS + 1)
    ring = math.pi * radius**2 * np.diff(edges**2)

    def summed(what) -> np.ndarray:
        return np.histogram(from_ring, edges, weights=what)[0]
    push = (1 + sinks) ** 2 * area
    whole = summed(push)
    flat = np.clip((summed(push * facing) / np.maximum(whole, 1e-12) - ROUND_TOP) / (1 - ROUND_TOP), 0, 1)
    drag = (ROUND + (FLAT - ROUND) * flat) / 4 / ring
    return Standing((edges[1:] + edges[:-1]) / 2, drag * whole, drag * summed(push * (1 - sinks)))


__all__ = ["Standing", "Wash", "standing"]
