"""The linear systems of a stress analysis: conjugate gradients under an algebraic multigrid preconditioner (PyAMG,
smoothed aggregation on the six rigid movements), and the eigenproblems of vibration and buckling (scipy's LOBPCG with
the same preconditioner). A body held by nothing has a singular matrix with the rigid movements for its null space: the
solve is kept off them, which is inertia relief once the loads balance.

A solve that does not reach its tolerance raises `NotSolved`: its answer is never read as a result."""
import warnings

import numpy as np
import scipy.sparse as sp
from scipy.linalg import cho_factor, cho_solve
from scipy.sparse.linalg import LinearOperator, lobpcg

from aicad.kits.solid.elements import NotSolved

TOL = 1e-8
MOST = 1500  # iterations
FAR = 1000.0  # times the load: a buckling further off is none
WORN = 3.0
BALANCED = 3e-3  # a mode's imbalance: its eigenvalue is out by the square of this


class _Coarsest:
    """The coarsest level solved by one Cholesky factor, kept. A trace of stiffness is added: a body held by nothing,
    or a rigid movement that is held, leaves that matrix singular."""

    factor = None

    def __call__(self, a, b):
        if self.factor is None:
            a = a.toarray()
            diagonal = np.diag(a)
            top = diagonal.max()
            self.factor = cho_factor(a + np.diag(np.where(diagonal > 1e-9 * top, 1e-8 * diagonal, top)))
        return cho_solve(self.factor, b)


class _TwoGrids:
    """The preconditioner: the ten-node mesh smoothed by a Chebyshev polynomial of its block-Jacobi iteration, over
    the same mesh with four-node tets, solved roughly by smoothed aggregation. Only matrix products run on the fine
    mesh, so a solve costs little more than its products."""

    def __init__(self, k, near: np.ndarray, corners: tuple, free: np.ndarray, degree: int = 3):
        import pyamg

        ends, carry = corners
        n = k.shape[0] // 3
        blocks = _diagonal_blocks(k)
        self.inverse = np.linalg.inv(blocks)
        self.k, self.degree = k, degree
        rng = np.random.default_rng(0)
        v = rng.standard_normal(3 * n)
        for _ in range(12):
            v = self._jacobi(k @ v)
            top = float(np.linalg.norm(v))
            v /= top
        self.high, self.low = 1.1 * top, 1.1 * top / 12
        freed = free.reshape(-1, 3)
        p = sp.kron(carry, sp.eye_array(3), format="csr")
        coarse_free = freed[ends].ravel()
        self.p = (sp.diags_array(free.astype(float)) @ p @ sp.diags_array(coarse_free.astype(float))).tocsr()
        self.r = self.p.T.tocsr()
        kc = (self.r @ k.tocsr() @ self.p).tocsr()
        kc = kc + sp.diags_array(np.where(coarse_free, 0.0, kc.diagonal().max()))
        ml = pyamg.smoothed_aggregation_solver(
            kc.tobsr((3, 3)), B=near.reshape(n, 3, -1)[ends].reshape(3 * len(ends), -1) * coarse_free[:, None],
            strength=("symmetric", {"theta": 0.0}), max_coarse=300, coarse_solver=_Coarsest(),
            presmoother=("block_gauss_seidel", {"sweep": "symmetric"}),
            postsmoother=("block_gauss_seidel", {"sweep": "symmetric"}))
        self.coarse = ml.aspreconditioner(cycle="V")

    def _jacobi(self, r):
        return np.einsum("nij,nj...->ni...", self.inverse, r.reshape(-1, 3, *r.shape[1:])).reshape(r.shape)

    def _smooth(self, r):
        """The Chebyshev polynomial's correction for `r`, from nothing."""
        mid, half = (self.high + self.low) / 2, (self.high - self.low) / 2
        rho = half / mid
        d = self._jacobi(r) / mid
        x, left = d.copy(), r
        for _ in range(self.degree - 1):
            left = left - self.k @ d
            after = 1 / (2 * mid / half - rho)
            d = after * rho * d + 2 * after / half * self._jacobi(left)
            x += d
            rho = after
        return x

    def __matmul__(self, r):
        x = self._smooth(r)
        x = x + self.p @ (self.coarse @ (self.r @ (r - self.k @ x)))
        return x + self._smooth(r - self.k @ x)


def _diagonal_blocks(k) -> np.ndarray:
    n = k.shape[0] // 3
    rows = np.repeat(np.arange(n), np.diff(k.indptr))
    on = k.indices == rows
    out = np.zeros((n, 3, 3))
    out[rows[on]] = k.data[on]
    return out


