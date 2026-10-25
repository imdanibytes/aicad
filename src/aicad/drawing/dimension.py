"""A declared dimension drawn on its view (M9 spec §7; a first cut until spec §9's placement, `place.py`, M9b Task 9).
Sheet mm, the `dim` kind (continuous narrow, the writers' `dims` layer), its text on the `dims` layer. Pure.

- `DimMark`: what `kernel.drawing_dims` hands the sheet, in the view's 2D coordinates (model mm): a `linear`
  dimension between `a` and `b` measured along the unit `along`; a `diameter` seen end on (a circle about `a` of
  radius `r`); or an `angle` at the crossing of the line through `a` along `arm_a` and the one through `b` along
  `arm_b`, `sweep` degrees.
- `dim_prims(mark, box, origin, s)`: a linear dimension's extension lines (a `GAP` from the part, `PAST` beyond the
  dimension line), its dimension line `OFFSET` outside the view's box on the side nearer its points, open arrowheads
  (ISO 129-1's 30° open arrow, `HEAD` long) and its text centred above the line, turned with it and read from the
  bottom or the right; a diameter's leader at 45° from the circle with a `SHOULDER`; an angle's arc of `ARC` mm or
  more about the crossing, with its arms extended to it."""
import math
from dataclasses import dataclass

from aicad.drawing import text as metrics
from aicad.drawing.model import Arc, Seg, Text

OFFSET = 10.0  # mm from the view's box to the dimension line (spec §9's first band)
GAP, PAST = 1.0, 2.0  # an extension line's gap from the part and its run past the dimension line
HEAD = 2.5  # an arrowhead's length
TEXT = 3.5  # ISO 129-1's dimension text, mm
LIFT = 1.0  # the text's baseline above its line
LEADER, SHOULDER = 8.0, 3.0  # a diameter's leader past the circle, and its shoulder before the text
ARC = 12.0  # an angle's arc radius at least


@dataclass(frozen=True)
class DimMark:
    """One dimension on its view (the module docstring): `kind` (`linear`, `diameter`, `angle`), points `a` and `b`
    (model mm, the view's 2D coordinates), the measuring direction `along` (unit 2D, linear), the circle's radius `r`
    (diameter, model mm), the arms (angle: unit 2D) and the `text`."""

    kind: str
    text: str
    a: tuple
    b: tuple | None = None
    along: tuple | None = None
    r: float = 0.0
    arm_a: tuple | None = None
    arm_b: tuple | None = None
    sweep: float = 0.0


def _unit(v) -> tuple | None:
    n = math.hypot(v[0], v[1])
    return None if n < 1e-12 else (v[0] / n, v[1] / n)


def _add(p, v, k=1.0) -> tuple:
    return (p[0] + v[0] * k, p[1] + v[1] * k)


def _dot(p, v) -> float:
    return p[0] * v[0] + p[1] * v[1]


def _head(tip, back) -> list:
    """An open arrowhead at `tip` whose legs run back along the unit `back`, 15° each side."""
    out = []
    for s in (-1, 1):
        a = math.radians(15 * s)
        d = (back[0] * math.cos(a) - back[1] * math.sin(a), back[0] * math.sin(a) + back[1] * math.cos(a))
        out.append(Seg(tip, _add(tip, d, HEAD / math.cos(math.radians(15))), "dim"))
    return out


def _readable(d) -> float:
    """The angle (degrees) of text along `d`, turned to read from the bottom or the right: in (-90, 90]."""
    a = math.degrees(math.atan2(d[1], d[0]))
    while a > 90 + 1e-9:
        a -= 180
    while a <= -90 + 1e-9:
        a += 180
    return round(a, 6) + 0.0


