"""Settling a coupling group: finding the values at which every member of a loop agrees with the others (`settle`).

**One sweep** solves each member once, in order, on the coupled values it is given, x, and gives new ones, g(x). The
group has settled when no coupled number moves by more than its facet's `tol`: |g(x) − x| ≤ 1 with every number
measured in its own facet's `tol`. That is the only yardstick here, so a group of temperatures, forces and
displacements takes the same steps whatever units its facets are in.

**The next x** (interface quasi-Newton, IQN-ILS: Degroote, Bathe and Vierendeels, Computers and Structures 87, 2009).
Each sweep shows how the residual answers a change of x. The next x is the one the sweeps so far say brings it to
zero: with r the residual, V the differences of the earlier residuals from it and W those of g, it solves V·c ≈ −r and
takes g + W·c. The first step, with nothing to go by, is `FIRST` of the residual. Nothing asks a member for a
derivative, so an outside program is a member like any other. A fluid as heavy as the part it pushes on (a loop whose
answer to a push is a larger push back) settles too; repeated substitution, however damped, does not settle that.

**A state that would not hold is not an answer.** Quasi-Newton finds any state where the members agree, stable or not. A
loop in which a small push grows by itself (more heat, more resistance, more heat; more bend, more air load, more bend)
has such a state, and nothing real stays in it. So the sweeps' own differences give the loop's gain (the largest real
eigenvalue of dg/dx on the directions seen); where that is near 1 or over, one more sweep pushes the settled state along
it, and a push that comes back larger is refused as a runaway.

Pure Python and numpy: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import replace

import numpy as np

from aicad.analysis.facets import facet_named

FIRST = 0.5  # of the first residual: with one sweep there is nothing to extrapolate from (assumed)
KEEP = 20  # the sweeps a step looks back on
SAME = 1e-3  # a difference that adds less than this share of its own length to the ones before tells nothing new
SUSPECT = 0.8  # a gain over this is measured, not only read off the sweeps
PUSH = 30.0  # how far the settled state is pushed to measure it, in tols


class FacetVector:
    """How a group's coupled values lie in one vector, each number in its facet's `tol`s: two sweeps' vectors compare
    only where their layouts are equal (a value that comes or goes changes it)."""

    def __init__(self, values: dict):
        self.spans, self.rows = [], []
        at = 0
        for f in sorted(values):
            spec = facet_named(f)
            for k in sorted(values[f].values, key=str):
                row = np.asarray(spec.form.flat(values[f].values[k]), float) / spec.tol
                self.spans.append((f, k, at, at + len(row)))
                self.rows.append(row)
                at += len(row)
        self.vector = np.concatenate(self.rows) if self.rows else np.zeros(0)
        self.named = [(f, k, b - a) for f, k, a, b in self.spans]

    def at(self, i: int) -> tuple:
        """`(facet, key)` of the vector's number `i`."""
        return next((f, k) for f, k, a, b in self.spans if a <= i < b)


def shifted(values: dict, layout: FacetVector, to: np.ndarray) -> dict:
    """`values` with their numbers at `to` (a vector of `layout`), each band moved with its value."""
    out = {f: (dict(v.values), dict(v.bands)) for f, v in values.items()}
    for f, k, a, b in layout.spans:
        spec = facet_named(f)
        form, was = spec.form, values[f].values[k]
        new = to[a:b] * spec.tol
        out[f][0][k] = form.like(was, new)
        if k in values[f].bands:
            by = new - np.asarray(form.flat(was), float)
            out[f][1][k] = tuple(form.like(e, np.asarray(form.flat(e), float) + by) for e in values[f].bands[k])
    return {f: replace(v, values=out[f][0], bands=out[f][1]) for f, v in values.items()}


def residual(x: FacetVector, new: FacetVector) -> tuple:
    """`(r, norm, worst)`: how far each number moved (None where a value came or went, whose move is infinite), the
    largest move in tols, and its `(facet, key, move in its unit)`."""
    if x.named != new.named:
        was, now = {(f, k): n for f, k, n in x.named}, {(f, k): n for f, k, n in new.named}
        f, k = min((fk for fk in {*was, *now} if was.get(fk) != now.get(fk)), key=str)
        return None, math.inf, (f, k, math.inf)
    r = new.vector - x.vector
    if not len(r):
        return r, 0.0, None
    i = int(np.argmax(np.abs(r)))
    f, k = new.at(i)
    return r, float(abs(r[i])), (f, k, float(r[i]) * facet_named(f).tol)


def _telling(v: np.ndarray) -> list:
    """The columns of `v`, newest first, that each say something the ones before did not."""
    kept, basis = [], []
    for j in range(v.shape[1]):
        c = v[:, j].copy()
        size = np.linalg.norm(c)
        for _ in range(2):  # twice: once leaves rounding behind
            for b in basis:
                c -= b * (b @ c)
        left = np.linalg.norm(c)
        if size > 0 and left > SAME * size:
            basis.append(c / left)
            kept.append(j)
    return kept


class SweepHistory:
    """The sweeps so far, newest first: each x and the g(x) it gave."""

    def __init__(self):
        self.x, self.g = [], []

    def add(self, x: np.ndarray, g: np.ndarray) -> None:
        self.x, self.g = [x, *self.x][:KEEP + 1], [g, *self.g][:KEEP + 1]

    def _differences(self) -> tuple:
        dx = np.column_stack([x - self.x[0] for x in self.x[1:]])
        dg = np.column_stack([g - self.g[0] for g in self.g[1:]])
        kept = _telling(dg - dx)
        return dx[:, kept], dg[:, kept]

    def step(self) -> np.ndarray:
        """The next x."""
        x, g = self.x[0], self.g[0]
        if len(self.x) < 2:
            return x + FIRST * (g - x)
        dx, dg = self._differences()
        if not dx.shape[1]:
            return x + FIRST * (g - x)
        c = np.linalg.lstsq(dg - dx, x - g, rcond=None)[0]
        return g + dg @ c

    def gain(self) -> tuple:
        """`(gain, direction)`: the largest real eigenvalue of dg/dx on the directions the sweeps moved in, and the
        push it answers (its largest number 1); `(0, None)` with too few sweeps to say."""
        if len(self.x) < 2:
            return 0.0, None
        dx, dg = self._differences()
        if not dx.shape[1]:
            return 0.0, None
        q, _ = np.linalg.qr(dx)
        # dg/dx, on and into the span of the pushes made
        small = np.linalg.lstsq((q.T @ dx).T, (q.T @ dg).T, rcond=None)[0].T
        values, vectors = np.linalg.eig(small)
        real = np.abs(values.imag) <= 1e-6 * (1 + np.abs(values.real))
        if not real.any():
            return 0.0, None
        i = max(np.flatnonzero(real), key=lambda i: values[i].real)
        way = q @ vectors[:, i].real
        return float(values[i].real), way / np.abs(way).max()


def came_back(push: np.ndarray, answer: np.ndarray) -> float:
    """How much of `push` the loop gives back: over 1, a push grows by itself."""
    return float(push @ answer / (push @ push))
