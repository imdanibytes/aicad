"""Scratch (R2 feasibility, loop_budget): a Kirchhoff plate FE for the router's plates that the beam model can't read
(the base, X's plate, Y's table), so the budget prices them from their own supports instead of an effective width.

Element: conforming Bogner-Fox-Schmit (bicubic Hermite, C1), dofs w, w_x, w_y, w_xy per node, here on rectangles
hx x hy (the sibling probe `plate_coefficients/bfs_plate_fe.py` has it on squares; the element routine is that one
with the two Hermite directions sized apart). Units N, mm, MPa.

A plate is a free rectangle; it is held by
  - `points`: w = 0 at the nodes nearest the given points (a screw, a pad's centre: slopes free);
  - `patches`: w = 0 at every node inside the given rectangles (a stiff part bearing and bolted over its footprint:
    with w zero on a patch of nodes its slopes there are zero too);
and loaded through `bodies`: rigid feet, each a set of rectangles (and points) whose nodes move as one rigid body
(w = w0 + θx·(y − y0) − θy·(x − x0)), its generalised loads (V, Mx, My) on (w0, θx, θy). The result is the bodies'
3n x 3n flexibility matrix (mm/N, rad/(N·mm), ...): what a budget needs (a foot's sink and tilt under its loads).

Self-check (`python plate_fe.py`): a square on its four corners under a centre point load against the converged
β = 0.03914 (sibling probe and Li et al. 2015), and SSFF under uniform q against Batista's 0.013094 are not needed
here; the corner case exercises points and a point load (a 1-node body)."""
import math

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

NODES = [(0, 0), (1, 0), (1, 1), (0, 1)]


def _hermite(t, h):
    N = np.array([1 - 3 * t**2 + 2 * t**3, h * (t - 2 * t**2 + t**3), 3 * t**2 - 2 * t**3, h * (-t**2 + t**3)])
    dN = np.array([(-6 * t + 6 * t**2) / h, (1 - 4 * t + 3 * t**2), (6 * t - 6 * t**2) / h, (-2 * t + 3 * t**2)])
    ddN = np.array([(-6 + 12 * t) / h**2, (-4 + 6 * t) / h, (6 - 12 * t) / h**2, (-2 + 6 * t) / h])
    return N, dN, ddN


def element(hx, hy, nu, ng=5):
    """The 16x16 bending stiffness of one hx x hy element for D = 1."""
    g, wg = np.polynomial.legendre.leggauss(ng)
    t = (g + 1) / 2
    Nx, dNx, ddNx = _hermite(t, hx)
    Ny, dNy, ddNy = _hermite(t, hy)
    row = {(0, 0): 0, (0, 1): 1, (1, 0): 2, (1, 1): 3}
    shapes = [(row[(i, dx)], row[(j, dy)]) for (i, j) in NODES for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1))]
    Wxx = np.array([np.outer(ddNx[rx], Ny[ry]) for rx, ry in shapes])
    Wyy = np.array([np.outer(Nx[rx], ddNy[ry]) for rx, ry in shapes])
    Wxy = np.array([np.outer(dNx[rx], dNy[ry]) for rx, ry in shapes])
    Wq = np.outer(wg / 2 * hx, wg / 2 * hy)
    inner = lambda A, B: np.einsum('pxy,qxy,xy->pq', A, B, Wq)  # noqa: E731
    return inner(Wxx, Wxx) + inner(Wyy, Wyy) + nu * (inner(Wxx, Wyy) + inner(Wyy, Wxx)) + 2 * (1 - nu) * inner(Wxy, Wxy)


