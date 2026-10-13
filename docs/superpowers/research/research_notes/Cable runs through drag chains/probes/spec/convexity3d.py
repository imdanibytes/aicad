import sys
import numpy as np
sys.path.insert(0, "/private/tmp/claude-501/-Users-danibytes-workspace-aicad/83aaa6e8-659e-40a9-882c-8819ae6e58e1/scratchpad/w1-spec")
from csc3d import solve, unit
rng = np.random.default_rng(12)
strokes = viol = 0
worst = 0.0
interior = 0.0
for _ in range(3000):
    R = rng.choice([20, 25, 35, 45])
    u, v = unit(rng.normal(size=3)), unit(rng.normal(size=3))
    Q0 = rng.uniform(-250, 250, size=3)
    a = unit(rng.normal(size=3))
    lo, hi = -rng.uniform(20, 150), rng.uniform(20, 150)
    xs = np.linspace(lo, hi, 101)
    L = [solve(np.zeros(3), u, Q0 + a * x, v, R) for x in xs]
    if any(l is None for l in L) or min(np.linalg.norm(Q0 + a * x) for x in xs) < 4 * R:
        continue
    strokes += 1
    e = max(L[i] - (L[i - 1] + L[i + 1]) / 2 for i in range(1, 100))
    if e > 1e-6:
        viol += 1
        worst = max(worst, e)
    j = int(np.argmax(L))
    if 0 < j < 100:
        interior = max(interior, L[j] - max(L[0], L[-1]))
print(f"3D feasible strokes {strokes}; not convex {viol}; worst midpoint excess {worst:.4f}; interior max over ends {interior:.4f}")
