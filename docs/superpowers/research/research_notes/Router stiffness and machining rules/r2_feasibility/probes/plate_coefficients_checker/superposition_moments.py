"""Checker: centre and mid-edge moments of the corner-supported square under a uniform load, by the superposition
series of superposition_plate.py (same w0 + A_n, B_n), against Timoshenko & Woinowsky-Krieger Table 48
(nu = 0.25: 0.1109, 0.1527), the text under it (nu = 0.3: 0.1090, 0.1404, Marcus 1932) and the investigator's FE.

Centre: M_x = M_y = -(w_xx + nu w_yy). Edge midpoint (1/2, 0) of the free edge x = 1/2: M_x = 0 there, so the moment
along the edge is M_y = -(1 - nu^2) w_yy, with w_yy = -sum b^2 (A + B u tanh u) (w0 and the g-terms vanish on it).

Run:  cd /Users/danibytes/workspace/aicad/.claude/worktrees/r2-feas && uv run python "<this file>"
"""
import numpy as np

import superposition_plate as sp


def coeffs(load, nu, N):
    # re-run the solve of sp.corners, keeping A and B
    n_odd = np.arange(1, 2*N, 2)
    bs = n_odd*np.pi
    us, ts = bs/2, np.tanh(bs/2)
    sg = (-1.0)**((n_odd - 1)//2)
    G = np.zeros((2*N, 2*N)); rhs = np.zeros(2*N)
    for k in range(N):
        bk, uk, tk = bs[k], us[k], ts[k]
        G[k, k] = -(1 - nu)*bk**2/4
        G[k, N + k] = -bk**2*(2 + (1 - nu)*uk*tk)/4
        G[N + k, k] += (1 - nu)*bk**3*tk/4
        G[N + k, N + k] += -bk**3*((1 + nu)*tk - (1 - nu)*uk)/4
        den = bs**2 + bk**2
        Ic = bk*sg[k]/den
        Is = bs*bk*sg[k]*(ts/(2*den) - 2*bs/den**2)
        G[N + k, :N] += (1 - nu)*bs**3*sg*Ic
        G[N + k, N:] += bs**3*sg*((1 - nu)*Is + 2*(2 - nu)*Ic)
        X0, X1, X3 = sp.ssss_mode(bk, load, nu)
        rhs[N + k] = (X3 - (2 - nu)*bk**2*X1)/4
    sc = np.concatenate([1/bs**3, 1/bs**3])
    z = np.linalg.solve(G*sc, rhs)*sc
    return bs, us, ts, z[:N], z[N:]


def w0_centre_curvatures(nu, nterms=4000):
    """w0 (SSSS, uniform) at the centre: w_xx = sum X_n''(0), w_yy = -sum b^2 X_n(0)."""
    wxx = wyy = 0.0
    for n in range(1, 2*nterms, 2):
        b = n*np.pi; u = b/2; t = np.tanh(u)
        p = 4/(n*np.pi)*(-1)**((n - 1)//2)
        a, bb = np.linalg.solve(np.array([[1.0, u*t], [1.0, 2 + u*t]]), [-p/b**4, 0.0])
        inv = 1/np.cosh(u) if u < 700 else 0.0
        wxx += b**2*(a + 2*bb)*inv
        wyy += -b**2*(p/b**4 + a*inv)
    return wxx, wyy


for nu in (0.25, 0.3):
    for N in (20, 80, 320):
        bs, us, ts, A, B = coeffs("uniform", nu, N)
        inv = np.where(us < 700, 1/np.cosh(np.minimum(us, 700)), 0.0)
        hxx = np.sum(2*bs**2*B*inv)            # homogeneous part: w_xx = w_yy = sum 2 b^2 B / cosh(b/2)
        w0xx, w0yy = w0_centre_curvatures(nu)
        Mc = -((w0xx + hxx) + nu*(w0yy + hxx))
        Me = (1 - nu**2)*np.sum(bs**2*(A + B*us*ts))
        print(f"nu={nu} N={N:3d}: M_centre {Mc:.5f}  M_edge-mid {Me:.5f}")
print("Timoshenko Table 48 (nu = 0.25): 0.1109, 0.1527;  text (nu = 0.3, Marcus): 0.1090, 0.1404")
print("investigator's FE n=128: nu=0.25 0.11075, 0.15206;  nu=0.3 0.11172, 0.15045")
