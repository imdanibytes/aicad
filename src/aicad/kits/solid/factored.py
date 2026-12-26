"""A stiffness matrix factored whole (Cholesky), so that a solve is exact however thin the walls: the multigrid of
`solving` slows down without end as an element grows wide for its thickness. The points are taken out in the order of a
nested dissection, cut where the mesh is narrowest, and each cut's block is dense: LAPACK does the work. It costs little on
sheets and ribs, whose cuts are short, and too much on a thick block (`CutOrder.memory`, known before a number is factored)."""
from dataclasses import dataclass

import numpy as np
import scipy.sparse as sp
from scipy.linalg.blas import dsyrk, dtrsm
from scipy.linalg.lapack import dpotrf, dtrtri
from threadpoolctl import threadpool_limits

from aicad.analysis.elements import NotSolved
from aicad.strength.frame import usable_cores

LEAF = 48  # points no longer cut
LARGE = 1e9  # bytes: in a smaller factor's blocks more threads only get in each other's way
SHARES = (0.42, 0.46, 0.5, 0.54, 0.58)  # of the points on one side, tried for the narrowest cut


class NotStiff(NotSolved):
    """The matrix gives way in some direction: it is not positive definite."""


@dataclass(eq=False)
class Front:
    """The points `lo` to `hi` of the order, taken out together once the fronts `kids` are, and the later ones `around`
    that they push on."""

    lo: int
    hi: int
    kids: tuple
    around: np.ndarray | None = None

    def spread(self) -> np.ndarray:
        return _freedoms(self.around)


def _freedoms(points: np.ndarray) -> np.ndarray:
    return (3 * points[:, None] + np.arange(3)).ravel()


class CutOrder:
    """The order `points` are taken out in, for any matrix with the pattern of `k` (3 by 3 blocks, sorted)."""

    def __init__(self, points: np.ndarray, k: sp.bsr_matrix):
        n = len(points)
        self._near = sp.csr_matrix((np.ones(len(k.indices), np.int8), k.indices, k.indptr), (n, n))
        self._points, self._side = points, np.zeros(n, bool)
        self.order, self.fronts = np.empty(n, int), []
        self._cut(np.arange(n), 0)
        near = self._near[self.order][:, self.order].tocsr()
        entries = 0
        for f in self.fronts:
            met = np.concatenate([near.indices[near.indptr[f.lo]:near.indptr[f.hi]], *(self.fronts[c].around for c in f.kids)])
            f.around = np.unique(met[met >= f.hi])
            entries += 9 * (f.hi - f.lo) * (f.hi - f.lo + len(f.around))
        self.memory = 8 * entries  # bytes the factor takes
        del self._near, self._side

    def _cut(self, some: np.ndarray, at: int) -> int:
        """The points `some` ordered from place `at` on, two sides and then what parts them; their front's number."""
        halves = None if len(some) <= LEAF else self._narrowest(some)
        if halves is None:
            self.order[at:at + len(some)] = some
            self.fronts.append(Front(at, at + len(some), ()))
            return len(self.fronts) - 1
        low, high, between = halves
        kids = (self._cut(low, at), self._cut(high, at + len(low)))
        top = at + len(low) + len(high)
        self.order[top:top + len(between)] = between
        self.fronts.append(Front(top, top + len(between), kids))
        return len(self.fronts) - 1

    def _narrowest(self, some: np.ndarray) -> tuple | None:
        """`some` in two sides and the points between them, the fewest of the cuts tried across its two longest ways."""
        x = self._points[some] - self._points[some].mean(axis=0)
        ways, best = np.linalg.eigh(x.T @ x)[1][:, :0:-1], None
        for way in ways.T:
            rank = np.argsort(x @ way, kind="stable")
            for share in SHARES:
                half = np.zeros(len(some), bool)
                half[rank[:int(share * len(some))]] = True
                for one in (half, ~half):
                    low, other = some[one], some[~one]
                    self._side[low] = True
                    rows = self._near[other]
                    met = np.maximum.reduceat(self._side[rows.indices], rows.indptr[:-1])
                    self._side[low] = False
                    if not met.all() and (best is None or met.sum() < len(best[2])):
                        best = low, other[~met], other[met]
        return best


class Factored:
    """`k` (its blocks 3 by 3, sorted) factored by `plan`; `self @ f` its solve. `NotStiff` where it gives way."""

    def __init__(self, plan: CutOrder, k: sp.bsr_matrix):
        self.plan, self.blocks = plan, []
        n = len(plan.order)
        place = np.empty(n, int)
        place[plan.order] = np.arange(n)
        row, column = place[np.repeat(np.arange(n), np.diff(k.indptr))], place[k.indices]
        lower = np.flatnonzero(column <= row)
        lower = lower[np.argsort(column[lower], kind="stable")]
        row, column = row[lower], column[lower]
        start, local, left = np.searchsorted(column, np.arange(n + 1)), np.empty(n, int), {}
        with threadpool_limits(usable_cores() if plan.memory > LARGE else 1, user_api="blas"):
            self._factor(k, row, column, lower, start, local, left)

    def _factor(self, k, row, column, lower, start, local, left) -> None:
        plan = self.plan
        for number, f in enumerate(plan.fronts):
            at = np.concatenate([np.arange(f.lo, f.hi), f.around])
            local[at] = np.arange(len(at))
            own, whole = 3 * (f.hi - f.lo), np.zeros((3 * len(at),) * 2, order="F")
            some = slice(start[f.lo], start[f.hi])
            r, c, values = local[row[some]], column[some] - f.lo, k.data[lower[some]]
            for i in range(3):
                for j in range(3):
                    whole[3 * r + i, 3 * c + j] = values[:, i, j]
            for kid in f.kids:
                to = _freedoms(local[plan.fronts[kid].around])
                whole[np.ix_(to, to)] += left.pop(kid, 0.0)  # none left by one that pushes on nothing more
            root, failed = dpotrf(whole[:own, :own], lower=1, clean=1)
            if failed:
                raise NotStiff("the parts give way: nothing holds them stiff in some direction")
            beside = np.zeros((0, own))
            if len(f.around):
                beside = dtrsm(1.0, root, whole[own:, :own], side=1, lower=1, trans_a=1)
                left[number] = dsyrk(-1.0, beside, beta=1.0, c=whole[own:, own:], lower=1)
            self.blocks.append((dtrtri(root, lower=1)[0] if own else root, beside))  # two sides that nothing joins: no cut

    def __matmul__(self, f: np.ndarray) -> np.ndarray:
        order, fronts = self.plan.order, self.plan.fronts
        x = f.reshape(len(order), 3, -1)[order].reshape(3 * len(order), -1).copy()
        for front, (inverse, beside) in zip(fronts, self.blocks):
            own = slice(3 * front.lo, 3 * front.hi)
            x[own] = inverse @ x[own]
            if len(beside):
                x[front.spread()] -= beside @ x[own]
        for front, (inverse, beside) in zip(reversed(fronts), reversed(self.blocks)):
            own = slice(3 * front.lo, 3 * front.hi)
            if len(beside):
                x[own] -= beside.T @ x[front.spread()]
            x[own] = inverse.T @ x[own]
        out = np.empty_like(x).reshape(len(order), 3, -1)
        out[order] = x.reshape(len(order), 3, -1)
        return out.reshape(f.shape)


__all__ = ["Factored", "NotStiff", "CutOrder"]
