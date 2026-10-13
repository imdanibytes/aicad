import math, random, sys
sys.path.insert(0, "/private/tmp/claude-501/-Users-danibytes-workspace-aicad/83aaa6e8-659e-40a9-882c-8819ae6e58e1/scratchpad/w1-spec")
from csc2d import csc, unit, add, norm
rnd = random.Random(7)
best = (0, None)
tries = 0
for _ in range(60000):
    R = rnd.choice([20, 25, 35, 45])
    u = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    v = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    Q0 = (rnd.uniform(-250, 250), rnd.uniform(-250, 250))
    a = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    lo, hi = -rnd.uniform(20, 150), rnd.uniform(20, 150)
    vals = []
    for i in range(101):
        x = lo + (hi - lo) * i / 100
        r = csc((0, 0), u, add(Q0, a, x), v, R)
        if r is None:
            vals = None
            break
        vals.append(r)
    if vals is None:
        continue
    tries += 1
    L = [r[0] for r in vals]
    gap = max(L[1:-1]) - max(L[0], L[-1])
    if gap > best[0]:
        i = max(range(1, 100), key=lambda i: L[i])
        best = (gap, (R, vals[0][1], vals[i][1], vals[-1][1], round(norm(Q0) / R, 2)))
print("feasible strokes", tries, "largest interior excess over the stroke ends", round(best[0], 2), best[1])
