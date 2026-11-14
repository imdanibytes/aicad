"""Global search (differential evolution) of a spring's anchor, tail and coils for an arm."""
import math, sys
import numpy as np
from scipy.optimize import differential_evolution
from opt import spring

def worst(p, C, lo, hi, d, D, rows=False):
    ax, az, r, b0, n = p
    n = round(n)
    k, F0, L0 = spring(d, D, n)
    w = D / d; K = (w + 0.5) / (w - 0.75)
    Rm = 2230 - 520 * math.log10(d)
    C1 = D / d; KA = (4 * C1**2 - C1 - 1) / (4 * C1 * (C1 - 1))
    out, pen = [], 0.0
    for t in np.linspace(lo, hi, 30):
        th = math.radians(t)
        bx, bz = r * math.cos(th + b0), r * math.sin(th + b0)
        dx, dz = ax - bx, az - bz
        L = math.hypot(dx, dz)
        if L < L0 + 2:
            pen += (L0 + 2 - L)
            L = L0 + 2
        F = F0 + k * (L - L0)
        tau = (bx * dz - bz * dx) / L * F
        e = tau / (C * math.cos(th)) - 1
        body = K * 8 * F * D / (math.pi * d**3)
        hook = F * (KA * 16 * D / (math.pi * d**3) + 4 / (math.pi * d**2))
        pen += max(0, body / (0.40 * Rm) - 1) + max(0, hook / (0.68 * Rm) - 1)
        out.append((t, L, F, tau, e, body, hook))
    if rows:
        return out, (k, F0, L0, n)
    return max(abs(o[4]) for o in out) + 10 * pen

C, lo, hi = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
azlo = float(sys.argv[4]) if len(sys.argv) > 4 else -130
best = None
for d, D in [(1.0, 8), (1.2, 9), (1.2, 10), (1.4, 10), (1.4, 12), (1.6, 12)]:
    res = differential_evolution(worst, [(-80, 40), (azlo, -20), (20, 70), (math.pi / 2, 3 * math.pi / 2), (10, 150)],
                                 args=(C, lo, hi, d, D), seed=1, maxiter=300, popsize=25, tol=1e-7, polish=True)
    print(d, D, res.fun, res.x, flush=True)
    if best is None or res.fun < best[0]:
        best = (res.fun, d, D, res.x)
f, d, D, x = best
rows, (k, F0, L0, n) = worst(x, C, lo, hi, d, D, rows=True)
print("BEST", f, "d", d, "D", D, "n", n, "anchor", x[0], x[1], "r", x[2], "beta", math.degrees(x[3]))
print("k F0 L0", k, F0, L0)
for r in rows[::6] + [rows[-1]]:
    print(["%.3f" % v for v in r])
