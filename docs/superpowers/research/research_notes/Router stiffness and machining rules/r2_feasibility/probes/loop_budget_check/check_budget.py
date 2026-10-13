"""Scratch (R2 feasibility, loop_budget checker): re-derives loop_budget.md's numbers independently where it can, and
probes the places budget.py may be wrong. Imports the investigator's budget.py and plate_fe.py unchanged (read-only).

    cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"

1. The joints' "contact far edge" variant: budget.joint_c6 takes (half-width along a, half-width along b); for both
   face-to-face groups the call passes them swapped (Z bed: a = -z, b = -x, but (70, 125) is passed; Y bed: a = y,
   b = -x, but (124, 250) is passed). Recomputed with the right order.
2. The Z cut's base term: budget.py prices only each foot's sink w0 under its share of F; the tip (y 0) is 180mm in
   front of the feet's centre (y 180), so each foot also carries Mx = -180·share·F, which tilts the base about x and
   moves the tip by θx·180. Recomputed from the same plate FE flexibility with (V, Mx) together; likewise the feet's
   rocking (budget.ROCK_SOFT) and the uprights' in-plane bending under that moment.
3. Closed forms: the cutter, the beam's torsion, the portal (fixed / pinned feet, rigid beam), the nut by M39 with
   Hiwin's own K (the research's 46-100 rests on Hiwin 12-4B1's 182 N/µm, not TBI's 255).
4. J of X's U by a second solve: vertex-centred FD (boundary on the nodes, second order), with Richardson.
5. FE mesh convergence: X's plate (soft end) and the table at twice the mesh.
6. Closure preloads the investigator did not list: the beam's end joints under the Y cut (about z, across the 53mm
   face) and under the X cut's couple F·165 (about z).
"""
import math
import os
import sys

import numpy as np
import scipy.sparse as sp
import scipy.sparse.linalg as spla

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "loop_budget"))
import budget as B  # noqa: E402
from plate_fe import Plate  # noqa: E402

F = 30.0


def edge_variant():
    print("== 1. joints about the contact's far edge, half-widths in the right order ==")
    for axis, (xp, yp) in (("x", (-150.0, -150.0)), ("y", (0.0, -150.0)), ("z", (-150.0, -150.0))):
        d = B.DIRS[axis]
        zt = B.TIP_Z0 + B.Z_LOW
        tip = np.array([xp, 0.0, zt])
        work = np.array([xp, 0.0, B.WORK_Z])
        p_j = np.array([xp, B.ZB_FACE_Y, B.BEAM_Z])
        pts = [(xp + sx * B.ZB_BOLTS[0], B.ZB_FACE_Y, B.BEAM_Z + sz * B.ZB_BOLTS[1]) for sx in (-1, 1) for sz in (-1, 1)]
        out = {}
        for label, zc, yc in (("centroid", None, None), ("edge as budget.py passes it", (70.0, 125.0), (124.0, 250.0)),
                              ("edge, corrected", (122.5, 70.0), (250.0, 124.0))):
            cz = B.joint_c6((0, 1, 0), pts, B.K_S[0], zc)
            cy = B.joint_c6((0, 0, 1), [(x, y, 0.0) for x, y in B.YB_BOLTS], B.K_S[0], yc)
            zb = B.along(cz, tip - p_j, d) * F * 1000
            yb = B.along(cy, work, d) * F * 1000
            out[label] = (zb, yb)
        # the beam-upright joints (X only): budget.py's edge form is already right (lever along z, half-height 60)
        T_c = B.budget(axis, xp, yp, B.Z_LOW, F)["beam–upright joints"][1]
        T_e = B.budget(axis, xp, yp, B.Z_LOW, F, joints="edge")["beam–upright joints"][1]
        for label, (zb, yb) in out.items():
            bu = T_c if label == "centroid" else T_e
            print(f"  {axis} at x {xp:+.0f} y {yp:+.0f}, {label:28s}: Z bed–X plate {zb:6.2f}, Y bed–base {yb:5.2f}, "
                  f"beam–upright {bu:5.2f}; the three {zb + yb + bu:6.2f} µm")
        # totals of the edge variant, corrected
        T = B.budget(axis, xp, yp, B.Z_LOW, F, joints="edge")
        lo, hi = B.totals(T)
        zb_b, yb_b = out["edge as budget.py passes it"]
        zb_c, yb_c = out["edge, corrected"]
        hi_c = hi - zb_b - yb_b + zb_c + yb_c
        print(f"    edge-variant total: budget.py {lo:.1f}–{hi:.1f}; corrected {lo:.1f}–{hi_c:.1f} µm")