class Plate:
    """A free rectangular plate x0..x1 by y0..y1, t thick, E, nu, meshed nx by ny."""

    def __init__(self, x0, x1, y0, y1, t, E, nu, nx, ny):
        self.x0, self.x1, self.y0, self.y1 = x0, x1, y0, y1
        self.nx, self.ny = nx, ny
        self.hx, self.hy = (x1 - x0) / nx, (y1 - y0) / ny
        self.D = E * t**3 / (12 * (1 - nu**2))
        self.xs = x0 + self.hx * np.arange(nx + 1)
        self.ys = y0 + self.hy * np.arange(ny + 1)
        Ke = element(self.hx, self.hy, nu) * self.D
        nn = ny + 1
        self.node = lambda i, j: i * nn + j  # noqa: E731
        self.ndof = 4 * (nx + 1) * (ny + 1)
        rows, cols, vals = [], [], []
        for ex in range(nx):
            for ey in range(ny):
                dofs = np.array([d for (i, j) in NODES for d in range(4 * self.node(ex + i, ey + j),
                                                                     4 * self.node(ex + i, ey + j) + 4)])
                rows.append(np.repeat(dofs, 16))
                cols.append(np.tile(dofs, 16))
                vals.append(Ke.ravel())
        self.K = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))),
                               shape=(self.ndof, self.ndof))

    def nearest(self, x, y):
        i = int(round((x - self.x0) / self.hx))
        j = int(round((y - self.y0) / self.hy))
        return min(max(i, 0), self.nx), min(max(j, 0), self.ny)

    def inside(self, rect):
        xa, xb, ya, yb = rect
        tol = 1e-6
        return [(i, j) for i in range(self.nx + 1) for j in range(self.ny + 1)
                if xa - tol <= self.xs[i] <= xb + tol and ya - tol <= self.ys[j] <= yb + tol]

    def flexibility(self, points=(), patches=(), bodies=()):
        """`bodies`: list of dicts {rects: [...], points: [...], at: (x0, y0), dofs: 3 or 1}: a rigid foot (w0, θx,
        θy) or a single point (w0 only). Returns the flexibility of the bodies' dofs under unit generalised loads
        (V, Mx, My per 3-dof body; V per 1-dof body), in that order."""
        held = set()
        for x, y in points:
            held.add(4 * self.node(*self.nearest(x, y)))
        for rect in patches:
            for i, j in self.inside(rect):
                held.add(4 * self.node(i, j))
        free = np.array(sorted(set(range(self.ndof)) - held))
        index = -np.ones(self.ndof, dtype=int)
        index[free] = np.arange(len(free))
        Kf = self.K[free][:, free]
        sizes = [body.get("dofs", 3) for body in bodies]
        starts = np.cumsum([0] + sizes)
        nb = int(starts[-1])
        crow, ccol, cval = [], [], []
        r = 0
        for b, body in enumerate(bodies):
            x0, y0 = body["at"]
            nodes = set()
            for rect in body.get("rects", ()):
                nodes.update(self.inside(rect))
            for x, y in body.get("points", ()):
                nodes.add(self.nearest(x, y))
            m = len(free) + int(starts[b])
            for i, j in sorted(nodes):
                d = 4 * self.node(i, j)
                if index[d] < 0:
                    raise ValueError("a body node is held")
                # w_k - w0 - θx (y - y0) + θy (x - x0) = 0
                if sizes[b] == 3:
                    crow += [r, r, r, r]
                    ccol += [index[d], m, m + 1, m + 2]
                    cval += [1.0, -1.0, -(self.ys[j] - y0), (self.xs[i] - x0)]
                else:
                    crow += [r, r]
                    ccol += [index[d], m]
                    cval += [1.0, -1.0]
                r += 1
        n = len(free) + nb
        C = sp.csr_matrix((cval, (crow, ccol)), shape=(r, n))
        Kb = sp.bmat([[Kf, None], [None, sp.csr_matrix((nb, nb))]], format="csr")
        A = sp.bmat([[Kb, C.T], [C, None]], format="csc")
        lu = spla.splu(A)
        out = np.zeros((nb, nb))
        for k in range(nb):
            rhs = np.zeros(n + r)
            rhs[len(free) + k] = 1.0
            sol = lu.solve(rhs)
            out[:, k] = sol[len(free):len(free) + nb]
        return out

    def point_flexibility(self, load, points=(), patches=()):
        """w at `load` under a unit point force there (a one-node body)."""
        f = self.flexibility(points, patches, [dict(points=[load], at=load, dofs=1)])
        return f[0, 0]


def _check():
    # square a = 1000, corners held, centre point load: w = β P a² / D, β = 0.039142 (converged; Li et al. 2015)
    p = Plate(-500, 500, -500, 500, 10.0, 69000.0, 0.3, 40, 40)
    w = p.point_flexibility((0, 0), points=[(-500, -500), (500, -500), (-500, 500), (500, 500)])
    beta = w * p.D / 1000**2
    print(f"self-check: square on corners, centre point load: beta {beta:.5f} (want 0.03914; mesh 40)")
    # rectangle hx != hy: 1000 x 600 on corners: compare mesh 40x24 and 80x48 (convergence)
    for nx, ny in ((40, 24), (80, 48)):
        p = Plate(-500, 500, -300, 300, 10.0, 69000.0, 0.3, nx, ny)
        w = p.point_flexibility((0, 0), points=[(-500, -300), (500, -300), (-500, 300), (500, 300)])
        print(f"self-check: 1000 x 600 on corners, centre point: w*D/Pa^2 = {w * p.D / 1000**2:.5f} (mesh {nx}x{ny})")


if __name__ == "__main__":
    _check()
