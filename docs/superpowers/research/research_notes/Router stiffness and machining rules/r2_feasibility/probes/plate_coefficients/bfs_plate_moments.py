"""Moments and inset supports with the same BFS plate element as bfs_plate_fe.py.

1. Corner-supported square, uniform q: M_x = M_y at the centre and M_x (along the free edge) at an edge's
   midpoint, against Timoshenko & Woinowsky-Krieger Table 48 (nu = 0.25: 0.1109, 0.1527) and the text below it
   (nu = 0.3: 0.1090, 0.1404, quoted from Marcus 1932), and Li et al. 2015's point-load M_y.
2. Square on four point supports inset to a 0.8a square (the research's "about 3x stiffer"), uniform q.

Run:  cd <worktree> && uv run python "<this file>"
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

from bfs_plate_fe import NODES, element_matrices, hermite_1d


def assemble(n, nu, load):
    h = 1.0 / n
    Ke, fe = element_matrices(h, nu)
    nn = n + 1
    node = lambda i, j: i*nn + j
    ndof = 4*nn*nn
    rows, cols, vals = [], [], []
    F = np.zeros(ndof)
    edofs = {}
    for ex in range(n):
        for ey in range(n):
            dofs = np.array([d for (i, j) in NODES for d in range(4*node(ex+i, ey+j), 4*node(ex+i, ey+j)+4)])
            edofs[(ex, ey)] = dofs
            rows.append(np.repeat(dofs, 16)); cols.append(np.tile(dofs, 16)); vals.append(Ke.ravel())
            if load == "uniform":
                F[dofs] += fe
    K = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(ndof, ndof))
    if load == "point":
        F[4*node(n//2, n//2)] = 1.0
    return K, F, node, edofs, h


def solve_supports(n, nu, load, support_nodes):
    K, F, node, edofs, h = assemble(n, nu, load)
    fixed = {4*node(i, j) for (i, j) in support_nodes}
    free = np.array(sorted(set(range(K.shape[0])) - fixed))
    u = np.zeros(K.shape[0])
    u[free] = spla.spsolve(K[free][:, free].tocsc(), F[free])
    return u, node, edofs, h


def curvatures(u, edofs, h, ex, ey, t, s):
    """w_xx, w_yy at local point (t, s) in element (ex, ey)."""
    tt = np.array([t]); ss = np.array([s])
    Nx, dNx, ddNx = hermite_1d(tt, h)
    Ny, dNy, ddNy = hermite_1d(ss, h)
    row = {(0, 0): 0, (0, 1): 1, (1, 0): 2, (1, 1): 3}
    c = u[edofs[(ex, ey)]]
    wxx = wyy = 0.0
    k = 0
    for (i, j) in NODES:
        for (dx, dy) in ((0, 0), (1, 0), (0, 1), (1, 1)):
            rx, ry = row[(i, dx)], row[(j, dy)]
            wxx += c[k]*ddNx[rx][0]*Ny[ry][0]
            wyy += c[k]*Nx[rx][0]*ddNy[ry][0]
            k += 1
    return wxx, wyy


def corner_moments(n, nu, load="uniform"):
    corners = [(0, 0), (n, 0), (0, n), (n, n)]
    u, node, edofs, h = solve_supports(n, nu, load, corners)
    m = n // 2
    # centre: element (m-1, m-1), its local corner (1, 1)
    wxx, wyy = curvatures(u, edofs, h, m-1, m-1, 1.0, 1.0)
    Mc = -(wxx + nu*wyy)
    # edge midpoint (a/2, 0): element (m-1, 0), its local corner (1, 0); moment along the edge is M_x
    wxx_e, wyy_e = curvatures(u, edofs, h, m-1, 0, 1.0, 0.0)
    Me = -(wxx_e + nu*wyy_e)
    Me_y = -(wyy_e + nu*wxx_e)   # should be ~0 on a free edge
    return u[4*node(m, m)], Mc, Me, Me_y


if __name__ == "__main__":
    print("corner-supported square, uniform q: w/(q a^4/D), M/(q a^2) at centre (Mx=My) and Mx at mid-edge")
    for nu in (0.25, 0.3):
        for n in (16, 32, 64, 128):
            w, Mc, Me, Mey = corner_moments(n, nu)
            print(f"  nu={nu} n={n:3d}: w_c={w:.6f}  M_centre={Mc:.5f}  M_edge={Me:.5f}  (My at free edge {Mey:+.1e})")
    print("corner-supported square, centre point P: M_y/P at mid-edge (Li et al. 2015 Table 1: 0.20299 at (0.5a,0))")
    for n in (32, 64, 128):
        w, Mc, Me, Mey = corner_moments(n, 0.3, "point")
        print(f"  nu=0.3 n={n:3d}: w_c={w:.6f}  M_edge={Me:.5f}")
    print("square on four points inset to a 0.8a square (0.1a from each edge), uniform q, nu=0.3")
    for n in (20, 40, 80, 160):
        k = n // 10
        sup = [(k, k), (n-k, k), (k, n-k), (n-k, n-k)]
        u, node, edofs, h = solve_supports(n, 0.3, "uniform", sup)
        print(f"  n={n:3d}: w_centre={u[4*node(n//2, n//2)]:.6f}  w_corner={u[4*node(0, 0)]:.6f}  w_edge_mid={u[4*node(n//2, 0)]:.6f}")
