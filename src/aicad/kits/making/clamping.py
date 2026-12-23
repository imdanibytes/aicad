"""Whether what holds a part keeps it still while it is cut: the contacts under Coulomb friction as a linear program.

Each contact is a point, the normal it presses the part along, and its friction. A clamp's contacts share the force it
is tightened to; a rest's or a fixed jaw's take what balance asks of them. The factor `margin` returns is the most the
cutting force can grow, along its own line, before no set of contact forces inside the friction cones balances it.
That answers "can it stay", the best the contacts could do together: a stiff part on many contacts may slip at one
of them sooner, which is why a check asks for a factor over 1. The cones are read as pyramids drawn inside them, so
friction is never overstated.

Pure Python: numpy and scipy, never OCP."""
import math
from dataclasses import dataclass

import numpy as np
from scipy.optimize import linprog

SIDES = 8  # of the pyramid each friction cone is read as
MOST = 1e4  # a factor past this reads as this


@dataclass(frozen=True)
class PressPoint:
    """A place something touches the part: at `point`, pressing along `n` (into the part), with friction `mu`. `clamp`: the
    clamp whose force it carries a share of (None: a rest or a stop, which pushes back as needed)."""

    point: tuple
    n: tuple
    mu: float
    clamp: str | None = None


def _wrench(force, at, about) -> np.ndarray:
    return np.concatenate([force, np.cross(np.asarray(at, float) - about, force)])


def _pyramid(contact: PressPoint) -> np.ndarray:
    """The edges of the contact's friction pyramid, each with 1N of normal force."""
    n = np.asarray(contact.n, float)
    a = np.cross(n, (1.0, 0.0, 0.0) if abs(n[0]) < 0.9 else (0.0, 1.0, 0.0))
    a /= np.linalg.norm(a)
    b = np.cross(n, a)
    turns = [2 * math.pi * k / SIDES for k in range(SIDES)]
    return np.array([n + contact.mu * (math.cos(t) * a + math.sin(t) * b) for t in turns])


class Clamping:
    """A part held at `contacts`, each named clamp tightened to its force in `clamps` (N), with the part's `weight` (a
    force vector, N) at `centre`."""

    def __init__(self, contacts: list, clamps: dict, weight=(0.0, 0.0, 0.0), centre=(0.0, 0.0, 0.0)):
        self.about = np.asarray(centre, float)
        self.scale = max([float(np.linalg.norm(np.asarray(c.point) - self.about)) for c in contacts] + [1.0])
        cols, share = [], {k: [] for k in clamps}
        for c in contacts:
            for f in _pyramid(c):
                if c.clamp is not None:
                    share[c.clamp].append(len(cols))
                cols.append(self._scaled(_wrench(f, c.point, self.about)))
        self.a = np.array(cols).T if cols else np.zeros((6, 0))
        self.held = self._scaled(_wrench(np.asarray(weight, float), centre, self.about))
        self.rows, self.forces = [], []
        for name, where in share.items():
            row = np.zeros(self.a.shape[1] + 1)
            row[where] = 1.0  # each edge carries 1N of normal force a unit
            self.rows.append(row)
            self.forces.append(clamps[name])

    def _scaled(self, w) -> np.ndarray:
        w[3:] /= self.scale
        return w

    def margin(self, force, at) -> float:
        """How many times `force` (N, on the part) at the point `at` the hold can balance: 0 when it can't hold the part
        even with no cut."""
        load = self._scaled(_wrench(np.asarray(force, float), at, self.about))
        n = self.a.shape[1]
        if n == 0:
            return 0.0
        eq = np.vstack([np.hstack([self.a, load[:, None]]), *self.rows]) if self.rows else np.hstack(
            [self.a, load[:, None]])
        got = linprog(np.r_[np.zeros(n), -1.0], A_eq=eq, b_eq=np.r_[-self.held, self.forces],
                      bounds=[(0, None)] * n + [(0, MOST)], method="highs")
        return float(got.x[-1]) if got.status == 0 else 0.0