def z_base():
    print("\n== 2. the Z cut's base: the feet's Mx (the tip 180mm in front of the feet) ==")
    zt = B.TIP_Z0 + B.Z_LOW
    EI_strong = B.E_AL * B.UP_T * B.UP_W**3 / 12
    for F_, allow, case in ((30.0, 100.0, "wood"), (15.0, 25.0, "aluminium")):
        worst = None
        for xp, yp, _ in B.POSES:
            T = B.budget("z", xp, yp, B.Z_LOW, F_)
            lo, hi = B.totals(T)
            a_b, b_b = xp - B.BEAM_X[0], B.BEAM_X[1] - xp
            sh = np.array([b_b / B.BEAM_L, a_b / B.BEAM_L])
            add = []
            for end in ("stiff", "soft"):
                f = B.fe("base", end)
                v = np.array([sh[0], sh[0] * (0.0 - 180.0), 0.0, sh[1], sh[1] * (0.0 - 180.0), 0.0])
                full = float(v @ f @ v) * F_ * 1000
                w0 = float(sh @ f[np.ix_([0, 3], [0, 3])] @ sh) * F_ * 1000
                add.append(full - w0)
            rock = F_ * float(sh @ sh) * 180.0**2 / B.ROCK_SOFT * 1000
            upr = F_ * float(sh @ sh) * 180.0**2 * B.BEAM_Z / EI_strong * 1000
            lo2, hi2 = lo + add[0] + upr, hi + add[1] + rock + upr
            row = (hi2, xp, yp, lo, hi, add, rock, upr, lo2)
            if worst is None or hi2 > worst[0]:
                worst = row
        hi2, xp, yp, lo, hi, add, rock, upr, lo2 = worst
        v = B.verdict(lo2, hi2, allow)
        be = B.break_even(lo2, hi2, allow, F_)[0]
        print(f"  {case}: worst pose x {xp:+.0f} y {yp:+.0f}: budget.py {lo:.1f}–{hi:.1f} µm; base Mx adds "
              f"{add[0]:.2f}–{add[1]:.2f}, feet rocking 0–{rock:.2f}, uprights in plane {upr:.2f} -> {lo2:.1f}–{hi2:.1f}"
              f" µm against {allow:g}: {v}; nose break-even {be if be is None else round(be, 2)} N/µm")
    for xp in (-150.0, 0.0):
        f = B.fe("base", "soft")
        a_b, b_b = xp - B.BEAM_X[0], B.BEAM_X[1] - xp
        sh = np.array([b_b / B.BEAM_L, a_b / B.BEAM_L])
        print(f"  check: base soft, x {xp:+.0f}: foot tilt about x {1 / f[1, 1] / 1e6:.0f} kN·m/rad (left); "
              f"w0-only {float(sh @ f[np.ix_([0, 3], [0, 3])] @ sh) * 30e3:.2f} µm")