def _linear(mark, box, at) -> list:
    A, B = at(mark.a), at(mark.b)
    d = _unit(mark.along)
    if d is None:
        return []
    n = (-d[1], d[0])
    corners = [at((x, y)) for x in (box[0], box[2]) for y in (box[1], box[3])] if box else [A, B]
    hi, lo = max(_dot(c, n) for c in corners), min(_dot(c, n) for c in corners)
    la, lb = _dot(A, n), _dot(B, n)
    sign = 1.0 if hi - max(la, lb) <= min(la, lb) - lo + 1e-9 else -1.0
    level = hi + OFFSET if sign > 0 else lo - OFFSET
    A2, B2 = _add(A, n, level - la), _add(B, n, level - lb)
    out = []
    for P, P2, l in ((A, A2, la), (B, B2, lb)):
        if abs(level - l) > GAP + 1e-9:
            out.append(Seg(_add(P, n, GAP * sign), _add(P2, n, PAST * sign), "dim"))
    u = _unit((B2[0] - A2[0], B2[1] - A2[1]))
    if u is not None:
        out.append(Seg(A2, B2, "dim"))
        out += _head(A2, u) + _head(B2, (-u[0], -u[1]))
    mid = ((A2[0] + B2[0]) / 2, (A2[1] + B2[1]) / 2)
    angle = _readable(d)
    up = (-math.sin(math.radians(angle)), math.cos(math.radians(angle)))
    out.append(Text(_add(mid, up, LIFT), mark.text, TEXT, "middle", angle, "dims"))
    return out


def _diameter(mark, at, s) -> list:
    C, R = at(mark.a), mark.r * s
    u = (math.sqrt(0.5), math.sqrt(0.5))
    P, Q = _add(C, u, R), _add(C, u, R + LEADER)
    w = metrics.width(mark.text, TEXT)
    out = [Seg(P, Q, "dim"), Seg(Q, (Q[0] + SHOULDER + w, Q[1]), "dim"), *_head(P, u)]
    out.append(Text((Q[0] + SHOULDER, Q[1] + LIFT), mark.text, TEXT, "start", 0.0, "dims"))
    return out


def _cross(p, u, q, v) -> tuple | None:
    """Where the line through `p` along `u` meets the one through `q` along `v`, None when parallel."""
    det = u[0] * (-v[1]) - u[1] * (-v[0])
    if abs(det) < 1e-9:
        return None
    w = (q[0] - p[0], q[1] - p[1])
    t = (w[0] * (-v[1]) - w[1] * (-v[0])) / det
    return _add(p, u, t)


def _between(u, v) -> tuple:
    """`(start, sweep)` degrees of the arc from `u` to `v` the short way round, counter-clockwise."""
    a0, a1 = (math.degrees(math.atan2(w[1], w[0])) for w in (u, v))
    sweep = (a1 - a0) % 360
    return (a0, sweep) if sweep <= 180 else (a1, 360 - sweep)


def _angle(mark, at, s) -> list:
    A, B = at(mark.a), at(mark.b)
    ua, ub = _unit(mark.arm_a or (0, 0)), _unit(mark.arm_b or (0, 0))
    V = _cross(A, ua, B, ub) if ua and ub else None
    if V is None:
        return [Text(_add(A, (0.0, 1.0), LIFT + 2), mark.text, TEXT, "middle", 0.0, "dims")]
    # each arm points from the crossing toward its own element; then the sweep between them is the measured one
    arms = []
    for P, u in ((A, ua), (B, ub)):
        k = _dot((P[0] - V[0], P[1] - V[1]), u)
        arms.append(u if k >= 0 else (-u[0], -u[1]))
    a0, sweep = _between(*arms)
    if abs(sweep - mark.sweep) > 1e-3:  # the measured angle is the supplement: arm b runs on past the crossing
        a0, sweep = _between(arms[0], (-arms[1][0], -arms[1][1]))
    reach = max(ARC, min(math.dist(A, V), math.dist(B, V)))
    out = [Arc(V, reach, a0, a0 + sweep, "dim")]
    for ang in (a0, a0 + sweep):
        e = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        out.append(Seg(V, _add(V, e, reach + PAST), "dim"))
    mid = math.radians(a0 + sweep / 2)
    out.append(Text(_add(V, (math.cos(mid), math.sin(mid)), reach + LIFT + TEXT / 2), mark.text, TEXT, "middle", 0.0,
                    "dims"))
    return out


def dim_prims(mark: DimMark, box, origin, s) -> list:
    """`mark`'s primitives on the sheet (the module docstring), its view's (0, 0) at `origin`, `s` its scale and `box`
    its view's box (model mm)."""
    def at(q):
        return (origin[0] + q[0] * s, origin[1] + q[1] * s)

    if mark.kind == "linear":
        return _linear(mark, box, at)
    if mark.kind == "diameter":
        return _diameter(mark, at, s)
    return _angle(mark, at, s)
