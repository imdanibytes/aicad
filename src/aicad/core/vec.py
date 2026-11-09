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

def turn(o, a, b) -> float:
    """Which way the 2D path o -> a -> b turns: positive anticlockwise, negative clockwise, zero straight (twice the
    signed area of the triangle)."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])
