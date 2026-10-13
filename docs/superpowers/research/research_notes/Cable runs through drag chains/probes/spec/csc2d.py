"""W1 spec probe: a free span between two oriented points as the shortest CSC (arc, tangent, arc) at R, in a plane.
Checks: (1) the draft's filleted-polyline model under-counts; (2) the CSC length along a slide is not convex
(so corners are not exact); (3) it is 1-Lipschitz in the relative translation of its ends (the bound that makes
sampling safe); (4) the sampling error bound on a grid."""
import math
import random

TAU = 2 * math.pi


def left(u):
    return (-u[1], u[0])


def right(u):
    return (u[1], -u[0])


def add(a, b, s=1.0):
    return (a[0] + s * b[0], a[1] + s * b[1])


def sub(a, b):
    return (a[0] - b[0], a[1] - b[1])


def norm(a):
    return math.hypot(a[0], a[1])


def ang(a):
    return math.atan2(a[1], a[0])


def ccw(a, b):  # angle turning left from direction a to direction b, in [0, 2pi)
    return (ang(b) - ang(a)) % TAU


def cw(a, b):
    return (ang(a) - ang(b)) % TAU


def unit(a):
    n = norm(a)
    return (a[0] / n, a[1] / n)


def rot(a, t):
    c, s = math.cos(t), math.sin(t)
    return (c * a[0] - s * a[1], s * a[0] + c * a[1])


def csc(P, u, Q, v, R, max_turn=math.pi):
    """The shortest CSC from (P, u) to (Q, v) at R whose arcs each turn at most max_turn: (length, type, t1, s, t2),
    or None when none does."""
    best = None
    for kind in ("LSL", "RSR", "LSR", "RSL"):
        s1 = left if kind[0] == "L" else right
        s2 = left if kind[2] == "L" else right
        c1, c2 = add(P, s1(u), R), add(Q, s2(v), R)
        D = norm(sub(c2, c1))
        if kind in ("LSL", "RSR"):
            if D < 1e-12:
                continue
            d, s = unit(sub(c2, c1)), D
        else:
            if D < 2 * R:
                continue
            s = math.sqrt(D * D - 4 * R * R)
            base = unit(sub(c2, c1))
            d = None
            for a in (math.asin(2 * R / D), -math.asin(2 * R / D)):
                dd = rot(base, a)
                T1 = add(c1, s1(dd), -R)  # point on circle 1 where heading is dd: centre - R*side(dd)
                T2 = add(c2, s2(dd), -R)
                w = sub(T2, T1)
                if abs(w[0] * dd[1] - w[1] * dd[0]) < 1e-6 * max(1, s) and w[0] * dd[0] + w[1] * dd[1] > -1e-9:
                    d = dd
                    break
            if d is None:
                continue
        t1 = ccw(u, d) if kind[0] == "L" else cw(u, d)
        t2 = ccw(d, v) if kind[2] == "L" else cw(d, v)
        if t1 > max_turn + 1e-9 or t2 > max_turn + 1e-9:
            continue
        L = R * (t1 + t2) + s
        if best is None or L < best[0]:
            best = (L, kind, t1, s, t2)
    return best


def draft(P, u, Q, v, R):
    """The draft's model: the chord, less a fillet's saving at each end's turn."""
    d = unit(sub(Q, P))
    L = norm(sub(Q, P))
    for a, b in ((u, d), (d, v)):
        th = math.acos(max(-1, min(1, a[0] * b[0] + a[1] * b[1])))
        L -= 2 * R * math.tan(th / 2) - R * th if th < math.pi - 1e-6 else 0
    return L


print("(1) the draft's model against CSC (end free to arrive in its tangent: v = the CSC's own last heading)")
for R, Q in ((35, (0, 200)), (45, (0, 300)), (25, (100, -50))):
    P, u = (0.0, 0.0), (1.0, 0.0)
    # a free arriving direction: take the best over arriving headings (a point end)
    best = min((csc(P, u, Q, (math.cos(t), math.sin(t)), R) or (1e9,)) [0] for t in [i * TAU / 3600 for i in range(3600)])
    d = unit(sub(Q, P))
    print(f"  R{R} Q{Q}: CSC {best:.1f}, draft {draft(P, u, Q, d, R):.1f}, under by {best - draft(P, u, Q, d, R):.1f}")

