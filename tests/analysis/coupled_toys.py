"""Toy coupled networks for the P7 tests (analysis layer spec §2.4): scratch facets with a `tol`, and a plugin that
writes `a·mix(reads) + c·tanh(reads) + b` per part, so a loop of them has a gain the test sets, and a Newton solve of
the same map is the reference the Gauss-Seidel result is held to."""
from contextlib import contextmanager
from dataclasses import dataclass
from typing import ClassVar

import numpy as np

from aicad.analysis import FACETS, Backbone, Coupled, Facet, FacetValue, PartKey

PARTS = (PartKey("r.a"), PartKey("r.b"), PartKey("r.c"))
BONE = Backbone({"part": list(PARTS)})
TOL = 1e-4


@contextmanager
def scratch(names, tol: float = TOL):
    """Scratch scalar facets `names` per part, each with `tol`, in the registry for the block."""
    added = [n for n in names if n not in FACETS]
    for n in added:
        FACETS[n] = Facet(n, ("part",), "1", tol=tol)
    try:
        yield
    finally:
        for n in added:
            FACETS.pop(n, None)


@dataclass(frozen=True)
class Link:
    """Writes `out` = `a`·M·x + `c`·tanh(x) + `b` per part, x its one read (`inp`, `Coupled` when `coupled`), M a
    fixed 3x3 mix given as a tuple of rows (so the coupling is vector, not per part)."""

    name: str
    inp: str
    out: str
    a: float
    b: float = 0.0
    c: float = 0.0
    mix: tuple = ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    coupled: bool = False
    source: str | None = None
    version: ClassVar[int] = 1

    @property
    def reads(self) -> tuple:
        return (Coupled(self.inp, why="a toy loop") if self.coupled else self.inp,)

    @property
    def writes(self) -> tuple:
        return (self.out,)

    def apply(self, x: np.ndarray) -> np.ndarray:
        return self.a * np.asarray(self.mix) @ x + self.c * np.tanh(x) + self.b

    def solve(self, view):
        got = view.read(self.inp)
        x = np.array([got.values.get(p, 0.0) for p in PARTS])
        y = self.apply(x)
        return {self.out: FacetValue({p: float(v) for p, v in zip(PARTS, y)}, self.name)}


@dataclass(frozen=True)
class Start:
    """A fallback-shaped seed: writes `facet` as `value` per part, reading nothing."""

    facet: str
    value: float
    name: str = "toy.start"
    source: str | None = None
    version: ClassVar[int] = 1
    reads: ClassVar[tuple] = ()

    @property
    def writes(self) -> tuple:
        return (self.facet,)

    def solve(self, view):
        return {self.facet: FacetValue({p: self.value for p in PARTS}, self.name)}


def ring(links) -> callable:
    """The loop's map on the coupled facet (the first link's read): each link applied in turn."""
    def g(x):
        for link in links:
            x = link.apply(x)
        return x
    return g


def newton(g, x0, steps: int = 60) -> np.ndarray:
    """The fixed point of `g` by Newton on g(x) − x, its Jacobian by central differences."""
    x = np.array(x0, dtype=float)
    for _ in range(steps):
        f = g(x) - x
        if np.max(np.abs(f)) < 1e-13:
            break
        jac = np.empty((len(x), len(x)))
        for j in range(len(x)):
            h = 1e-7 * max(1.0, abs(x[j]))
            e = np.zeros(len(x))
            e[j] = h
            jac[:, j] = ((g(x + e) - (x + e)) - (g(x - e) - (x - e))) / (2 * h)
        x = x - np.linalg.solve(jac, f)
    return x


def sweeps(value: FacetValue) -> int:
    """The sweeps a converged group took, from its "coupled" input."""
    said = next(i for i in value.assumed if i.name == "coupled")
    return int(said.value.split(": ")[1].split(" sweep")[0])