def closed_forms():
    print("\n== 3. closed forms ==")
    for k in (0.8, 0.7):
        de = k * 6.35
        I = math.pi * de**4 / 64
        print(f"  cutter Ø{de:.3f}: 30N·45.5³/(3·600000·I) = {30 * 45.5**3 / (3 * 600000 * I) * 1000:.2f} µm")
    a, b, L = 235.0, 229.7, 464.7
    for J, lab in ((605500.0, "Prandtl 60.55"), (613000.0, "slicer 61.3"), (570000.0, "Roark 57.0")):
        print(f"  torsion, Y cut, x 0, J {lab}: 30·183.5²·a·b/(G·J·L) = "
              f"{30 * 183.5**2 * a * b / (26000 * J * L) * 1000:.2f} µm")
    EI = 69000 * 160 * 15**3 / 12
    h = 272.5
    print(f"  portal, rigid beam, feet fixed: (F/2)h³/(12EI) = {15 * h**3 / (12 * EI) * 1000:.2f} µm; "
          f"pinned: (F/2)h³/(3EI) = {15 * h**3 / (3 * EI) * 1000:.2f} µm; h 212.5 fixed "
          f"{15 * 212.5**3 / (12 * EI) * 1000:.2f} µm")
    for K, lab in ((255000.0, "TBI 255"), (182000.0, "Hiwin 12-4B1 182")):
        for Fa in (15.0, 30.0, 50.0, 500.0):
            k_lo = 0.8 * K * (Fa / (0.28 * 5800)) ** (1 / 3) / 1000
            k_hi = 0.8 * K * (Fa / (0.28 * 8850)) ** (1 / 3) / 1000
            print(f"  nut M39, K {lab}, Fa {Fa:g}N: {k_hi:.1f}–{k_lo:.1f} N/µm (Ca 8.85 / 5.8kN)")
    # the research's 46-100: back out the C it used from Kn(500N) = 99.8 with K 182
    C = 500 / (0.28 * (99.8 / (0.8 * 182)) ** 3)
    print(f"  the research's Kn 99.8 at 500N with K 182 implies C = {C:.0f}N; at 50N that gives "
          f"{0.8 * 182 * (50 / (0.28 * C)) ** (1 / 3):.1f} N/µm")
    # drive at a 357.5 with the Hiwin-K nut at 30N, soft end
    root, ca = 9.7, 8850.0
    A = math.pi * root**2 / 4
    ks = A * 206000 / 357.5
    kn = 0.8 * 182000 * (30 / (0.28 * ca)) ** (1 / 3)
    kc = 380000 * (2 * math.pi / 4) ** 2
    kt = 80000 * math.pi * root**4 / 32 / (357.5 + 36.5) * (2 * math.pi / 4) ** 2
    k = 1 / (1 / ks + 1 / kn + 1 / 65000 + 1 / kc + 1 / kt)
    print(f"  drive at a 357.5, 30N, soft end with Hiwin's K: {k / 1000:.1f} N/µm -> {30 / k * 1000:.2f} µm "
          f"(budget.py 15.7 N/µm, 1.91 µm)")


def j_vertex(width, depth, h, pieces):
    """Prandtl φ on nodes, second order for a union of grid-aligned rectangles: a node is interior when all four
    cells around it are inside the union; every other node (the boundary) has φ = 0. J = 2∫φ dA by the trapezoid
    rule (each interior node carries h² of area)."""
    nx, ny = int(round(width / h)), int(round(depth / h))
    xc = (np.arange(nx) + 0.5) * h
    yc = (np.arange(ny) + 0.5) * h
    XC, YC = np.meshgrid(xc, yc)
    cell = np.zeros(XC.shape, bool)
    for u0, u1, v0, v1 in pieces:
        cell |= (XC >= u0) & (XC <= u1) & (YC >= v0) & (YC <= v1)
    interior = np.zeros((ny + 1, nx + 1), bool)
    interior[1:ny, 1:nx] = cell[:-1, :-1] & cell[1:, :-1] & cell[:-1, 1:] & cell[1:, 1:]
    idx = -np.ones(interior.shape, int)
    nodes = np.argwhere(interior)
    idx[interior] = np.arange(len(nodes))
    rows, cols, vals = [], [], []
    for k, (i, j) in enumerate(nodes):
        rows.append(k), cols.append(k), vals.append(-4.0)
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            if interior[i + di, j + dj]:
                rows.append(k), cols.append(idx[i + di, j + dj]), vals.append(1.0)
    A = sp.csr_matrix((vals, (rows, cols)), shape=(len(nodes), len(nodes)))
    phi = spla.spsolve(A.tocsc(), -2.0 * h * h * np.ones(len(nodes)))
    return 2.0 * phi.sum() * h * h


