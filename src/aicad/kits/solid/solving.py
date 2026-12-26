"""The linear systems of a stress analysis: conjugate gradients under an algebraic multigrid preconditioner (PyAMG, smoothed
aggregation on the six rigid movements), and the eigenproblems of vibration and buckling (scipy's LOBPCG with the same
preconditioner). Asked to be `direct`, the matrix is factored whole (`factored`) and takes the multigrid's place, where the
factor fits in memory. A body held by nothing has a singular matrix with the rigid movements for its null space: the solve
is kept off them, which is inertia relief once the loads balance.

A solve that does not reach its tolerance raises `NotSolved`: its answer is never read as a result."""
import warnings
from functools import cached_property

import numpy as np
import scipy.sparse as sp
from scipy.linalg import cho_factor, cho_solve
from scipy.sparse.linalg import LinearOperator, eigsh, lobpcg

from aicad.analysis.elements import NotSolved
from aicad.kits.solid.factored import Factored, NotStiff, CutOrder

TOL = 1e-8
MOST = 1500  # iterations
FAR = 1000.0  # times the load: a buckling further off is none
MEMORY = 6e9  # bytes: a larger factor is not made
TRACE = 1e-9  # of the mean stiffness: it holds a body nothing holds, so that its matrix can be factored
BALANCED = 1e-2  # a mode's imbalance: its eigenvalue is out by some ten times the square of this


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
        # the largest value the smoother meets: one a poor tet alone raises over the rest takes Lanczos' steps to see, and
        # a smoother told too little of it grows there what it should take away
        half = np.linalg.inv(np.linalg.cholesky(blocks))
        product = LinearOperator(k.shape, matvec=lambda v: _by_node(half, k @ _by_node(half.swapaxes(1, 2), v)))
        top = float(eigsh(product, 1, which="LA", tol=1e-2, v0=np.random.default_rng(0).standard_normal(3 * n),
                          return_eigenvectors=False)[0])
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
        return _by_node(self.inverse, r)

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


def _by_node(blocks: np.ndarray, r: np.ndarray) -> np.ndarray:
    """Each node's block (n, 3, 3) by its own three of `r` (3n, ...)."""
    return np.einsum("nij,nj...->ni...", blocks, r.reshape(-1, 3, *r.shape[1:])).reshape(r.shape)


def _diagonal_blocks(k) -> np.ndarray:
    n = k.shape[0] // 3
    rows = np.repeat(np.arange(n), np.diff(k.indptr))
    on = k.indices == rows
    out = np.zeros((n, 3, 3))
    out[rows[on]] = k.data[on]
    return out


def unheld(near: np.ndarray, held: np.ndarray) -> np.ndarray | None:
    """The rigid movements of `near` (3n, 6) that the freedoms `held` (3n,) do not stop, at right angles (3n, c), or None."""
    _, size, ways = np.linalg.svd(np.linalg.qr(near[held], mode="r"))  # of six columns, however many rows are held
    still = ways[int((size > 1e-9 * max(size.max(initial=0.0), 1e-300)).sum()):]
    return np.linalg.qr(near @ still.T)[0] if len(still) else None


class System:
    """A matrix `k` (3n by 3n) with some of its freedoms `held` (a bool mask, (3n,)), ready to solve: `solve(f)`,
    `modes(m, count)`, `buckling(kg, count)`. `near`: the rigid movements (3n, 6); `corners`: the mesh's;
    `plan`: the order it is to be factored whole in."""

    def __init__(self, k, held: np.ndarray, near: np.ndarray, corners: tuple, tol: float = TOL,
                 plan: CutOrder | None = None):
        self.free = ~held
        self.size = len(held)
        k = k.tobsr((3, 3))
        # a held freedom keeps its row at the diagonal's size: the matrix stays one of 3 by 3 blocks
        d = sp.diags_array(self.free.astype(float))
        self.k = (d @ k @ d + sp.diags_array(np.where(held, k.diagonal(), 0.0))).tobsr((3, 3)) if held.any() else k
        self.k.sort_indices()
        self.null = unheld(near, held)  # all six of a body held by nothing: the solve is kept off them
        self.plan = plan if plan is not None and plan.memory < MEMORY else None
        self.near, self.corners = near, corners
        self.tol = tol
        self.iterations = 0

    @cached_property
    def stiff(self):
        """`k` with a trace of stiffness that holds a body held by nothing; the solve is kept off what that gives."""
        if self.null is None:
            return self.k
        return (self.k + TRACE * self.k.diagonal().mean() * sp.eye_array(self.size)).tobsr((3, 3))

    @cached_property
    def precondition(self):
        """What a solve starts each step from: the whole factor, or the multigrid."""
        if self.plan is not None:
            return Factored(self.plan, self.stiff)
        return _TwoGrids(self.k, self.near, self.corners, self.free)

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
                self.iterations += count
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

    def stands(self, kg, load: float) -> bool | None:
        """Whether nothing buckles at `load` times the load of `kg` or under it, read from one factor (None: this one
        is not `direct`, and only `buckling` tells)."""
        if self.plan is None:
            return None
        d = sp.diags_array(self.free.astype(float))
        k = (self.stiff + load * (d @ kg @ d)).tobsr((3, 3))
        k.sort_indices()
        try:
            Factored(self.plan, k)
        except NotStiff:
            return False
        return True


def _small_held(m, free):
    """The mass matrix with a tiny mass on each held freedom: their modes land far above the ones asked for."""
    least = float(m.diagonal()[free].min())
    return (m + sp.diags_array(np.where(free, 0.0, least * 1e-6))).tocsr()
