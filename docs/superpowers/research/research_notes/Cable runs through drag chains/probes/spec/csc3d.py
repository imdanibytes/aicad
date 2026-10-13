"""3D arc-line-arc between oriented points: fixed point on the tangent's direction d, each arc in plane(u, d) and
plane(d, v), A = R tan(theta/2) (a + b). Checks the length is >= chord and 1-Lipschitz in Q's translation."""
import numpy as np

rng = np.random.default_rng(5)


def solve(P, u, Q, v, R, iters=400):
    d = (Q - P) / np.linalg.norm(Q - P)
    for _ in range(iters):
        t1 = np.arccos(np.clip(u @ d, -1, 1)); t2 = np.arccos(np.clip(d @ v, -1, 1))
        if t1 > np.pi - 1e-3 or t2 > np.pi - 1e-3:
            return None
        A1 = R * np.tan(t1 / 2) * (u + d); A2 = R * np.tan(t2 / 2) * (d + v)
        w = Q - P - A1 - A2
        n = np.linalg.norm(w)
        if n < 1e-9:
            return None
        dn = w / n
        if np.linalg.norm(dn - d) < 1e-13:
            break
        d = 0.5 * d + 0.5 * dn; d /= np.linalg.norm(d)
    else:
        return None
    t1 = np.arccos(np.clip(u @ d, -1, 1)); t2 = np.arccos(np.clip(d @ v, -1, 1))
    A1 = R * np.tan(t1 / 2) * (u + d); A2 = R * np.tan(t2 / 2) * (d + v)
    w = Q - P - A1 - A2
    s = w @ d
    if s < 0 or np.linalg.norm(w - s * d) > 1e-6:
        return None
    return R * (t1 + t2) + s


def unit(x):
    return x / np.linalg.norm(x)


worst, n, below = 0.0, 0, 0
for _ in range(40000):
    R = rng.choice([20, 25, 35, 45])
    u, v = unit(rng.normal(size=3)), unit(rng.normal(size=3))
    Q = rng.uniform(-400, 400, size=3)
    if np.linalg.norm(Q) < 4 * R:
        continue
    a = solve(np.zeros(3), u, Q, v, R)
    if a is None:
        continue
    if a < np.linalg.norm(Q) - 1e-6:
        below += 1
    h = rng.choice([0.01, 0.1, 1.0])
    dq = unit(rng.normal(size=3))
    b = solve(np.zeros(3), u, Q + h * dq, v, R)
    if b is None:
        continue
    n += 1
    worst = max(worst, abs(a - b) / h)
print(f"3D pairs {n}: largest |dL|/|dQ| {worst:.4f}; lengths below the chord: {below}")
