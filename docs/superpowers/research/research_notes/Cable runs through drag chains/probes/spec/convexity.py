import math, random, sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-danibytes-workspace-aicad/83aaa6e8-659e-40a9-882c-8819ae6e58e1/scratchpad/w1-spec")
from csc2d import csc, unit, add, norm
rnd = random.Random(11)
viol, strokes, worst, ex = 0, 0, 0.0, None
imax_ex = 0.0
for _ in range(20000):
    R = rnd.choice([20, 25, 35, 45])
    u = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    v = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    Q0 = (rnd.uniform(-250, 250), rnd.uniform(-250, 250))
    a = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    lo, hi = -rnd.uniform(20, 150), rnd.uniform(20, 150)
    xs = [lo + (hi - lo) * i / 200 for i in range(201)]
    rs = [csc((0, 0), u, add(Q0, a, x), v, R) for x in xs]
    if any(r is None for r in rs):
        continue
    strokes += 1
    L = [r[0] for r in rs]
    bad = False
    for i in range(1, 200):
        e = L[i] - (L[i - 1] + L[i + 1]) / 2
        if e > 1e-7:
            bad = True
            if e > worst:
                worst, ex = e, (R, rs[i - 1][1], rs[i][1], rs[i + 1][1], round(min(norm(add(Q0, a, x)) for x in xs) / R, 2))
    viol += bad
    j = max(range(201), key=lambda i: L[i])
    if 0 < j < 200:
        imax_ex = max(imax_ex, L[j] - max(L[0], L[-1]))
print(f"feasible strokes {strokes}; strokes not convex {viol}; worst midpoint excess {worst:.4f}mm {ex}; "
      f"largest interior max over the ends {imax_ex:.4f}mm")
