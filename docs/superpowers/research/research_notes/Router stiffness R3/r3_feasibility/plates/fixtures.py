"""R3 feasibility (plates), item 1: the superelement against the plate fixtures. A unit square (a = 1, D = 1, ν 0.3):
(a) four corner patches, uniform load: 0.025507·q·a⁴/D (R2's three solves); (b) the same, a central point patch:
Li et al. 0.039142·P·a²/D; (c) all four edges simply supported (a rigid row of points along each edge): Batista's
0.00406235·q·a⁴/D. Convergence with N, with the patch size r -> 0, and the rigid/mean spread. The corner nodes are
held in translation (pinned) or in all six (fixed: a small clamped patch).

    uv run python tools/quiet.py "<this folder>/fixtures.py"  > fixtures.out.txt"""
import sys
import time
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).parent))
import plate_se as ps  # noqa: E402

ps.OPTS.update(orthonormal=False, fast=False, project=False)  # as run: the raw Legendre basis, the SVD condensation

NU = 0.3
T = 1.0
E = 12 * (1 - NU ** 2) / T ** 3  # D = 1
CORNER, LI, BATISTA = 0.025507, 0.039142, 0.00406235


def corner_patches(r, how, rings=2, per=8):
    out = []
    for sx in (-1, 1):
        for sy in (-1, 1):
            cx, cy = sx * 0.5, sy * 0.5
            pts, wts = ps.disc(cx, cy, r, rings, per)
            keep = (np.abs(pts[:, 0]) <= 0.5 + 1e-12) & (np.abs(pts[:, 1]) <= 0.5 + 1e-12)
            out.append(ps.Patch(np.array([cx, cy, 0.0]), pts[keep], wts[keep], how, name=f"c{sx}{sy}"))
    return out


def solve(N, patches, load, centre_r=0.0, centre_how="mean", hold="pinned", ng=None):
    """w at the centre (D = 1, a = 1, q or P = 1)."""
    ng = ng or max(40, N + 10)
    dom = ps.rect_domain(1.0, 1.0, T, ng)
    pats = list(patches)
    if load == "point":
        pts, wts = ps.disc(0.0, 0.0, centre_r, 2, 8)
        pats.append(ps.Patch(np.zeros(3), pts, wts, centre_how, name="centre"))
    t0 = time.perf_counter()
    Kq, info = ps.element(dom, pats, E, NU, N)
    nodes = len(pats)
    free = []
    for k, p in enumerate(pats):
        if p.name.startswith("c") and p.name != "centre":
            held = range(3) if hold == "pinned" else range(6)
            free += [6 * k + d for d in range(6) if d not in held]
        else:
            free += [6 * k + d for d in range(6)]
    f = np.zeros(6 * nodes)
    if load == "uniform":
        basis = info["basis"]
        Bw = basis.eval(dom.x, dom.y)["0"]
        F = np.zeros(3 * basis.n)
        F[:basis.n] = Bw @ dom.w
        fq, c0 = ps.field_load(info, F)
        f += fq
    else:
        f[6 * (nodes - 1) + 2] = 1.0
    q = np.zeros(6 * nodes)
    if free:
        q[free] = np.linalg.solve(Kq[np.ix_(free, free)], f[free])
    if load == "uniform":
        c = info["C"] @ q + c0
        basis = info["basis"]
        w0 = float(basis.eval(np.array([0.0]), np.array([0.0]))["0"][:, 0] @ c[:basis.n])
    else:
        w0 = float(q[6 * (nodes - 1) + 2])
    return w0, time.perf_counter() - t0, info


def edges(k, how="rigid"):
    out = []
    s = np.linspace(-0.5, 0.5, k)
    for name, pts in (("S", np.c_[s, -0.5 + 0 * s]), ("N", np.c_[s, 0.5 + 0 * s]), ("W", np.c_[-0.5 + 0 * s, s]),
                      ("E", np.c_[0.5 + 0 * s, s])):
        P = np.r_[pts.mean(axis=0), 0.0]
        out.append(ps.Patch(P, pts, np.ones(len(pts)), how, name="e" + name))
    return out


def ssss(N, k):
    dom = ps.rect_domain(1.0, 1.0, T, max(40, N + 10))
    pats = edges(k)
    Kq, info = ps.element(dom, pats, E, NU, N)
    basis = info["basis"]
    F = np.zeros(3 * basis.n)
    F[:basis.n] = basis.eval(dom.x, dom.y)["0"] @ dom.w
    _, c0 = ps.field_load(info, F)  # every edge node held in all six: w = 0 along each edge
    return float(basis.eval(np.array([0.0]), np.array([0.0]))["0"][:, 0] @ c0[:basis.n])


def main():
    print("(a) corners, uniform load: w_centre / (q a^4/D), against 0.025507")
    print("    N    r      rigid-pinned  mean-pinned  rigid-fixed  mean-fixed   (err %; time s)")
    for r in (0.1, 0.05, 0.02, 0.01, 0.005):
        for N in (12, 16, 20, 24, 28):
            row = []
            for how, hold in (("rigid", "pinned"), ("mean", "pinned"), ("rigid", "fixed"), ("mean", "fixed")):
                w, dt, _ = solve(N, corner_patches(r, how), "uniform", hold=hold)
                row.append((w, dt))
            print(f"   {N:2d}  {r:<6g} " + "  ".join(f"{w:.6f} ({(w / CORNER - 1) * 100:+.2f})" for w, _ in row)
                  + f"  [{sum(d for _, d in row):.2f}s]")
    print()
    print("(b) corners pinned (r 0.01, mean), central point patch of radius rc: w / (P a^2/D), against 0.039142")
    print("    N    rc      rigid centre        mean centre")
    for rc in (0.05, 0.02, 0.01, 0.005, 0.002):
        for N in (16, 20, 24, 28, 32):
            row = []
            for how in ("rigid", "mean"):
                w, dt, _ = solve(N, corner_patches(0.01, "mean"), "point", rc, how)
                row.append(w)
            print(f"   {N:2d}  {rc:<6g}  " + "   ".join(f"{w:.6f} ({(w / LI - 1) * 100:+.2f}%)" for w in row))
    print()
    print("(c) SSSS (a rigid row of k points along each edge, every edge node held): w / (q a^4/D), against 0.00406235")
    for N in (12, 16, 20, 24, 28):
        row = [ssss(N, k) for k in (N + 1, 2 * N, 60)]
        print(f"   N {N:2d}: " + "  ".join(f"k={k}: {w:.8f} ({(w / BATISTA - 1) * 100:+.3f}%)"
                                         for k, w in zip((N + 1, 2 * N, 60), row)))
    print()
    print("null space: four corner patches + centre, N 20, membrane on (rigid / mean), Jacobi-scaled spectrum's low end")
    for how in ("rigid", "mean"):
        pats = corner_patches(0.02, how)
        pts, wts = ps.disc(0.0, 0.0, 0.02, 2, 8)
        pats.append(ps.Patch(np.zeros(3), pts, wts, how))
        Kq, info = ps.element(ps.rect_domain(1, 1, T, 40), pats, E, NU, 20)
        nz, low = ps.null_count(Kq)
        Rm = ps.rigid_modes([p.P for p in pats])
        resid = np.linalg.norm(Kq @ Rm) / np.linalg.norm(Kq)
        print(f"  {how}: {nz} under 1e-10 of the largest; low end {np.array2string(low, precision=2)}; "
              f"|K·rigid|/|K| {resid:.1e}; B rank {info['rank']} of {info['rows']} rows, {info['coefs']} coefs")


if __name__ == "__main__":
    main()
