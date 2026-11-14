"""Search a spring's anchor and tail for an arm: max |tau_s/tau_g - 1| over the range."""
import math, sys
import numpy as np
from scipy.optimize import minimize

G = 81500.0  # music wire
def spring(d, D, n, ti=110.0, hook=None):
    k = G * d**4 / (8 * D**3 * n)
    F0 = math.pi * d**3 * ti / (8 * D)
    Di = D - d
    L0 = (n + 1) * d + 2 * Di  # inside the hooks
    return k, F0, L0

def err(p, C, lo, hi, d, D, n, out=False):
    ax, az, r, b0 = p
    k, F0, L0 = spring(d, D, n)
    worst = 0; rows = []
    for t in np.linspace(lo, hi, 25):
        th = math.radians(t)
        bx, bz = r * math.cos(th + b0), r * math.sin(th + b0)
        dx, dz = ax - bx, az - bz
        L = math.hypot(dx, dz)
        F = F0 + k * (L - L0)
        if L < L0 + 2: return 10 + (L0 + 2 - L)
        tau = (bx * dz - bz * dx) / L * F  # B x F (F along B->A)
        tg = C * math.cos(th)
        e = tau / tg - 1
        w = D / d; K = (w + 0.5) / (w - 0.75)
        stress = K * 8 * F * D / (math.pi * d**3)
        Rm = 2230 - 520 * math.log10(d)
        if stress > 0.40 * Rm: e += (stress / (0.40 * Rm) - 1) * 5
        C1 = D / d; KA = (4 * C1**2 - C1 - 1) / (4 * C1 * (C1 - 1))
        hook = F * (KA * 16 * D / (math.pi * d**3) + 4 / (math.pi * d**2))
        if hook > 0.68 * Rm: e += (hook / (0.68 * Rm) - 1) * 5
        rows.append((t, L, F, tau, tg, e))
        worst = max(worst, abs(e))
    return rows if out else worst

if __name__ == "__main__":
    C, lo, hi = float(sys.argv[1]), float(sys.argv[2]), float(sys.argv[3])
    best = None
    for d, D in [(1.2, 9), (1.4, 10), (1.4, 11), (1.6, 12), (1.8, 14)]:
        for n in range(16, 130, 6):
            for ax0 in (-50, -20, 10):
                for az0 in (-90, -60, -30):
                    for r0 in (35, 55):
                        x0 = [ax0, az0, r0, math.pi]
                        res = minimize(err, x0, args=(C, lo, hi, d, D, n), method="Nelder-Mead",
                                       options=dict(maxiter=600, xatol=0.01, fatol=1e-5))
                        ax, az, r, b0 = res.x
                        if ax < -70 or ax > 40 or az < -100 or az > -15 or r > 60 or r < 25: continue
                        if best is None or res.fun < best[0]:
                            best = (res.fun, d, D, n, res.x)
    print(best)
    f, d, D, n, x = best
    print("k F0 L0", spring(d, D, n))
    for row in err(x, C, lo, hi, d, D, n, out=True)[::4]:
        print(["%.3f" % v for v in row])