def j_check():
    print("\n== 4. J by a vertex-centred FD (second order) ==")
    sq = [(0, 40, 0, 40)]
    js = [j_vertex(40, 40, h, sq) for h in (1.0, 0.5)]
    print(f"  40x40 square: {js[0]:,.0f}, {js[1]:,.0f} -> Richardson (2nd order) {js[1] + (js[1] - js[0]) / 3:,.0f}; "
          f"Roark 359,936")
    u = [(0, 120, 0, 14), (0, 28, 14, 53), (92, 120, 14, 53)]
    js = [j_vertex(120, 53, h, u) for h in (1.0, 0.5, 0.25)]
    r1 = js[1] + (js[1] - js[0]) / 3
    r2 = js[2] + (js[2] - js[1]) / 3
    print(f"  X's U 120 x 53: {', '.join(f'{j / 1e4:.2f}' for j in js)} cm⁴ -> Richardson {r1 / 1e4:.2f}, "
          f"{r2 / 1e4:.2f} cm⁴ (investigator's cell-centred extrapolation 60.55)")


def fe_convergence():
    print("\n== 5. plate FE at twice the mesh ==")
    # X's plate, soft end: the investigator's model at 30 x 49 (5mm) and 60 x 98 (2.5mm)
    for nx, ny in ((30, 49), (60, 98)):
        p = Plate(-75.0, 75.0, -122.5, 122.5, 12.0, B.E_AL, B.NU_AL, nx, ny)
        blocks = [(sx * 50.0, v - B.BEAM_Z) for sx in (-1, 1) for v in B.X_RAIL_Z]
        screws = [(u + du, v + dv) for u, v in blocks for du in (-10.0, 10.0) for dv in (-10.0, 10.0)]
        body = dict(points=[(sx * B.ZB_BOLTS[0], sz * B.ZB_BOLTS[1]) for sx in (-1, 1) for sz in (-1, 1)],
                    at=(0.0, 0.0))
        f = p.flexibility(points=screws, bodies=[body])
        # Y cut at x 0: V = F (along -y: w), Mu (about x) = F·(z_tip - 272.5) as θu's conjugate
        v = np.array([-1.0, (89.0 - 272.5), 0.0])
        # the tip's y motion: w0·(-1) + θu·(z_tip - 272.5)·... use budget's own transform for parity
        Tm = np.zeros((6, 3))
        Tm[:3, 0] = (0, -1, 0)
        Tm[3:, 1] = (1, 0, 0)
        Tm[3:, 2] = (0, 0, 1)
        C6 = Tm @ f @ Tm.T
        y = B.along(C6, np.array([0.0, 0.0, 89.0]) - np.array([0.0, B.ZB_FACE_Y, B.BEAM_Z]), B.DIRS["y"]) * 30e3
        print(f"  X plate, soft end, Y cut x 0, mesh {nx}x{ny}: {y:.2f} µm")
    for n in (68, 136):
        p = Plate(-170.0, 170.0, -170.0, 170.0, 12.0, B.E_AL, B.NU_AL, n, n)
        blocks = [(sx * B.Y_RAIL_X, sy * B.Y_CS / 2) for sx in (-1, 1) for sy in (-1, 1)]
        screws = [(u + du, v + dv) for u, v in blocks for du in (-10.0, 10.0) for dv in (-10.0, 10.0)]
        w = p.point_flexibility((-150.0, 150.0), points=screws)
        print(f"  table, soft end, work at (-150, 150), mesh {n}x{n}: {w * 30e3:.2f} µm")


def closures():
    print("\n== 6. closure preloads not listed (M_dec ≈ ΣF_p·b/6, F_p ≥ 6M/(n·b)) ==")
    a, b, L = 235.0, 229.7, 464.7
    M_y = F * a * b**2 / L**2                       # fixed-end moment of the beam under the Y cut, about z
    print(f"  beam end, Y cut at x 0: fixed-end moment about z {M_y / 1000:.2f} N·m over the 53mm face: "
          f"F_p ≥ {6 * M_y / (4 * 53):.0f}N a screw")
    M0 = F * 165.0                                  # the X cut's couple about z at mid-span
    print(f"  beam end, X cut's couple F·165 at mid-span: end moment M0/4 {M0 / 4 / 1000:.2f} N·m over 53mm: "
          f"F_p ≥ {6 * M0 / 4 / (4 * 53):.0f}N a screw")
    print(f"  an M5 at 0.5 N·m, K 0.2–0.3: {500 / (0.3 * 5):.0f}–{500 / (0.2 * 5):.0f}N")


if __name__ == "__main__":
    edge_variant()
    z_base()
    closed_forms()
    j_check()
    fe_convergence()
    closures()
