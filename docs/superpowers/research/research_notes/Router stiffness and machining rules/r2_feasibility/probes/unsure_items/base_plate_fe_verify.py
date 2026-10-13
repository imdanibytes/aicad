"""Checks base_plate_fe.py's element (its own BFS Kirchhoff rectangle) against Navier's simply supported square plate
under a centre point load, w = 0.01160 P a^2/D (Timoshenko & Woinowsky-Krieger Table 23; the plate_coefficients probe
gets 0.011601), on a 300mm square of the base's 12mm 6061, an 8 x 8 and a 24 x 24 mesh.

    cd <worktree> && uv run python "<this file>"
"""
import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

import importlib.util, pathlib  # noqa: E401
spec = importlib.util.spec_from_file_location("bp", pathlib.Path(__file__).with_name("base_plate_fe.py"))
bp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bp)

a, P = 300.0, 100.0
for n in (8, 24):
    h = a / n
    K = bp.ke(h, h)
    nn = n + 1
    ndof = 4 * nn * nn
    rows, cols, vals = [], [], []
    for j in range(n):
        for i in range(n):
            dofs = np.array([4 * ((j + b) * nn + (i + a_)) + d for (a_, b) in bp.NODES for d in range(4)])
            rows.append(np.repeat(dofs, 16)); cols.append(np.tile(dofs, 16)); vals.append(K.ravel())  # noqa: E702
    Kg = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(ndof, ndof))
    fixed = set()
    for j in range(nn):
        for i in range(nn):
            nd = j * nn + i
            if i in (0, n):
                fixed |= {4 * nd, 4 * nd + 2}       # w, w_y on an edge x = const
            if j in (0, n):
                fixed |= {4 * nd, 4 * nd + 1}       # w, w_x on an edge y = const
    free = np.array(sorted(set(range(ndof)) - fixed))
    f = np.zeros(ndof)
    c = (n // 2) * nn + n // 2
    f[4 * c] = P
    u = np.zeros(ndof)
    u[free] = spla.spsolve(Kg[free][:, free].tocsc(), f[free])
    print(f"n {n:2d}: w D/(P a^2) = {u[4 * c] * bp.D / (P * a * a):.6f} (Navier 0.011601)")
