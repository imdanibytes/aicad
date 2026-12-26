"""Wings solved as surfaces, any number of them together, each in the others' air: a lattice of vortices over each one's mean surface with
its wake behind it (Katz and Plotkin, Low-Speed Aerodynamics, 2nd ed., section 12.3), without viscosity. Nothing in it is fitted.

`Lattice.works` says how much of its lift a wing loses by being wide. Sums that take a wing section by section hold each at the one angle
the air meets its quarter chord at. The air a wide wing pushes down is still turning under it, so the rest of its width meets it flatter:
the section works as if it stood finer.

It knows of nothing that has wings. SI units. Pure Python: never imports OCP or `aicad.kernel`."""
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
class VortexSheet:
    """A wing's mean surface. `surface(s, share)`: its points `(n, 3)` at the places `s` along the span, a `share` of the chord behind
    the leading edge. `edges`: the places its panels meet at; `middles`: where each is held, halfway unless said. Edges closer towards
    the ends as a cosine's are settle on the answer several times sooner held halfway in its angle."""

    surface: Callable
    edges: np.ndarray
    middles: np.ndarray = None

    def __post_init__(self):
        if self.middles is None:
            object.__setattr__(self, "middles", (self.edges[1:] + self.edges[:-1]) / 2)

    def rows(self, shares) -> np.ndarray:
        """`(shares, edges, 3)`: its lines along the span at each of `shares` of the chord."""
        return np.stack([self.surface(self.edges, x) for x in shares])

    def across(self, share: float, step: float) -> np.ndarray:
        """From the leading edge back, at the middles."""
        return self.surface(self.middles, share + step) - self.surface(self.middles, share - step)


@dataclass(frozen=True)
class Lattice:
    """`sheets` solved together, each in the others' air. `met(points)`: the air's speed there, the sheets' own push left out.
    `wake(tail)`: the lines `(edges, points, 3)` that leave the points `tail` of a trailing edge. `copies`: `(place, sign)` of what
    works beside the sheets with `sign` times their strength, `place` a function that puts points on it, the sheets themselves first:
    the other blades of a wheel, or the images that keep the air out of a round body."""

    sheets: tuple
    met: Callable
    wake: Callable
    copies: tuple = ((lambda points: points, 1.0),)

    def influence(self, points, lines, own: bool = True) -> np.ndarray:
        """`(points, vortices, 3)`: the air's speed at `points` from a vortex of strength 1 on each stretch of each of a sheet's `lines`
        but the last, the trailing edge, with the two sides that run back from it and on into the wake. Without `own`, less the stretch
        itself on that sheet, which a section's own lift already counts."""
        wake = self.wake(lines[-1])
        out = np.zeros((len(points), len(lines) - 1, lines.shape[1] - 1, 3))
        for n, (placed, sign) in enumerate(self.copies):
            grid = placed(lines)
            shed = np.stack([_pushed(points, w[:-1], w[1:]).sum(axis=1) for w in placed(wake)], axis=1)
            for i in reversed(range(len(lines) - 1)):
                shed = shed + _pushed(points, grid[i], grid[i + 1])
                out[:, i] += sign * (shed[:, 1:] - shed[:, :-1] + (_pushed(points, grid[i, :-1], grid[i, 1:]) if own or n else 0))
        return out.reshape(len(points), -1, 3)

    def rings(self, across: int) -> list:
        """Each sheet's lines, with `across` panels over the chord: where its vortices lie, and its trailing edge."""
        return [s.rows([(i + 0.25) / across for i in range(across)] + [1.0]) for s in self.sheets]

    def strengths(self, across: int) -> list:
        """The circulation (m²/s) of each vortex of each sheet, `(across, middles)`, with `across` panels over the chord."""
        held, step = [(i + 0.75) / across for i in range(across)], [SMALL * np.ptp(s.edges) for s in self.sheets]
        at = np.concatenate([s.surface(s.middles, x) for s in self.sheets for x in held])
        along = np.concatenate([s.surface(s.middles + d, x) - s.surface(s.middles - d, x) for s, d in zip(self.sheets, step) for x in held])
        normal = np.cross(along, np.concatenate([s.across(x, SMALL) for s in self.sheets for x in held]))
        through = np.concatenate([np.einsum("ijk,ik->ij", self.influence(at, lines), normal) for lines in self.rings(across)], axis=1)
        solved = np.linalg.solve(through, -(self.met(at) * normal).sum(axis=1))
        ends = np.cumsum([across * len(s.middles) for s in self.sheets])
        return [part.reshape(across, -1) for part in np.split(solved, ends[:-1])]

    def works(self, across: int, none) -> tuple:
        """Of the one sheet it has, `(kept, raised)` at each middle. Where being wide costs a section lift, it works at the share `kept` of
        the angle it stands at, 1 elsewhere. Where the rest of the wing blows up under it instead, as near the middle of one that turns, it
        works `raised` (rad) coarser for each unit of the whole wing's lift coefficient (`mean_lift`), 0 elsewhere. `none`: the angles (rad)
        from the chord the sections lift nothing at; both kinds of angle are from there."""
        [sheet], [strength] = self.sheets, self.strengths(across)
        strength = strength.sum(axis=0)
        quarter, line = sheet.surface(sheet.middles, 0.25), sheet.rows((0.25, 1.0))
        air = self.met(quarter) + np.einsum("ijk,j->ik", self.influence(quarter, line, own=False), strength)
        back = sheet.across(0.5, 0.5)
        chord = np.linalg.norm(back, axis=1)
        out = np.diff(line[0], axis=0)
        out /= np.linalg.norm(out, axis=1, keepdims=True)
        air = air - (air * out).sum(axis=1, keepdims=True) * out  # along the span the air does nothing
        stands = np.arctan2((np.cross(air, back) * out).sum(axis=1), (back * air).sum(axis=1)) - none
        speed = np.linalg.norm(air, axis=1)
        lift = 2 * strength / (speed * chord)
        at = np.arcsin(np.clip(lift / (2 * math.pi), -1, 1))
        costs = stands > at
        kept = np.where(costs, np.maximum(at, 0) / np.where(costs, stands, 1), 1.0)
        return kept, np.where(costs, 0.0, at - stands) / mean_lift(lift, speed, chord * np.diff(sheet.edges))


__all__ = ["Lattice", "VortexSheet", "mean_lift"]
