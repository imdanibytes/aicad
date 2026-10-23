"""Parametric T-slot outlines (Misumi family) built exactly in build123d (lines + arcs)."""
import math, json, sys
sys.path.insert(0, "/tmp/claude-0/r3-research/scripts")
from build123d import Rectangle, RectangleRounded, Polygon, Circle, Pos, Rot, Sketch
from extract import loops

def slot(h, s, t, c, k, st, cav=True):
    """An external slot on a module's +x face (module centre at origin): mouth + cavity, as one polygon."""
    r2 = math.sqrt(2)
    u1 = c / 2 + st / r2; vf = k - st / r2
    assert u1 <= h - t + 1e-9 and vf > 0, (u1, h - t, vf)
    up = [(k, vf), (u1, c / 2), (h - t, c / 2), (h - t, s / 2), (h + 1, s / 2)]
    pts = [(x, -y) for x, y in reversed(up)] + up
    return Polygon(*pts, align=None)

def joint_void(h, t, c, k, st, bw, bt=None):
    """The closed void at an internal joint between two modules facing along x (joint line x=0, modules at x=-h,+h,
    joint centred on y=0): the two facing cavities joined by the band |x|<t, |y|<bw."""
    r2 = math.sqrt(2); u1 = c / 2 + st / r2; vf = k - st / r2
    # cavity of module at x=-h facing +x, in joint coords x = u - h
    up = [(k - h, vf), (u1 - h, c / 2), (0.0, c / 2)]
    right = [(-x, y) for x, y in reversed(up)]
    half = up + right
    pts = half + [(x, -y) for x, y in reversed(half)]
    v = Polygon(*pts, align=None)
    if bw > c / 2:
        v = v + Rectangle(2 * (bt or t), 2 * bw)
    return v

def profile(nx, ny, W, s, t, c, k, st, bore, R, corner_hole=None, bw=None, centre_void=None, internal_bore=True, bt=None, joint_holes=True):
    """nx x ny modules of size W. Slots on every external module face; internal joints get joint voids."""
    h = W / 2
    face = RectangleRounded(nx * W, ny * W, R) if R > 0 else Rectangle(nx * W, ny * W)
    cs = [((i - (nx - 1) / 2) * W, (j - (ny - 1) / 2) * W) for i in range(nx) for j in range(ny)]
    cut = None
    def add(g):
        nonlocal cut
        cut = g if cut is None else cut + g
    sl = slot(h, s, t, c, k, st)
    for (x, y) in cs:
        for ang, (dx, dy) in ((0, (1, 0)), (90, (0, 1)), (180, (-1, 0)), (270, (0, -1))):
            nb = (x + dx * W, y + dy * W)
            internal = any(abs(nb[0] - a) < 1e-6 and abs(nb[1] - b) < 1e-6 for a, b in cs)
            if not internal:
                add(Pos(x, y) * Rot(0, 0, ang) * sl)
            elif dx > 0 or dy > 0:
                jv = joint_void(h, t, c, k, st, bw if bw is not None else c / 2, bt)
                add(Pos(x + dx * h, y + dy * h) * Rot(0, 0, ang) * jv)
        if bore: add(Pos(x, y) * Circle(bore / 2))
        if corner_hole:
            d, p = corner_hole
            for sx in (1, -1):
                for sy in (1, -1):
                    hx, hy = x + sx * p, y + sy * p
                    on_outer = abs(abs(hx) - (nx * W / 2 - (h - p))) < 1e-6 and abs(abs(hy) - (ny * W / 2 - (h - p))) < 1e-6
                    if joint_holes or on_outer:
                        add(Pos(hx, hy) * Circle(d / 2))
    if centre_void is not None:
        for (x, y) in cs:  # voids at interior lattice points where 4 modules meet
            pass
        for px in [(i - (nx - 2) / 2) * W for i in range(nx - 1)]:
            for py in [(j - (ny - 2) / 2) * W for j in range(ny - 1)]:
                cvs, cva = (centre_void, 45) if not isinstance(centre_void, tuple) else centre_void
                add(Pos(px, py) * Rot(0, 0, cva) * Rectangle(cvs, cvs))
    sk = face - cut
    fs = sk.faces()
    return fs

def dump(fs, path, axis=2):
    assert len(fs) == 1, len(fs)
    L = loops(fs[0].wrapped, axis, 0.002)
    json.dump(L, open(path, "w"))
    return fs[0].area
