"""R2 feasibility, unsure item 3: how much does examples/router's base (585 x 534 x 12 6061, on five Sorbothane feet)
give at the tool tip, and does R2's plate band around a 1-D member bracket it?

Two estimates of the base's term, each for a 30N tip load along X, Y and Z (the cut's design point), the tip at Z mid
(z 129, measured: aicad measure parts/router.py "x.cutter.tip.center"), so 135mm over the base's mid-plane (z -6):

1. **The 1-D member R2 would read** (spec §3: "a 1-D member with rigid offsets to those points"): the base as a beam
   along x (its long axis, the line between the uprights' brackets), its full 534 x 12 section, the uprights' bracket
   bolts (x -276 and 270.7) and the Y bed's bolts (x +-60) on it by rigid offsets; then the spec's band x0.3 to x2.
2. **A plate solve** (Kirchhoff, conforming Bogner-Fox-Schmit rectangles on a graded mesh with lines through every
   bolt, foot and footprint edge): the gantry (both uprights and the beam) one rigid body, the Y bed another; each tied
   to the plate at its bolts only (the soft end) or over its contact footprints (the stiff end: bracket feet 40 x 50,
   the uprights' 15 x 160 bottoms, the Y bed's 248 x 500 floor). The feet are Sorbothane (Newport M-SA2-FT-70, 70
   duro), far softer than the plate, so the plate is free: three feet hold its rigid motion and, the load being
   self-balanced, carry nothing (checked).

The load is self-balanced with the work's force at the tip's own point (the workpiece rigid between the board and
the tip): the gantry takes F at the tip and the Y bed -F at the same point. The tip's motion from the base is the two
bodies' relative rotation times the 135mm lever (X: about y; Y: about x) and their relative w (Z).

    cd <worktree> && uv run python "<this file>"
"""
from __future__ import annotations

import math

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

E, NU, T = 69000.0, 0.33, 12.0          # aicad METALS 6061 (69GPa); nu 0.33 (typical); the base's 12mm
D = E * T ** 3 / (12 * (1 - NU ** 2))
G = E / (2 * (1 + NU))
F, H = 30.0, 135.0                      # N; tip over the base's mid-plane at Z mid (129 + 6)
X0, X1, Y0, Y1 = -295.0, 290.0, -262.0, 272.0
FEET = [(-270, -240), (266, -240), (-270, 250), (0, 250), (266, 250)]
HOLD = [FEET[0], FEET[1], FEET[3]]     # three feet hold the free plate's rigid motion
BED_BOLTS = [(sx * 60.0, sy * y) for y in (120.0, 215.0) for sx in (-1, 1) for sy in (-1, 1)]
BR_Y = (125.0, 235.0)
UP_BOLTS = [(x, y + dy) for x in (-276.0, 270.7) for y in BR_Y for dy in (-12.0, 12.0)]
UP_PATCHES = [(-290, -250, y - 25, y + 25) for y in BR_Y] + [(244.7, 284.7, y - 25, y + 25) for y in BR_Y] + \
             [(-250, -235, 100, 260), (229.7, 244.7, 100, 260)]
BED_PATCH = [(-124, 124, -250, 250.2)]


def grid(lo, hi, keys, hmax):
    pts = sorted({lo, hi, *[k for k in keys if lo <= k <= hi]})
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        n = max(1, math.ceil((b - a) / hmax - 1e-9))
        out += [a + (b - a) * (i + 1) / n for i in range(n)]
    return np.array(out)


def hermite(t, h):
    N = np.array([1 - 3 * t**2 + 2 * t**3, h * (t - 2 * t**2 + t**3), 3 * t**2 - 2 * t**3, h * (-t**2 + t**3)])
    dN = np.array([(-6 * t + 6 * t**2) / h, 1 - 4 * t + 3 * t**2, (6 * t - 6 * t**2) / h, -2 * t + 3 * t**2])
    ddN = np.array([(-6 + 12 * t) / h**2, (-4 + 6 * t) / h, (6 - 12 * t) / h**2, (-2 + 6 * t) / h])
    return N, dN, ddN


NODES = [(0, 0), (1, 0), (1, 1), (0, 1)]
# per node: w, w_x, w_y, w_xy -> (x-function index, y-function index) at node (i, j)
PAIRS = {0: (0, 0), 1: (1, 0), 2: (0, 1), 3: (1, 1)}


