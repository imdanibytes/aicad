"""Pick a spring and its anchor geometry for each arm: the residual of k(L - c) moments against G sin(angle)
over the arm's range (G from balance_ok's first run), every limit springs_ok reads kept."""
import math, itertools, sys
import numpy as np
from aicad import mm
from aicad.kits import mech

def ok_spec(s):
    return all(c.ok for c in s.checks())

def run(name, G, rng, a_s, b_s):
    angs = np.radians(np.linspace(*rng, 25))
    best = []
    for d in [1.2, 1.4, 1.5, 1.6, 1.8, 2.0]:
        for C in [7, 8, 9, 10, 11, 12]:
            D = d * C
            for loops in ("half",):
                for ti in range(140, 30, -10):
                    s0 = mech.ExtensionSpec(d*mm, D*mm, 10, initial_stress=ti, loops=loops)
                    if ok_spec(s0): break
                for n in np.arange(6, 40, 1.0):
                    s = mech.ExtensionSpec(d*mm, D*mm, float(n), initial_stress=ti, loops=loops)
                    k = s.rate.value; L0 = s.free.value; F0 = s.initial.value
                    Ln = s.longest.value
                    lim = s.allowed  # body, bending, torsion
                    for a, b in itertools.product(a_s, b_s):
                        Qx, Qz = b*np.sin(angs), b*np.cos(angs)
                        L = np.hypot(Qx, Qz - a)
                        if L.min() < L0 + 1 or L.max() > Ln: continue
                        F = F0 + k*(L - L0)
                        arm = a*b*np.sin(angs)/L
                        M = F*arm / 1000.0
                        g = G*np.sin(angs)
                        res = np.abs(M - g).max()/g.max()
                        if res > 0.06: continue
                        Lm = L.max()
                        st = (s.stress(Lm*mm), s.hook_bending(Lm*mm), s.hook_torsion(Lm*mm))
                        st = [x.value if hasattr(x, "value") else x for x in st]
                        if any(x > l*0.97 for x, l in zip(st, lim)): continue
                        best.append((round(res, 4), d, D, n, ti, a, b, round(L0, 1), round(F0, 2), round(k, 4),
                                     round(L.min()), round(Lm), round(F.max(), 1)))
    best.sort()
    print(name)
    for r in best[:8]: print("  ", r)

run("lower", 2.12, (0, 75), [25, 30, 35, 40, 45, 50], [120, 140, 160, 180, 200])
run("upper", 1.33, (30, 150), [25, 30, 35, 40], [100, 120, 140, 160, 180])
