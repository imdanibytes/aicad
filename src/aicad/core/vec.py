"""Plain 3-vector (and 2D point) arithmetic over tuples of floats, the one copy every layer shares.

Values are plain numbers (mm for points); a vector is a tuple, of any length unless a function says otherwise.

Pure Python: imports nothing of aicad."""
import math

Vec = tuple[float, float, float]

def add(a, b) -> tuple:
    return tuple(x + y for x, y in zip(a, b))

def sub(a, b) -> tuple:
    return tuple(x - y for x, y in zip(a, b))

def scale(a, k: float) -> tuple:
    return tuple(x * k for x in a)

def dot(a, b) -> float:
    return sum(x * y for x, y in zip(a, b))

def cross(a, b) -> Vec:
    """The cross product of two 3-vectors."""
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])

def norm(a) -> float:
    """The vector's length."""
    return math.sqrt(dot(a, a))

def unit(a) -> tuple:
    """`a` made a unit vector (a non-zero `a`: a zero one raises ZeroDivisionError)."""
    n = norm(a)
    return tuple(c / n for c in a)

def face_axes(n: Vec, up: Vec | None = None) -> tuple[Vec, Vec]:
    """`(u, v)` on the plane of the unit normal `n`, by the **face-frame rule**: v is `up` made square to n, and
    u = v x n. With no `up` it is +z, or +y where n is within 26deg of the z axis (|n_z| > 0.9), so a normal that
    crosses that line turns u and v about it: give `up` for one that may. An `up` along n raises ZeroDivisionError."""
    if up is None:
        up = (0.0, 1.0, 0.0) if abs(n[2]) > 0.9 else (0.0, 0.0, 1.0)
    u = unit(cross(up, n))
    return u, cross(n, u)

def turn(o, a, b) -> float:
    """Which way the 2D path o -> a -> b turns: positive anticlockwise, negative clockwise, zero straight (twice the
    signed area of the triangle)."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

def hull(points, flat: float = 0.0) -> list:
    """The convex hull's corners of 2D `points`, counter-clockwise (Andrew's monotone chain); fewer than 3 points as
    they are. A corner whose `turn` is at most `flat` is left out as on the edge through it."""
    pts = sorted({(float(x), float(y)) for x, y in points})
    if len(pts) < 3:
        return pts

    def chain(seq) -> list:
        out = []
        for p in seq:
            while len(out) >= 2 and turn(out[-2], out[-1], p) <= flat:
                out.pop()
            out.append(p)
        return out[:-1]

    return chain(pts) + chain(reversed(pts))


def calipers(points) -> list:
    """`(across, along)` of 2D `points` at each edge of their convex hull: their extent square to it and along it. The
    least width is the least `across`, the least rectangle round them one of these (the rotating calipers' rule); []
    for fewer than 3 points not in a line."""
    h = hull(points)
    out = []
    for a, b in zip(h, h[1:] + h[:1]) if len(h) >= 3 else ():
        u = unit((b[0] - a[0], b[1] - a[1]))
        along, across = [dot(p, u) for p in h], [u[0] * p[1] - u[1] * p[0] for p in h]
        out.append((max(across) - min(across), max(along) - min(along)))
    return out
