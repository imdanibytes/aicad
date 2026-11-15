"""The blower's numbers and outlines, in plain mm (floats): the blade's arc and the volute's spiral.

Axes: the motor's shaft along +z (its face at z 0), the impeller turning right-handed about +z (anticlockwise seen
from the front, +z). The volute's tongue at TONGUE_DEG, its spiral growing anticlockwise from there; the outlet duct
runs along +y from the end of the turn (the +x axis)."""
import math

# --- the impeller (the single-arc backward-curved blade: Eck, "Fans" (1973), the circular-arc blade) -------------
R1 = 32.0        # blade inlet radius (the eye's 31 + 1)
R2 = 60.0        # blade tip radius (120mm across: given)
BETA1 = 30.0     # inlet blade angle from the tangent, deg (typical 25 to 35 for backward blades)
BETA2 = 35.0     # outlet blade angle from the tangent, deg (typical 30 to 40)
BLADE_T = 2.0    # blade thickness (five perimeters at 0.4mm)
BLADES = 12

def blade_arc():
    """The blade's centre-line arc: (centre, radius, start point at R1, end point at R2), the start on +x.

    Arc radius from the two blade angles (Eck): R = (r2^2 - r1^2) / (2 (r2 cos b2 - r1 cos b1)). The centre lies at
    angle b1 off the inward radial at the inlet, on the side that makes the blade trail the rotation (+z turning)."""
    b1, b2 = math.radians(BETA1), math.radians(BETA2)
    rad = (R2 ** 2 - R1 ** 2) / (2 * (R2 * math.cos(b2) - R1 * math.cos(b1)))
    p1 = (R1, 0.0)
    best = None
    for sign in (1, -1):
        d = (-math.cos(b1), sign * math.sin(b1))       # from p1 toward the centre: b1 off the inward radial
        c = (p1[0] + rad * d[0], p1[1] + rad * d[1])
        for p2 in circle_meet(c, rad, R2):
            th = math.atan2(p2[1], p2[0])
            if th < 0 and (best is None or abs(th) < abs(best[3])):
                best = (c, rad, p2, th)
    c, rad, p2, th = best
    return c, rad, p1, p2


def circle_meet(c, rc, r):
    """Where the circle about c of radius rc meets the circle about the origin of radius r."""
    d = math.hypot(*c)
    a = (r * r - rc * rc + d * d) / (2 * d)
    h2 = r * r - a * a
    if h2 < 0:
        return []
    h = math.sqrt(h2)
    ux, uy = c[0] / d, c[1] / d
    bx, by = a * ux, a * uy
    return [(bx - h * uy, by + h * ux), (bx + h * uy, by - h * ux)]


def blade_outline(grow=0.0, r_in=None, r_out=None):
    """The blade's outline: two arcs about one centre (the arc radius +- (t/2 + grow)), each from R1 to R2, closed
    by short lines at the ends. Returns (centre, radius, (inner arc at R1, at R2), (outer arc at R1, at R2))."""
    c, rad, _p1, _p2 = blade_arc()

    def ends(rr):
        a = [p for p in circle_meet(c, rr, r_in or R1) if p[0] > 0 and abs(p[1]) < 10]
        b = [p for p in circle_meet(c, rr, r_out or R2) if -1.5 < math.atan2(p[1], p[0]) < 0]
        return a[0], b[0]

    return c, rad, ends(rad - BLADE_T / 2 - grow), ends(rad + BLADE_T / 2 + grow)


def angle_at(c, p):
    """The blade's angle to the tangent at p, deg."""
    rx, ry = p[0] - c[0], p[1] - c[1]
    tx, ty = -ry, rx
    r = math.hypot(*p)
    cx, cy = -p[1] / r, p[0] / r
    cosang = abs(tx * cx + ty * cy) / math.hypot(tx, ty)
    return math.degrees(math.acos(min(1, cosang)))


# --- the volute (a linear (Archimedean) spiral: r = R_TONGUE + K (phi - phi_t)) ----------------------------------
R_TONGUE = 66.0            # the spiral's start (S): 6mm (5% of D2) clear of the tips
TONGUE_DEG = 15.0          # where the spiral starts
NOSE = 3.0                 # the tongue's nose radius (the cut-off rounded: 2.5% of D2)
DUCT = 40.0                # the outlet's width (and the volute's axial width): a 40 x 40 duct
WALL = 3.0                 # housing wall
DUCT_LEN = 100.0           # the outlet duct runs from y 0 to here (its flange's face)


def _tongue():
    """(k mm/rad, S, d_s, C, x_w): the spiral's growth, its start, its tangent there, the nose's centre and the
    duct's inner wall; solved together (the nose ties the duct's wall to the spiral's start)."""
    t = math.radians(TONGUE_DEG)
    s = (R_TONGUE * math.cos(t), R_TONGUE * math.sin(t))
    k = 6.0
    for _ in range(50):
        d = (k * math.cos(t) - R_TONGUE * math.sin(t), k * math.sin(t) + R_TONGUE * math.cos(t))
        n = math.hypot(*d)
        d = (d[0] / n, d[1] / n)
        # a clockwise circle's tangent at angle a is (sin a, -cos a): match d at S
        a = math.atan2(d[0], -d[1])
        c = (s[0] - NOSE * math.cos(a), s[1] - NOSE * math.sin(a))
        x_w = c[0] + NOSE
        x_o = x_w + DUCT
        k = (x_o - R_TONGUE) / (2 * math.pi - t)
    return k, s, d, c, x_w


def spiral_r(phi_deg):
    k = _tongue()[0]
    return R_TONGUE + k * math.radians(phi_deg - TONGUE_DEG)


def x_in():
    """The duct's inner wall (the nose's tangent line)."""
    return _tongue()[4]


def x_out():
    return x_in() + DUCT


def nose():
    """(A, S, C, d_s): where the nose leaves the duct's inner wall, the spiral's start, the nose's centre, the
    spiral's tangent at S."""
    k, s, d, c, x_w = _tongue()
    return (x_w, c[1]), s, c, d


def spiral_points(n=48, offset=0.0, start_deg=None):
    a = TONGUE_DEG if start_deg is None else start_deg
    pts = []
    for i in range(n + 1):
        phi = a + (360 - a) * i / n
        r = spiral_r(phi) + offset
        pts.append((r * math.cos(math.radians(phi)), r * math.sin(math.radians(phi))))
    return pts


def outer_start():
    """Where the spiral offset by WALL meets the duct's inner wall's outside (x_in - WALL), deg."""
    xi = x_in() - WALL
    lo, hi = 0.0, 90.0
    for _ in range(60):
        mid = (lo + hi) / 2
        x = (spiral_r(mid) + WALL) * math.cos(math.radians(mid))
        lo, hi = (mid, hi) if x > xi else (lo, mid)
    return (lo + hi) / 2


if __name__ == "__main__":
    c, rad, p1, p2 = blade_arc()
    print("arc centre", c, "radius", rad, "p1", p1, "p2", p2, "wrap deg", math.degrees(math.atan2(p2[1], p2[0])))
    print("angles", angle_at(c, p1), angle_at(c, p2))
    print("k", _tongue()[0], "nose", nose(), "x_in", x_in(), "x_out", x_out(), "r end", spiral_r(360))
    print("cut-off clearance", math.hypot(*nose()[2]) - NOSE - R2)
    s = outer_start(); o = spiral_points(offset=WALL, start_deg=s)
    print("outer start", s, o[0], o[-1])
    xs = [p[0] for p in o]; ys = [p[1] for p in o]
    print("outer bbox", min(xs), max(xs), min(ys), max(ys))
