"""w_ins (largest inscribed circle diameter) for the fixtures whose answer is not a plain width, by brute force over
exact distance functions (numpy only, independent of OCCT and shapely): a 0.02mm grid over the cavity, then a
0.0005mm grid round the best point.
Run: cd <worktree> && uv run python "<probes>/pocket_width/truth_numeric.py" (the venv's numpy 2.5.3: the system
numpy 2.2.6 on Python 3.14 elides temporaries wrongly and mutates a function's array argument, giving wrong answers)
"""
import numpy as np


def seg_dist(px, py, ax, ay, bx, by):
    vx, vy = bx - ax, by - ay
    t = np.clip(((px - ax) * vx + (py - ay) * vy) / (vx * vx + vy * vy), 0, 1)
    return np.hypot(px - (ax + t * vx), py - (ay + t * vy))


def rect_inside(px, py, x0, x1, y0, y1):
    """distance from points inside the rectangle to its boundary (negative outside)."""
    return np.minimum.reduce([px - x0, x1 - px, py - y0, y1 - py])


def rounded_rect_sd(px, py, w, h, r):
    """signed distance (positive outside) to a w x h rectangle with r corners, centred at 0."""
    qx, qy = np.abs(px) - (w / 2 - r), np.abs(py) - (h / 2 - r)
    out = np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0)
    return out - r


def solve(clearance, box, step=0.02):
    """2 x the largest clearance over a grid of the box, refined round the best point."""
    x0, x1, y0, y1 = box
    X, Y = np.meshgrid(np.arange(x0, x1, step), np.arange(y0, y1, step))
    C = clearance(X.copy(), Y.copy())
    k = int(np.argmax(C))
    bx, by = float(X.flat[k]), float(Y.flat[k])
    X, Y = np.meshgrid(np.arange(bx - 0.05, bx + 0.05, 0.0005), np.arange(by - 0.05, by + 0.05, 0.0005))
    C = clearance(X.copy(), Y.copy())
    k = int(np.argmax(C))
    return 2 * float(C.flat[k]), (round(float(X.flat[k]), 3), round(float(Y.flat[k]), 3))


# F07: pocket x -20..20, y -15..15; island x -8..8, y -5..5
def f07(X, Y):
    inside = rect_inside(X, Y, -20, 20, -15, 15)
    dx = np.maximum(np.abs(X) - 8, 0); dy = np.maximum(np.abs(Y) - 5, 0)
    isl = np.hypot(dx, dy)
    isl = np.where((np.abs(X) <= 8) & (np.abs(Y) <= 5), -1, isl)
    return np.minimum(inside, isl)


# F09: pocket x -20..20, y -15..15; island circle (8, 3) r 5
def f09(X, Y):
    return np.minimum(rect_inside(X, Y, -20, 20, -15, 15), np.hypot(X - 8, Y - 3) - 5)


# F11: cross: union of x -18..18 / y -4..4 and x -4..4 / y -14..14
def f11(X, Y):
    a = rect_inside(X, Y, -18, 18, -4, 4)
    b = rect_inside(X, Y, -4, 4, -14, 14)
    inside_a, inside_b = a > 0, b > 0
    # distance to the union's boundary: for a point in the union, the distance to the nearest point outside both
    # = min over the outline's segments; the outline of the cross:
    pts = [(-18, -4), (-4, -4), (-4, -14), (4, -14), (4, -4), (18, -4), (18, 4), (4, 4), (4, 14), (-4, 14), (-4, 4),
           (-18, 4)]
    d = np.full(X.shape, np.inf)
    for (ax, ay), (bx, by) in zip(pts, pts[1:] + pts[:1]):
        d = np.minimum(d, seg_dist(X, Y, ax, ay, bx, by))
    return np.where(inside_a | inside_b, d, -1)


# F28: pocket rounded 40x30 r5; island rounded 16x10 r2
def f28(X, Y):
    return np.minimum(-rounded_rect_sd(X, Y, 40, 30, 5), rounded_rect_sd(X, Y, 16, 10, 2))


for name, f, box in (("F07", f07, (-20, 20, -15, 15)), ("F09", f09, (-20, 20, -15, 15)),
                     ("F11", f11, (-18, 18, -14, 14)), ("F28", f28, (-20, 20, -15, 15))):
    w, c = solve(f, box)
    print(f"{name}: w_ins = {w:.3f} at {c}")
