"""Checker: a third, independent method for the plate coefficients (no FE, no Ritz).

Analytic series, unit square centred at the origin (|x|, |y| <= 1/2), D = 1, q = 1 or P = 1. All hyperbolic
terms are carried scaled by cosh(b/2), so nothing overflows; all edge projections are closed-form integrals.

1. SSSS (all edges simply supported), Levy single series in y-modes cos(b_n y), n odd, b_n = n pi: uniform load
   and a centre point load. Targets: 0.00406235 (Batista Table 2a; Timoshenko Table 8), 0.01160 (Table 23).
2. SSFF (x = 0, a simply supported; y = +-b/2 free), the classical Levy solution, for b/a = 0.01 .. 100:
   centre and free-edge midpoint, against Timoshenko Table 47 (nu = 0.3) and the strip limits.
3. Corner-supported square (all edges free, w = 0 at the four corners), by superposition (Gorman-style):
   w = w0 (the SSSS Levy solution for the same load) + sum_n A_n (f1 + g1) + B_n (f2 + g2), where
   f1 = cosh(b x) cos(b y), f2 = b x sinh(b x) cos(b y) and g1, g2 the same with x <-> y (double symmetry).
   Every added term vanishes at the corners; w0 vanishes on every edge. M_x = 0 and V_x = 0 on x = 1/2 are imposed
   by Galerkin projection on cos(b_k y), k odd, with closed-form integrals. The free edges are natural boundary
   conditions here, so the method shares nothing with the BFS FE or the research's Legendre Ritz.

A sympy cross-check of the hand-derived edge M_x and V_x of each family runs first.

Run:  cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
from __future__ import annotations

import numpy as np
import sympy as s

# ---------------- sympy check of the edge formulas (b = 3 pi and 5 pi, nu = 0.3) ----------------


def _sympy_check():
    X, Y, B, NU = s.symbols("x y b nu", real=True)
    fam = {"f1": s.cosh(B*X)*s.cos(B*Y), "f2": B*X*s.sinh(B*X)*s.cos(B*Y),
           "g1": s.cosh(B*Y)*s.cos(B*X), "g2": B*Y*s.sinh(B*Y)*s.cos(B*X)}
    worst = 0.0
    for n in (3, 5):
        b, nu, y0 = n*np.pi, 0.3, 0.37
        u, t, sg = b/2, np.tanh(b/2), (-1)**((n - 1)//2)
        ch0 = np.cosh(u)
        c = np.cosh(b*y0)/ch0
        sy = b*y0*np.sinh(b*y0)/ch0
        mine = {
            "f1": (-(1 - nu)*b**2*np.cos(b*y0), (1 - nu)*b**3*t*np.cos(b*y0)),
            "f2": (-b**2*(2 + (1 - nu)*u*t)*np.cos(b*y0), -b**3*((1 + nu)*t - (1 - nu)*u)*np.cos(b*y0)),
            "g1": (0.0, (1 - nu)*b**3*sg*c),
            "g2": (0.0, b**3*sg*((1 - nu)*sy + 2*(2 - nu)*c)),
        }
        for k, e in fam.items():
            Mx = -(s.diff(e, X, 2) + NU*s.diff(e, Y, 2))
            Vx = -(s.diff(e, X, 3) + (2 - NU)*s.diff(e, X, Y, 2))
            sub = {X: 0.5, Y: y0, B: b, NU: nu}
            ref = (float(Mx.subs(sub))/ch0, float(Vx.subs(sub))/ch0)
            for r, m in zip(ref, mine[k]):
                worst = max(worst, abs(r - m)/max(1.0, abs(r)))
    return worst


# ---------------- 1. SSSS Levy modes (scaled) ----------------


def ssss_mode(b, load, nu):
    """Mode cos(b y) of the SSSS plate: X(x) = Xp(x) + A cosh(bx) + Bc bx sinh(bx), |x| <= 1/2.
    Returns X(0), X'(1/2), X'''(1/2)."""
    u = b/2
    t = np.tanh(u)
    n = int(round(b/np.pi))
    if load == "uniform":
        p = 4/(n*np.pi)*(-1)**((n - 1)//2)           # 1 = sum p_n cos(b_n y) on |y| < 1/2
        Xp0, Xp_e, Xp2_e, Xp1_e, Xp3_e = p/b**4, p/b**4, 0.0, 0.0, 0.0
    else:                                             # unit point at the centre: line load 2 delta(x) per mode
        c = 1/(2*b**3)                                # decaying strip solution c (1 + b|x|) exp(-b|x|)
        e = np.exp(-u)
        Xp0 = c
        Xp_e = c*(1 + u)*e
        Xp1_e = -c*b**2*0.5*e
        Xp2_e = -c*b**2*(1 - u)*e
        Xp3_e = c*b**3*(2 - u)*e
    # scaled unknowns a = A cosh(u), bb = Bc cosh(u): X(1/2) = 0, X''(1/2) = 0
    M = np.array([[1.0, u*t], [1.0, 2 + u*t]])
    a, bb = np.linalg.solve(M, [-Xp_e, -Xp2_e/b**2])
    X0 = Xp0 + a/np.cosh(u) if u < 700 else Xp0
    X1 = Xp1_e + b*(a*t + bb*(t + u))
    X3 = Xp3_e + b**3*(a*t + bb*(3*t + u))
    return X0, X1, X3


def ssss(load, nu, nterms=20000):
    return sum(ssss_mode(n*np.pi, load, nu)[0] for n in range(1, 2*nterms, 2))


# ---------------- 2. SSFF Levy (scaled) ----------------


def ssff(ratio, nu, nterms=2000):
    """w at (a/2, 0) and (a/2, b/2) for a = 1 (the simply supported span), b = ratio (between the free edges)."""
    wc = we = 0.0
    for m in range(1, 2*nterms, 2):
        lam = m*np.pi
        c = 4/(np.pi**5*m**5)
        u = lam*ratio/2
        t = np.tanh(u)
        Mm = np.array([[(1 - nu), 2 + (1 - nu)*u*t], [-(1 - nu)*t, (1 + nu)*t - (1 - nu)*u]])
        a, bb = np.linalg.solve(Mm, [nu, 0.0])
        sm = (-1)**((m - 1)//2)
        wc += c*(1 + (a/np.cosh(u) if u < 700 else 0.0))*sm
        we += c*(1 + a + bb*u*t)*sm
    return wc, we


# ---------------- 3. corner-supported square ----------------


def corners(load, nu, N):
    n_odd = np.arange(1, 2*N, 2)
    bs = n_odd*np.pi
    us, ts = bs/2, np.tanh(bs/2)
    sg = (-1.0)**((n_odd - 1)//2)
    # unknowns z = [A_1..A_N, B_1..B_N]; rows: M_k then V_k, each the projection on cos(b_k y) over [0, 1/2]
    G = np.zeros((2*N, 2*N))
    rhs = np.zeros(2*N)
    for k in range(N):
        bk, uk, tk = bs[k], us[k], ts[k]
        G[k, k] = -(1 - nu)*bk**2/4
        G[k, N + k] = -bk**2*(2 + (1 - nu)*uk*tk)/4
        G[N + k, k] += (1 - nu)*bk**3*tk/4
        G[N + k, N + k] += -bk**3*((1 + nu)*tk - (1 - nu)*uk)/4
        # g-family on x = 1/2: closed-form projections of cosh(b_j y)/cosh(b_j/2) and b_j y sinh(b_j y)/cosh(b_j/2)
        b, tj = bs, ts
        den = b**2 + bk**2
        Ic = bk*sg[k]/den
        Is = b*bk*sg[k]*(tj/(2*den) - 2*b/den**2)
        G[N + k, :N] += (1 - nu)*b**3*sg*Ic
        G[N + k, N:] += b**3*sg*((1 - nu)*Is + 2*(2 - nu)*Ic)
        X0, X1, X3 = ssss_mode(bk, load, nu)
        rhs[N + k] = (X3 - (2 - nu)*bk**2*X1)/4      # = -(projection of V_x(w0)); V_x(w0)_k = -(X3 - (2-nu) b^2 X1)
    # column scaling for conditioning
    sc = np.concatenate([1/bs**3, 1/bs**3])
    z = np.linalg.solve(G*sc, rhs)*sc
    A, Bc = z[:N], z[N:]
    inv_ch = np.where(us < 700, 1/np.cosh(np.minimum(us, 700)), 0.0)
    wc = ssss(load, nu) + np.sum(2*A*inv_ch)
    we = np.sum(A + Bc*us*ts)                         # (1/2, 0): w0 = 0, the g-terms vanish on x = 1/2
    resid = np.linalg.norm(G @ z - rhs)/np.linalg.norm(rhs)
    return wc, we, resid


if __name__ == "__main__":
    print(f"0. sympy check of the hand-derived edge M_x, V_x (worst relative error): {_sympy_check():.1e}")
    print("1. SSSS square (Levy y-modes, 20000 terms)")
    print(f"   uniform centre  {ssss('uniform', 0.3):.8f}   (Batista 0.00406235; Timoshenko Table 8 0.00406)")
    print(f"   point   centre  {ssss('point', 0.3):.8f}   (Timoshenko Table 23 0.01160)")
    print("2. SSFF, nu = 0.3 (classical Levy, 2000 terms): b/a, centre, free-edge midpoint   [Timoshenko Table 47]")
    for ratio, tc, te in ((0.01, None, None), (0.5, 0.01377, 0.01443), (1.0, 0.01309, 0.01509),
                          (2.0, 0.01289, 0.01521), (100.0, 0.01302, 0.01522)):
        wc, we = ssff(ratio, 0.3)
        tab = f"({tc}, {te})" if tc else "(narrow-beam limit (5/384)/(1-nu^2) = %.6f)" % (5/384/0.91)
        print(f"   b/a={ratio:>6}: centre {wc:.8f}  free-edge mid {we:.8f}   table {tab}")
    print("3. corner-supported square by superposition, convergence in N (relative residual of the solve)")
    for load in ("uniform", "point"):
        for N in (5, 10, 20, 40, 80, 160):
            wc, we, r = corners(load, 0.3, N)
            print(f"   {load:7s} nu=0.3 N={N:3d}: centre {wc:.7f}  edge-mid {we:.7f}  (resid {r:.0e})")
    print("   nu sweep, uniform, N = 160 (Timoshenko Table 48 nu = 0.25: 0.0257; its nu = 0.3 text: 0.0249)")
    for nu in (0.0, 0.1, 0.2, 0.25, 0.3, 1/3, 0.4):
        wc, we, _ = corners("uniform", nu, 160)
        print(f"   nu={nu:.3f}: centre {wc:.7f}  edge-mid {we:.7f}")
    # the minimum over nu
    nus = np.linspace(0.25, 0.4, 151)
    vals = [corners("uniform", nu, 80)[0] for nu in nus]
    i = int(np.argmin(vals))
    print(f"   minimum over nu in [0.25, 0.4]: {vals[i]:.6f} at nu = {nus[i]:.3f}")
