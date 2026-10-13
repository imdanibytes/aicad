"""Independent check of the plate coefficients R2's spec pins (§3 Plates, §11).

Conforming Bogner-Fox-Schmit (bicubic Hermite, C1) Kirchhoff plate elements on a
uniform n x n mesh of the unit square, D = 1, q = 1 (or P = 1). Nodal dofs are
w, w_x, w_y, w_xy. The element is conforming on rectangles, so it converges
monotonically from the stiff side; the limit is Richardson-extrapolated with the
order estimated from the last three meshes.

Cases (deflection coefficient alpha in w = alpha q a^4/D, or beta in w = beta P a^2/D):
  corners  square resting on its four corner points, all edges free
  ssss     all four edges simply supported (Navier; Timoshenko Table 8)
  ssff     x = 0, a simply supported, y = 0, a free (Levy; Timoshenko Table 47)

Run:  cd <worktree> && uv run python "<this file>"
"""
from __future__ import annotations

import math
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla


def hermite_1d(t: np.ndarray, h: float):
    """Values, first and second derivatives (w.r.t. physical x) of the 4 cubic
    Hermite functions on [0, h]: [value@0, slope@0, value@1, slope@1]."""
    N = np.array([1 - 3*t**2 + 2*t**3, h*(t - 2*t**2 + t**3), 3*t**2 - 2*t**3, h*(-t**2 + t**3)])
    dN = np.array([(-6*t + 6*t**2)/h, (1 - 4*t + 3*t**2), (6*t - 6*t**2)/h, (-2*t + 3*t**2)])
    ddN = np.array([(-6 + 12*t)/h**2, (-4 + 6*t)/h, (6 - 12*t)/h**2, (-2 + 6*t)/h])
    return N, dN, ddN


# local node order (i, j) with i along x, j along y; dof order per node: w, w_x, w_y, w_xy
NODES = [(0, 0), (1, 0), (1, 1), (0, 1)]


def element_matrices(h: float, nu: float, ng: int = 5):
    g, wg = np.polynomial.legendre.leggauss(ng)
    t = (g + 1) / 2
    wt = wg / 2 * h
    N, dN, ddN = hermite_1d(t, h)
    # 1D index for (node coordinate i in {0,1}, derivative order d in {0,1}) -> Hermite row
    row = {(0, 0): 0, (0, 1): 1, (1, 0): 2, (1, 1): 3}
    shapes = []  # list of (fx_row, fy_row) per local dof
    for (i, j) in NODES:
        for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
            shapes.append((row[(i, dx)], row[(j, dy)]))
    nd = len(shapes)
    Wxx = np.zeros((nd, ng, ng)); Wyy = np.zeros_like(Wxx); Wxy = np.zeros_like(Wxx); W0 = np.zeros_like(Wxx)
    for k, (rx, ry) in enumerate(shapes):
        Wxx[k] = np.outer(ddN[rx], N[ry])
        Wyy[k] = np.outer(N[rx], ddN[ry])
        Wxy[k] = np.outer(dN[rx], dN[ry])
        W0[k] = np.outer(N[rx], N[ry])
    Wq = np.outer(wt, wt)
    I = lambda A, B: np.einsum('pxy,qxy,xy->pq', A, B, Wq)
    K = I(Wxx, Wxx) + I(Wyy, Wyy) + nu*(I(Wxx, Wyy) + I(Wyy, Wxx)) + 2*(1 - nu)*I(Wxy, Wxy)
    f = np.einsum('pxy,xy->p', W0, Wq)
    return K, f


def solve(n: int, case: str, nu: float = 0.3, load: str = "uniform"):
    a = 1.0
    h = a / n
    Ke, fe = element_matrices(h, nu)
    nn = n + 1
    node = lambda i, j: i*nn + j          # i along x, j along y
    ndof = 4*nn*nn
    rows, cols, vals = [], [], []
    F = np.zeros(ndof)
    for ex in range(n):
        for ey in range(n):
            dofs = []
            for (i, j) in NODES:
                g = node(ex + i, ey + j)
                dofs.extend(range(4*g, 4*g + 4))
            dofs = np.array(dofs)
            rows.append(np.repeat(dofs, 16)); cols.append(np.tile(dofs, 16)); vals.append(Ke.ravel())
            if load == "uniform":
                F[dofs] += fe
    K = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(ndof, ndof))
    if load == "point":
        assert n % 2 == 0
        F[4*node(n//2, n//2)] = 1.0
    fixed = set()
    if case == "corners":
        for (i, j) in ((0, 0), (n, 0), (0, n), (n, n)):
            fixed.add(4*node(i, j))
    elif case == "ssss":
        for k in range(nn):
            for (i, j) in ((0, k), (n, k)):        # edges x = 0, a: w = 0, w_y = 0
                fixed.update((4*node(i, j), 4*node(i, j) + 2))
            for (i, j) in ((k, 0), (k, n)):        # edges y = 0, a: w = 0, w_x = 0
                fixed.update((4*node(i, j), 4*node(i, j) + 1))
    elif case == "ssff":
        for k in range(nn):
            for (i, j) in ((0, k), (n, k)):
                fixed.update((4*node(i, j), 4*node(i, j) + 2))
    else:
        raise ValueError(case)
    free = np.array(sorted(set(range(ndof)) - fixed))
    u = np.zeros(ndof)
    u[free] = spla.spsolve(K[free][:, free].tocsc(), F[free])
    w = lambda i, j: u[4*node(i, j)]
    return {"centre": w(n//2, n//2), "edge_mid": w(n//2, 0)}


def richardson(vals):
    """vals for meshes n, 2n, 4n: returns (extrapolated, observed order p)."""
    a, b, c = vals
    if (b - a) == 0 or (c - b) == 0 or (b - a)/(c - b) <= 0:
        return c, float('nan')
    p = math.log2((b - a)/(c - b))
    return c + (c - b)/(2**p - 1), p


def run(case, nu, load, key, meshes=(16, 32, 64, 128)):
    res = [solve(n, case, nu, load)[key] for n in meshes]
    ext, p = richardson(res[-3:])
    line = "  ".join(f"n={n}:{v:.7f}" for n, v in zip(meshes, res))
    print(f"{case:8s} nu={nu:<5} {load:7s} {key:8s} {line}  -> extrapolated {ext:.6f} (order {p:.2f})")
    return ext


if __name__ == "__main__":
    meshes = tuple(int(x) for x in sys.argv[1:]) or (16, 32, 64, 128)
    print("w = alpha q a^4/D (uniform) or beta P a^2/D (point); a = full side; D = E t^3/(12(1-nu^2))")
    # Batista's reproducibility targets
    run("ssss", 0.3, "uniform", "centre", meshes)         # Batista 0.00406235
    run("ssff", 0.3, "uniform", "centre", meshes)         # Batista 0.01309368
    run("ssff", 0.3, "uniform", "edge_mid", meshes)       # Batista Table 4b / Timoshenko 0.01509
    run("ssss", 0.3, "point", "centre", meshes)           # Timoshenko Table 23: 0.01160
    # corner-supported square
    for nu in (0.0, 0.25, 0.3, 1/3):
        run("corners", nu, "uniform", "centre", meshes)
        run("corners", nu, "uniform", "edge_mid", meshes)
    run("corners", 0.3, "point", "centre", meshes)        # Li et al. 2015: 0.039142
    run("corners", 0.3, "point", "edge_mid", meshes)      # Li et al. 2015: 0.022913