class System:
    """A matrix `k` (3n by 3n) with some of its freedoms `held` (a bool mask, (3n,)), ready to solve: `solve(f)`,
    `modes(m, count)`, `buckling(kg, count)`. `near`: the rigid movements (3n, 6); `corners`: the mesh's. `like`: a system
    solved a moment ago whose matrix is nearly this one (a joint a step earlier): its preconditioner, most of what a
    system costs, serves this one too until it is `worn`."""

    def __init__(self, k, held: np.ndarray, near: np.ndarray, corners: tuple, tol: float = TOL,
                 like: "System | None" = None):
        self.free = ~held
        self.size = len(held)
        k = k.tobsr((3, 3))
        # a held freedom keeps its row at the diagonal's size: the matrix stays one of 3 by 3 blocks
        d = sp.diags_array(self.free.astype(float))
        self.k = (d @ k @ d + sp.diags_array(np.where(held, k.diagonal(), 0.0))).tobsr((3, 3)) if held.any() else k
        self.k.sort_indices()
        # the rigid movements nothing held stops (all six of a body held by nothing): the solve is kept off them
        left = np.linalg.svd(near[held], full_matrices=True)
        still = left[2][int((left[1] > 1e-9 * max(left[1].max(initial=0.0), 1e-300)).sum()):] if held.any() else np.eye(6)
        self.null = np.linalg.qr(near @ still.T)[0] if len(still) else None
        fresh = like is None or like.worn
        self.precondition = _TwoGrids(self.k, near, corners, self.free) if fresh else like.precondition
        self.tol = tol
        self.iterations = 0
        self.fresh = None if fresh else like.fresh  # the iterations of the first solve its preconditioner was made for

    @property
    def worn(self) -> bool:
        """Whether its solves take so many more iterations than the first did that a new preconditioner is cheaper."""
        return self.fresh is not None and self.iterations > WORN * self.fresh

    def _clear(self, v):
        """`v` with no part along the rigid movements of a body held by nothing."""
        return v if self.null is None else v - self.null @ (self.null.T @ v)

    def _each(self, product) -> LinearOperator:
        """A matrix that is only its `product` with vectors, one or several side by side."""
        return LinearOperator((self.size, self.size), matvec=product, matmat=product)

    def solve(self, f: np.ndarray, tol: float | None = None) -> np.ndarray:
        """The movements of the free freedoms under `f` (3n,), the held ones 0, to `tol` of `f` left unbalanced."""
        tol = self.tol if tol is None else tol
        b = self._clear(np.where(self.free, f, 0.0))
        size = float(np.linalg.norm(b))
        if size == 0:
            return np.zeros(self.size)

        x, r = np.zeros(self.size), b
        z = self._clear(self.precondition @ r)
        p, rz = z.copy(), float(r @ z)
        for count in range(MOST):
            if np.linalg.norm(r) <= tol * size:
                self.iterations = count
                self.fresh = count if self.fresh is None else self.fresh
                return self._clear(x)
            kp = self._clear(self.k @ p)  # a joint's two sides are not quite in one place: turning it takes a little
            step = rz / float(p @ kp)
            x += step * p
            r = r - step * kp
            z = self._clear(self.precondition @ r)
            rz, old = float(r @ z), rz
            p = z + (rz / old) * p
        raise NotSolved(f"{MOST} iterations left {np.linalg.norm(r) / size:.1e} of the load unbalanced")

    def _eigen(self, a, b, count: int, largest: bool, least: float = 0.0) -> tuple:
        """The `count` smallest (or `largest`) eigenvalues of a x = value b x and their shapes, solved until each
        shape's imbalance, measured as the strain energy it would take to put right, is under `BALANCED` of its own."""
        rng = np.random.default_rng(0)  # the same start every run, so the same digits
        x = self.precondition @ (rng.standard_normal((self.size, count + 4)) * self.free[:, None])
        stiff = b if largest else a
        m = self._each(lambda v: self.precondition @ np.asarray(v))
        for _ in range(12):
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                values, x = lobpcg(a, x, B=b, M=m, Y=self.null, tol=0.0, maxiter=20, largest=largest)
            order = np.argsort(-values if largest else values)
            values, x = values[order], x[:, order]
            shapes = x[:, :count]
            r = a @ shapes - b @ shapes * values[:count]
            if self.null is not None:
                r -= self.null @ (self.null.T @ r)
            wrong = np.sqrt(np.abs(np.sum(r * (self.precondition @ r), axis=0)) / np.sum(shapes * (stiff @ shapes), axis=0))
            if largest:  # a value is known to within `wrong`: one that cannot reach `least` is as good as none
                wrong = np.where(values[:count] + wrong < least, 0.0,
                                 wrong / np.maximum(np.abs(values[:count]), 1e-300))
            if (wrong < BALANCED).all():
                return values[:count], shapes
        raise NotSolved(f"a mode is {wrong.max():.1e} out of balance after 240 iterations")

    def modes(self, m, count: int) -> tuple:
        """The `count` lowest natural frequencies in Hz and their shapes (3n, count), `m` the mass matrix."""
        d = sp.diags_array(self.free.astype(float))
        values, shapes = self._eigen(self.k, _small_held(d @ m @ d, self.free), count, largest=False)
        return np.sqrt(np.maximum(values, 0.0)) / (2 * np.pi), shapes

    def buckling(self, kg, count: int = 1) -> tuple:
        """The load factors nearest above 0 at which the body buckles, `kg` the stress stiffness of the load: smallest
        first (infinite past `FAR`: the load does not push it toward buckling), and their shapes."""
        d = sp.diags_array(self.free.astype(float))
        kg = -(d @ kg @ d).tocsr()
        if self.null is None:
            values, shapes = self._eigen(kg, self.k, count, largest=True, least=1 / FAR)
        else:  # a rigid movement takes no strain, so no measure of it: it is stiffened, and the load kept off it
            stiff = float(self.k.diagonal().mean())
            values, shapes = self._eigen(self._each(lambda v: self._clear(kg @ self._clear(v))),
                                         self._each(lambda v: self.k @ v + stiff * (self.null @ (self.null.T @ v))),
                                         count, largest=True, least=1 / FAR)
        return np.array([1 / v if v > 1 / FAR else np.inf for v in values]), shapes


def _small_held(m, free):
    """The mass matrix with a tiny mass on each held freedom: their modes land far above the ones asked for."""
    least = float(m.diagonal()[free].min())
    return (m + sp.diags_array(np.where(free, 0.0, least * 1e-6))).tocsr()
