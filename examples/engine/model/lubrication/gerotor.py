"""The oil pump's gerotor: the outer rotor's nine lobes (circles of radius ROLLER_R on a circle of radius GEN_R about
its centre, ECC above the crank's axis), and the inner rotor's eight-lobed profile, the envelope of those circles
as the pair turns (the inner at crank speed, the outer at 8/9 of it), drawn CLEAR inside it. Pure geometry, in the
front view's (y, z) (the inner rotor's own frame at crank 0); and the pair's displacement, the kinematic flow of an
internal gear pair (`displacement`)."""
import math

from model.lubrication.dims import CLEAR, ECC, GEN_R, LOBES, ROLLER_R, ROTOR_W

OUTER_LOBES = LOBES + 1
LOBE0 = -math.pi / 2  # a lobe of the outer rotor straight under its centre at crank 0 (the mesh's deepest point)


def lobe_centres(alpha: float = 0.0) -> list:
    """The outer rotor's lobe circles' centres (y, z) in the inner rotor's frame, the inner turned `alpha`."""
    out = []
    beta = alpha * LOBES / OUTER_LOBES
    ca, sa = math.cos(-alpha), math.sin(-alpha)
    for k in range(OUTER_LOBES):
        t = LOBE0 + 2 * math.pi * k / OUTER_LOBES + beta
        y, z = GEN_R * math.cos(t), ECC + GEN_R * math.sin(t)
        out.append((ca * y - sa * z, sa * y + ca * z))
    return out


def _radius(theta: float, circles: list) -> float:
    """How far the ray at `theta` from the inner rotor's centre runs before it enters one of `circles`."""
    dy, dz = math.cos(theta), math.sin(theta)
    best = math.inf
    for cy, cz in circles:
        b = cy * dy + cz * dz
        c = cy * cy + cz * cz - ROLLER_R * ROLLER_R
        disc = b * b - c
        if disc >= 0 and b > 0:
            best = min(best, b - math.sqrt(disc))
    return best


def inner_profile(points: int = 96, steps: int = 720) -> list:
    """The inner rotor's outline [(y, z)], `points` round it: at each direction the nearest the outer rotor's lobes
    come over a whole relative turn (their envelope), less CLEAR."""
    circles = [c for i in range(steps) for c in lobe_centres(2 * math.pi * OUTER_LOBES * i / steps / LOBES)]
    out = []
    for j in range(points):
        th = 2 * math.pi * j / points
        r = _radius(th, circles) - CLEAR
        out.append((r * math.cos(th), r * math.sin(th)))
    return out


def radii() -> tuple:
    """The inner rotor's least and greatest radius (mm)."""
    rs = [math.hypot(y, z) for y, z in inner_profile()]
    return min(rs), max(rs)


def displacement() -> float:
    """The pump's displacement per turn of the crank (mm3): the kinematic flow of an internal gear pair, q = pi b
    [(ra1^2 - rp1^2) - (z1/z2)(ra2^2 - rp2^2)], the inner rotor's tip radius ra1 and pitch radius rp1 = z1 e, the
    outer's lobes' tip radius ra2 = GEN_R - ROLLER_R and pitch radius rp2 = z2 e (Ivanovic et al., 'Analysis of
    the gerotor pump's flow', and any internal gear pump's: the fluid between the pitch circles and the tips, carried
    round each turn)."""
    ra1 = radii()[1]
    rp1, rp2 = LOBES * ECC, OUTER_LOBES * ECC
    ra2 = GEN_R - ROLLER_R
    return math.pi * ROTOR_W * ((ra1 ** 2 - rp1 ** 2) - LOBES / OUTER_LOBES * (ra2 ** 2 - rp2 ** 2))
