"""How much of its lift a wing loses by being wide, for any wing: a propeller's blade, or one that flies straight.

Sums that take a wing section by section hold each at the one angle the air meets its quarter chord at. The air a wide wing
pushes down is still turning under it, so the rest of its width meets it flatter: the section works as if it stood finer. Here the
wing is solved once as a surface, a lattice of vortices over its mean surface with its wake behind it (Katz and Plotkin,
Low-Speed Aerodynamics, 2nd ed., section 12.3), without viscosity. What its sections then lift, against what a section lifts in
the air at its quarter chord, says how much finer they work. Nothing in it is fitted.

It knows of no propeller. SI units. Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass
from typing import Callable

import numpy as np

SMALL = 1e-4  # of the chord, and of the span: over which the surface's slopes are read


def _pushed(at, starts, ends) -> np.ndarray:
    """`(points, vortices, 3)`: the air's speed at each point from each straight vortex of strength 1."""
    a, b = at[:, None] - starts[None], at[:, None] - ends[None]
    la, lb = np.linalg.norm(a, axis=-1), np.linalg.norm(b, axis=-1)
    under = la * lb * (la * lb + (a * b).sum(axis=-1))
    return np.cross(a, b) * ((la + lb) / (4 * math.pi * np.maximum(under, 1e-18)))[..., None]


def mean_lift(lift, speed, area) -> float:
    """A wing's lift coefficient, from those of its sections, the speeds they meet the air at and their areas."""
    return float((lift * speed**2 * area).sum() / (speed**2 * area).sum())


@dataclass(frozen=True)
class Wing:
    """`surface(s, share)`: the points `(n, 3)` of the mean surface at the places `s` along the span, a `share` of the chord behind
    the leading edge. `edges`: the places its panels meet at. `met(points)`: the air's speed there, the wing's own push left out.
    `wake(tail)`: the lines `(edges, points, 3)` that leave the points `tail` of the trailing edge. `copies`: functions that place
    points on each wing alike that works beside this one, itself first."""

    surface: Callable
    edges: np.ndarray
    met: Callable
    wake: Callable
    copies: tuple = (lambda points: points,)

    @property
    def middles(self) -> np.ndarray:
        return (self.edges[1:] + self.edges[:-1]) / 2

    def _influence(self, points, lines, own: bool = True) -> np.ndarray:
        """`(points, vortices, 3)`: the air's speed at `points` from a vortex of strength 1 on each stretch of each of `lines` but
        the last, the trailing edge, with the two sides that run back from it and on into the wake. Without `own`, less the stretch
        itself on this wing, which a section's own lift already counts."""
        wake = self.wake(lines[-1])
        out = np.zeros((len(points), len(lines) - 1, lines.shape[1] - 1, 3))
        for n, placed in enumerate(self.copies):
            grid = placed(lines)
            shed = np.stack([_pushed(points, w[:-1], w[1:]).sum(axis=1) for w in placed(wake)], axis=1)
            for i in reversed(range(len(lines) - 1)):
                shed = shed + _pushed(points, grid[i], grid[i + 1])
                out[:, i] += shed[:, 1:] - shed[:, :-1] + (_pushed(points, grid[i, :-1], grid[i, 1:]) if own or n else 0)
        return out.reshape(len(points), -1, 3)

    def _across(self, share: float, step: float) -> np.ndarray:
        """From the leading edge back, at the middles."""
        return self.surface(self.middles, share + step) - self.surface(self.middles, share - step)

    def strengths(self, across: int) -> np.ndarray:
        """The circulation (m²/s) round each stretch of the span, with `across` panels over the chord."""
        held = [(i + 0.75) / across for i in range(across)]
        at = np.concatenate([self.surface(self.middles, x) for x in held])
        step = SMALL * np.ptp(self.edges)
        along = np.concatenate([self.surface(self.middles + step, x) - self.surface(self.middles - step, x) for x in held])
        normal = np.cross(along, np.concatenate([self._across(x, SMALL) for x in held]))
        lattice = np.stack([self.surface(self.edges, x) for x in [(i + 0.25) / across for i in range(across)] + [1.0]])
        through = np.einsum("ijk,ik->ij", self._influence(at, lattice), normal)
        return np.linalg.solve(through, -(self.met(at) * normal).sum(axis=1)).reshape(across, -1).sum(axis=0)

    def works(self, across: int, none) -> tuple:
        """`(kept, raised)` at each middle. Where being wide costs a section lift, it works at the share `kept` of the angle it stands
        at, 1 elsewhere. Where the rest of the wing blows up under it instead, as near the middle of one that turns, it works `raised` (rad)
        coarser for each unit of the whole wing's lift coefficient (`mean_lift`), 0 elsewhere. `none`: the angles (rad) from the
        chord the sections lift nothing at; both kinds of angle are from there."""
        strength = self.strengths(across)
        quarter = self.surface(self.middles, 0.25)
        line = np.stack([self.surface(self.edges, x) for x in (0.25, 1.0)])
        air = self.met(quarter) + np.einsum("ijk,j->ik", self._influence(quarter, line, own=False), strength)
        back = self._across(0.5, 0.5)
        chord = np.linalg.norm(back, axis=1)
        out = self.surface(self.edges[1:], 0.25) - self.surface(self.edges[:-1], 0.25)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        air = air - (air * out).sum(axis=1, keepdims=True) * out  # along the span the air does nothing
        stands = np.arctan2((np.cross(air, back) * out).sum(axis=1), (back * air).sum(axis=1)) - none
        speed = np.linalg.norm(air, axis=1)
        lift = 2 * strength / (speed * chord)
        at = np.arcsin(np.clip(lift / (2 * math.pi), -1, 1))
        costs = stands > at
        kept = np.where(costs, np.maximum(at, 0) / np.where(costs, stands, 1), 1.0)
        return kept, np.where(costs, 0.0, at - stands) / mean_lift(lift, speed, chord * np.diff(self.edges))


__all__ = ["Wing", "mean_lift"]