def ke(hx, hy, ng=4):
    g, wg = np.polynomial.legendre.leggauss(ng)
    g = (g + 1) / 2
    wg = wg / 2
    Db = D * np.array([[1, NU, 0], [NU, 1, 0], [0, 0, (1 - NU) / 2]])
    K = np.zeros((16, 16))
    for a, wa in zip(g, wg):
        Nx, dNx, ddNx = hermite(np.array(a), hx)
        for b, wb in zip(g, wg):
            Ny, dNy, ddNy = hermite(np.array(b), hy)
            B = np.zeros((3, 16))
            k = 0
            for (i, j) in NODES:
                for d in range(4):
                    px, py = PAIRS[d]
                    fx = 2 * i + px
                    fy = 2 * j + py
                    B[0, k] = ddNx[fx] * Ny[fy]
                    B[1, k] = Nx[fx] * ddNy[fy]
                    B[2, k] = 2 * dNx[fx] * dNy[fy]
                    k += 1
            K += B.T @ Db @ B * wa * wb * hx * hy
    return K


def zones(bolts, r):
    return [(x - r, x + r, y - r, y + r) for x, y in bolts]


def solve(tie, label, hmax=6.0, r=5.0):
    """`tie`: "bolts" (w tied at each bolt's point), "zones" (w tied over a 2r square round each bolt: the clamped
    zone under a head or a bracket's foot), "patches" (over the contact footprints)."""
    extra = [v for p in UP_PATCHES + BED_PATCH + zones(UP_BOLTS + BED_BOLTS, r) for v in p]
    xs = grid(X0, X1, [x for x, _ in FEET + BED_BOLTS + UP_BOLTS] + extra[0::4] + extra[1::4], hmax)
    ys = grid(Y0, Y1, [y for _, y in FEET + BED_BOLTS + UP_BOLTS] + extra[2::4] + extra[3::4], hmax)
    nx, ny = len(xs), len(ys)
    nid = lambda i, j: j * nx + i  # noqa: E731
    ndof = 4 * nx * ny
    rows, cols, vals = [], [], []
    cache = {}
    for j in range(ny - 1):
        for i in range(nx - 1):
            hx, hy = xs[i + 1] - xs[i], ys[j + 1] - ys[j]
            key = (round(hx, 6), round(hy, 6))
            if key not in cache:
                cache[key] = ke(hx, hy)
            K = cache[key]
            dofs = []
            for (a, b) in NODES:
                n = nid(i + a, j + b)
                dofs += [4 * n + d for d in range(4)]
            dofs = np.array(dofs)
            rows.append(np.repeat(dofs, 16))
            cols.append(np.tile(dofs, 16))
            vals.append(K.ravel())
    Kg = sp.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(ndof, ndof))

    def node_at(x, y):
        i, j = int(np.argmin(abs(xs - x))), int(np.argmin(abs(ys - y)))
        assert abs(xs[i] - x) < 1e-6 and abs(ys[j] - y) < 1e-6, (x, y)
        return nid(i, j)

    def nodes_in(x0, x1, y0, y1):
        return [nid(i, j) for j in range(ny) for i in range(nx)
                if x0 - 1e-6 <= xs[i] <= x1 + 1e-6 and y0 - 1e-6 <= ys[j] <= y1 + 1e-6]

    # two rigid bodies (gantry, bed), each 3 master dofs: w0, rx, ry about the origin: w = w0 + rx*y - ry*x
    nb = 2
    m0 = ndof
    ntot = ndof + 3 * nb
    if tie == "bolts":
        bodies = [[node_at(x, y) for x, y in UP_BOLTS], [node_at(x, y) for x, y in BED_BOLTS]]
    elif tie == "zones":
        bodies = [sorted({n for p in zones(UP_BOLTS, r) for n in nodes_in(*p)}),
                  sorted({n for p in zones(BED_BOLTS, r) for n in nodes_in(*p)})]
    else:
        bodies = [sorted({n for p in UP_PATCHES for n in nodes_in(*p)}), sorted({n for p in BED_PATCH
                                                                                   for n in nodes_in(*p)})]
    C_r, C_c, C_v = [], [], []
    k = 0
    for b, nodes in enumerate(bodies):
        for n in nodes:
            x, y = xs[n % nx], ys[n // nx]
            # w_n - w0 - rx*y + ry*x = 0
            for col, v in ((4 * n, 1.0), (m0 + 3 * b, -1.0), (m0 + 3 * b + 1, -y), (m0 + 3 * b + 2, x)):
                C_r.append(k); C_c.append(col); C_v.append(v)  # noqa: E702
            k += 1
    for (x, y) in HOLD:  # w = 0 at three feet
        C_r.append(k); C_c.append(4 * node_at(x, y)); C_v.append(1.0)  # noqa: E702
        k += 1
    C = sp.csr_matrix((C_v, (C_r, C_c)), shape=(k, ntot))
    Kfull = sp.bmat([[Kg, None], [None, sp.csr_matrix((3 * nb, 3 * nb))]], format="csr")
    A = sp.bmat([[Kfull, C.T], [C, None]], format="csc")
    lu = spla.splu(A)
    out = {}
    for case in ("x", "y", "z"):
        f = np.zeros(ntot + k)
        g0, b0 = m0, m0 + 3
        if case == "y":    # F along +y at the tip: the gantry takes a moment about x of -F*H, the bed +F*H
            f[g0 + 1], f[b0 + 1] = -F * H, F * H
        elif case == "x":  # F along +x: moment about y +F*H on the gantry, -F*H on the bed
            f[g0 + 2], f[b0 + 2] = F * H, -F * H
        else:              # F along -z (the tool pushed up by the work): gantry w up, bed down
            f[g0], f[b0] = F, -F
        u = lu.solve(f)
        w0g, rxg, ryg, w0b, rxb, ryb = u[m0:m0 + 6]
        if case == "y":
            tip = abs(rxg - rxb) * H
        elif case == "x":
            tip = abs(ryg - ryb) * H
        else:
            tip = abs((w0g - w0b))  # at x 0, y 0 the bodies' w are w0 (tip and work over the origin)
        react = u[ntot + k - len(HOLD):ntot + k]
        out[case] = (tip * 1000, react)
    print(f"plate solve, tied at {label}: mesh {nx} x {ny} nodes, {ndof} dofs")
    for case, (tip, react) in out.items():
        print(f"  {case}: {tip:6.2f} um at the tip from the base (30N, Z mid); hold reactions {np.round(react, 6)} N")
    return out


def member():
    """The 1-D reading: the base as a beam along x, 534 x 12, uprights' bolts at x -276 / 270.7, bed's at +-60."""
    b = Y1 - Y0
    Iy = b * T ** 3 / 12
    J = b * T ** 3 / 3 * (1 - 0.63 * T / b)
    xL, xR = -276.0, 270.7
    L_l, L_r = abs(xL) - 60.0, xR - 60.0
    span = xR - xL
    # Y: each upright's half of F*H runs as torsion from its bolts to the bed's rigid middle
    T_half = F * H / 2
    th_y = max(T_half * L_l, T_half * L_r) / (G * J)
    # X: the gantry's couple F*H as end forces P = F*H/span, each a cantilever from the bed (+-60) to the bolts
    P = F * H / span
    w_l, w_r = P * L_l ** 3 / (3 * E * Iy), P * L_r ** 3 / (3 * E * Iy)
    th_x = (w_l + w_r) / span
    # Z: F down the two uprights (F/2 each) as cantilevers from the bed: the bodies' relative w (at the uprights)
    w_z = (F / 2) * max(L_l, L_r) ** 3 / (3 * E * Iy)
    res = {"x": th_x * H * 1000, "y": th_y * H * 1000, "z": w_z * 1000}
    print(f"1-D member (Iy {Iy:.0f} mm4, J {J:.0f} mm4, G {G:.0f} MPa; arms {L_l:.0f} / {L_r:.1f}mm)")
    for case, v in res.items():
        print(f"  {case}: {v:6.2f} um; R2's band x0.3-x2: {0.3 * v:6.2f} to {2 * v:6.2f} um")
    return res


if __name__ == "__main__":
    import sys
    if "--converge" in sys.argv:
        for h in (12.0, 6.0, 4.0, 3.0):
            solve("bolts", f"bolts only, hmax {h}mm", hmax=h)
        raise SystemExit
    m = member()
    soft = solve("bolts", "bolts only (soft end)")
    solve("zones", "a 10mm square round each bolt (an M5 head's clamped zone)", r=5.0)
    solve("zones", "a 16mm square round each bolt", r=8.0)
    stiff = solve("patches", "footprints (stiff end)")
    print("summary (um at the tip, 30N, Z mid; scale by (h/135)^2 for another Z: low 95 -> x0.50, high 175 -> x1.68)")
    for case in ("x", "y", "z"):
        print(f"  {case}: member {m[case]:.2f} (band {0.3 * m[case]:.2f}-{2 * m[case]:.2f}); plate {stiff[case][0]:.2f} "
              f"(footprints) to {soft[case][0]:.2f} (bolts only)")