print("\n(2) not convex along a slide: P=(0,0) heading +x, Q=(x, 120) heading -x (a U-turn), R=45")
xs = [x * 1.0 for x in range(-300, 301)]
Ls = [(csc((0, 0), (1, 0), (x, 120), (-1, 0), 45) or (float('nan'),))[0] for x in xs]
viol = 0
worst = 0.0
for i in range(1, len(xs) - 1):
    mid = (Ls[i - 1] + Ls[i + 1]) / 2
    if Ls[i] > mid + 1e-9:
        viol += 1
        worst = max(worst, Ls[i] - mid)
imax = max(range(len(xs)), key=lambda i: Ls[i])
print(f"  midpoint-convexity violations: {viol}; max over x at x={xs[imax]:.0f} ({Ls[imax]:.1f}), ends "
      f"{Ls[0]:.1f}, {Ls[-1]:.1f}")
# a case where the interior max beats both corners
found = None
rnd = random.Random(1)
for _ in range(20000):
    R = rnd.choice([20, 25, 35, 45])
    u = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    v = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    Q0 = (rnd.uniform(-300, 300), rnd.uniform(-300, 300))
    a = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    lo, hi = -rnd.uniform(20, 200), rnd.uniform(20, 200)
    vals = []
    ok = True
    for i in range(201):
        x = lo + (hi - lo) * i / 200
        r = csc((0, 0), u, add(Q0, a, x), v, R)
        if r is None:
            ok = False
            break
        vals.append(r[0])
    if not ok:
        continue
    inner = max(vals[1:-1])
    if inner > max(vals[0], vals[-1]) + 5:
        found = (R, u, v, Q0, a, lo, hi, inner, vals[0], vals[-1])
        break
if found:
    R, u, v, Q0, a, lo, hi, inner, v0, v1 = found
    print(f"  an interior maximum beats both stroke ends by {inner - max(v0, v1):.1f}mm (R{R}, stroke "
          f"{hi - lo:.0f}mm): corners are not exact")

print("\n(3) Lipschitz in the relative translation (arcs <= 180deg each)")
worst = 0.0
jumps = 0
n = 0
rnd = random.Random(2)
while n < 200000:
    R = rnd.choice([20, 25, 35, 45, 68])
    u = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    v = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    Q = (rnd.uniform(-400, 400), rnd.uniform(-400, 400))
    h = rnd.choice([0.01, 0.1, 1.0])
    dq = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    a = csc((0, 0), u, Q, v, R)
    b = csc((0, 0), u, add(Q, dq, h), v, R)
    if a is None or b is None:
        continue
    n += 1
    ratio = abs(a[0] - b[0]) / h
    if ratio > 1.0 + 1e-6:
        jumps += 1
        if ratio < 50:
            worst = max(worst, ratio)
print(f"  {n} pairs: |dL|/|dQ| above 1 in {jumps} ({100 * jumps / n:.3f}%), largest finite-ish ratio {worst:.3f}")

# where do the jumps happen? the 180deg cap makes the feasible set's edge a jump; how close are the ends then?
rnd = random.Random(3)
close = []
n = 0
while n < 200000:
    R = rnd.choice([20, 25, 35, 45, 68])
    u = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    v = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    Q = (rnd.uniform(-400, 400), rnd.uniform(-400, 400))
    h = 0.1
    dq = unit((rnd.uniform(-1, 1), rnd.uniform(-1, 1)))
    a = csc((0, 0), u, Q, v, R)
    b = csc((0, 0), u, add(Q, dq, h), v, R)
    if a is None or b is None:
        continue
    n += 1
    if abs(a[0] - b[0]) / h > 1 + 1e-6:
        close.append(norm(Q) / R)
close.sort()
print(f"  jumps at |PQ|/R: {['%.2f' % c for c in close[:5]]} .. {['%.2f' % c for c in close[-5:]]}")
