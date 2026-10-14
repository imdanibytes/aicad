"""Jansen's linkage, solved for any crank angle (plain Python, millimetres and radians).

aicad has no linkage kit, so the kinematics are solved here and the parts are placed from the solution.
Topology (circle-circle intersections; O the crank axle, G the fixed pivot):
    J1 = O + m (cos t, sin t)        the crank pin
    J2: |J2-J1| = j, |J2-G| = b
    J3: |J3-J2| = e, |J3-G| = d
    J4: |J4-J1| = k, |J4-G| = c
    J5: |J5-J3| = f, |J5-J4| = g
    F : |F-J4|  = i, |F-J5|  = h      the foot, the apex of the rigid triangle J4 J5 F
Seven moving bodies: the crank (O J1), bars j (J1 J2), k (J1 J4), c (G J4) and f (J3 J5), the triangle
T1 (G J2 J3: sides b, e, d) and the triangle T2 (J4 J5 F: sides g, h, i).
"""
from __future__ import annotations

import math

SCALE = 2.0  # 1 holy-number unit = 2mm
HOLY = dict(a=38.0, b=41.5, c=39.3, d=40.1, e=55.8, f=39.4, g=36.7, h=65.7, i=49.0, j=50.0, k=61.9, l=7.8, m=15.0)
L = {key: val * SCALE for key, val in HOLY.items()}

# the branch of each circle-circle intersection: the one whose foot traces Jansen's flat-bottomed D
BRANCH = (-1, -1, 1, -1, 1)

O = (0.0, 0.0)
G = (-L["a"], -L["l"])

W = 10.0  # bar width (mm)
T = 4.0  # thickness of a bar in layers 1 and 2 (mm)
T0 = 6.0  # thickness of a layer-0 bar (it carries the nuts in traps)
WASHER = 0.5  # M3 washer thickness (typical, ISO 7092 small series)
PLATE = 10.0  # the upright's thickness
GAP0 = 1.0  # the plate's face to the first layer


def thickness(layer: int) -> float:
    return T0 if layer == 0 else T


def _circ(p, rp, q, rq, sign):
    dx, dy = q[0] - p[0], q[1] - p[1]
    dist = math.hypot(dx, dy)
    if dist > rp + rq or dist < abs(rp - rq):
        raise ValueError("the linkage cannot close at this crank angle")
    x = (rp * rp - rq * rq + dist * dist) / (2 * dist)
    y = math.sqrt(max(rp * rp - x * x, 0.0))
    ux, uy = dx / dist, dy / dist
    return (p[0] + x * ux - sign * y * uy, p[1] + x * uy + sign * y * ux)


def solve(theta: float) -> dict[str, tuple[float, float]]:
    """Every pin's (x, y) for a crank angle theta (radians, counterclockwise from +x)."""
    s1, s2, s3, s4, s5 = BRANCH
    j1 = (L["m"] * math.cos(theta), L["m"] * math.sin(theta))
    j2 = _circ(j1, L["j"], G, L["b"], s1)
    j3 = _circ(j2, L["e"], G, L["d"], s2)
    j4 = _circ(j1, L["k"], G, L["c"], s3)
    j5 = _circ(j3, L["f"], j4, L["g"], s4)
    foot = _circ(j4, L["i"], j5, L["h"], s5)
    return dict(O=O, G=G, J1=j1, J2=j2, J3=j3, J4=j4, J5=j5, F=foot)


# The bodies: the pins of each (the first is its local origin, the second on its local +x), its edges,
# the layer it prints in (0 nearest the upright), and what each pin is: "trap" (a captive nut, on the
# plate side, with its depth from the bar's face), "pass" (a clearance hole), "hub" (the crank's D bore) or "foot".
BODY_DEF = {
    "C": dict(pins=["O", "J1"], edges=[("O", "J1")], layer=0, kind=dict(O="hub", J1=("trap", 3.9))),
    "j": dict(pins=["J1", "J2"], edges=[("J1", "J2")], layer=1, kind=dict(J1="pass", J2="pass")),
    "k": dict(pins=["J1", "J4"], edges=[("J1", "J4")], layer=2, kind=dict(J1="pass", J4="pass")),
    "c": dict(pins=["G", "J4"], edges=[("G", "J4")], layer=1, kind=dict(G="pass", J4="pass")),
    "T1": dict(pins=["G", "J2", "J3"], edges=[("G", "J2"), ("G", "J3"), ("J2", "J3")], layer=0,
               kind=dict(G="pass", J2=("trap", 3.4), J3=("trap", 3.4))),
    "f": dict(pins=["J3", "J5"], edges=[("J3", "J5")], layer=1, kind=dict(J3="pass", J5="pass")),
    "T2": dict(pins=["J4", "J5", "F"], edges=[("J4", "J5"), ("J4", "F"), ("J5", "F")], layer=0,
               kind=dict(J4=("trap", 3.9), J5=("trap", 3.4), F="foot")),
}


def _frame(body: str, theta: float):
    """The body's origin (world x, y) and its +x direction (radians) at crank angle theta."""
    pts = solve(theta)
    p0, p1 = BODY_DEF[body]["pins"][:2]
    (x0, y0), (x1, y1) = pts[p0], pts[p1]
    return (x0, y0), math.atan2(y1 - y0, x1 - x0)


def local(body: str) -> dict[str, tuple[float, float]]:
    """Each pin's (x, y) in the body's own frame: the first pin at the origin, the second on +x."""
    origin, phi = _frame(body, 0.0)
    pts = solve(0.0)
    c, s = math.cos(-phi), math.sin(-phi)
    out = {}
    for pin in BODY_DEF[body]["pins"]:
        dx, dy = pts[pin][0] - origin[0], pts[pin][1] - origin[1]
        out[pin] = (dx * c - dy * s, dx * s + dy * c)
    return out


def pose(body: str, theta: float):
    """(x, y, turn in radians) to place the body at crank angle theta."""
    origin, phi = _frame(body, theta)
    return origin[0], origin[1], phi


def layer_z(layer: int, side: int) -> float:
    """The lower z of a layer's bar: layers stack away from the upright, front (+1) or back (-1)."""
    near = PLATE / 2 + GAP0
    for k in range(layer):
        near += thickness(k) + WASHER
    return near if side > 0 else -(near + thickness(layer))


def foot_path(steps: int = 720):
    return [solve(2 * math.pi * n / steps)["F"] for n in range(steps)]


def foot_stats(steps: int = 720, flat_tol: float = 3.0):
    pts = foot_path(steps)
    ymin = min(p[1] for p in pts)
    flat = [p for p in pts if p[1] < ymin + flat_tol]
    return dict(
        stride=max(p[0] for p in pts) - min(p[0] for p in pts),
        step=max(p[1] for p in pts) - ymin,
        lowest=ymin,
        flat=max(p[0] for p in flat) - min(p[0] for p in flat),
        flat_fraction=len(flat) / steps,
    )


if __name__ == "__main__":
    for name in BODY_DEF:
        print(name, {k: tuple(round(v, 2) for v in xy) for k, xy in local(name).items()})
    print(foot_stats())
