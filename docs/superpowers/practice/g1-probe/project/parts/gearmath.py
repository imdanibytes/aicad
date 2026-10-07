"""Involute gear outline maths (plain Python, no CAD): returns point lists for Sketch.polygon(points=...)."""
import math


def inv(a):
    return math.tan(a) - a


def half_angle(r, z, m, pa, t_cut):
    """Half the angular width of a tooth at radius r. t_cut: tooth thinned by this much (mm, at the pitch circle)."""
    r0 = m * z / 2
    rb = r0 * math.cos(pa)
    h0 = math.pi / (2 * z) - t_cut / (2 * r0)
    return h0 + inv(pa) - inv(math.acos(min(1.0, rb / r)))


def tip_width(z, m, pa, ha, t_cut=0.0):
    r0 = m * z / 2
    ra = r0 + ha
    return 2 * ra * half_angle(ra, z, m, pa, t_cut)


def contact_ratio(z1, z2, m, pa, ha1, ha2, internal=False):
    r1, r2 = m * z1 / 2, m * z2 / 2
    rb1, rb2 = r1 * math.cos(pa), r2 * math.cos(pa)
    ra1, ra2 = r1 + ha1, r2 + (-ha2 if internal else ha2)
    a = (r1 + r2) if not internal else (r2 - r1)
    s = math.sqrt(ra1**2 - rb1**2)
    if not internal:
        s += math.sqrt(ra2**2 - rb2**2) - a * math.sin(pa)
    else:
        s -= math.sqrt(ra2**2 - rb2**2) - a * math.sin(pa)
    return s / (math.pi * m * math.cos(pa))


def gear_points(z, m, pa, ha, hf, t_cut=0.0, n_flank=8, n_tip=3, n_root=3):
    """CCW outline of an external gear (also the ring's hole: lobes out to ha, between-lobe circle at r0 - hf).
    Tooth 0 is centred on angle 0. t_cut thins the tooth at the pitch circle (negative thickens)."""
    r0 = m * z / 2
    rb = r0 * math.cos(pa)
    ra, rf = r0 + ha, r0 - hf
    rs = max(rf, rb)
    pts = []
    def P(r, a):
        return (r * math.cos(a), r * math.sin(a))
    for j in range(z):
        c = 2 * math.pi * j / z
        hs = half_angle(rs, z, m, pa, t_cut)
        ht = half_angle(ra, z, m, pa, t_cut)
        assert ht > 0, "pointed tooth"
        if rf < rb:
            pts.append(P(rf, c - hs))
        radii = [rs + (ra - rs) * (i / n_flank) for i in range(n_flank + 1)]
        for r in radii:
            pts.append(P(r, c - half_angle(r, z, m, pa, t_cut)))
        for i in range(1, n_tip):
            pts.append(P(ra, c - ht + 2 * ht * i / n_tip))
        for r in reversed(radii):
            pts.append(P(r, c + half_angle(r, z, m, pa, t_cut)))
        if rf < rb:
            pts.append(P(rf, c + hs))
        # root arc to the next tooth
        a0, a1 = c + hs, c + 2 * math.pi / z - hs
        for i in range(1, n_root):
            pts.append(P(rf, a0 + (a1 - a0) * i / n_root))
    return pts
