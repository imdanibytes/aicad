"""A dimension's marks and how each is drawn (M9 spec §7, §8). On a sheet, `drawing.place` (spec §9)
decides where they go and draws them with these pieces (`_linear` at a band's offset, `_angle` moved out, `_head`);
`dim_prims` draws one mark alone, at the first band.
Sheet mm, the `dim` kind (continuous narrow, the writers' `dims` layer), its text on the `dims` layer. Pure.

- `DimMark`: what `kernel.drawing_dims` hands the sheet, in the view's 2D coordinates (model mm): a `linear`
  dimension between `a` and `b` measured along the unit `along`; a `diameter` seen end on (a circle about `a` of
  radius `r`); or an `angle` at the crossing of the line through `a` along `arm_a` and the one through `b` along
  `arm_b`, `sweep` degrees.
- `dim_prims(mark, box, origin, s)`: a linear dimension's extension lines (a `GAP` from the part, `PAST` beyond the
  dimension line), its dimension line `OFFSET` outside the view's box on the side nearer its points, open arrowheads
  (ISO 129-1's 30° open arrow, `HEAD` long) and its text centred above the line, turned with it and read from the
  bottom or the right, two limit deviations stacked after the nominal (`dim_texts`, ISO 129-1 §8: `40 +0.1/0` is
  `40` with `+0.1` over `0`); a diameter's leader at 45° from the circle with a `SHOULDER`; an angle's arc of `ARC` mm or
  more about the crossing, with its arms extended to it.
- The automatic marks (spec §8, M9b Task 8; Task 9's placement moves them apart): an `OrdinateMark`, a hole's (or
  the origin's) ordinate on the view's bottom or left edge, its extension line from the hole nearest that edge out
  to `REACH` beyond the edge and its value at the end (turned 90° on the bottom edge); a `CalloutMark`, a callout's
  leader at 45° from the hole's circle (or from a point) to a shoulder and its text; a `LabelMark`, a hole's table
  id (`A1`) beside its circle, `LABEL` high. `MARKS` are the types `dim_prims` draws."""
import math
import re
from dataclasses import dataclass

from aicad.drawing import text as metrics
from aicad.drawing.model import Arc, Seg, Text
from aicad.drawing.text import CAP_HEIGHT

OFFSET = 10.0  # mm from the view's box to the dimension line (spec §9's first band)
GAP, PAST = 1.0, 2.0  # an extension line's gap from the part and its run past the dimension line
HEAD = 2.5  # an arrowhead's length
TEXT = 3.5  # ISO 129-1's dimension text, mm
LIFT = 1.0  # the text's baseline above its line
LEADER, SHOULDER = 8.0, 3.0  # a diameter's leader past the circle, and its shoulder before the text
ARC = 12.0  # an angle's arc radius at least
REACH = 8.0  # an ordinate's line ends this far outside the view's edge
ROOM = 1.0  # mm a dimension's text keeps from its extension lines; less room between them: the text goes outside
OUTSIDE = 4.5  # mm from an extension line to an outside text's near end (an arrowhead and a gap)
LABEL = 2.5  # a hole id's text height
DEV = 2.5  # stacked limit deviations' height (ISO 129-1 §8: the upper above the lower, after the nominal size)
DEV_GAP = 0.6  # mm between the nominal and its deviations, and between the two deviations' lines
# the upper deviation's baseline above the lower's: their cap heights `DEV_GAP` apart, and at least their Helvetica
# boxes (ascent 0.75 em, descent 0.21 em, `place.text_box`) clear by 0.05mm
STACK = max(DEV * CAP_HEIGHT + DEV_GAP, DEV * (0.75 + 0.21) + 0.05)
_LIMITS = re.compile(r"^(.*\S) (\()?([+\-]\d[\d.]*|0)/([+\-]\d[\d.]*|0)(\))?$")


def split_limits(text: str) -> tuple | None:
    """`(nominal text, upper, lower, parenthesised)` of a dimension text ending in two limit deviations (`40
    +0.1/0`, `⌀8 H7 (+0.015/0)`: `tolerance.limits_text`), None for any other (`40 ±0.05` reads on one line)."""
    m = _LIMITS.match(text)
    if m is None or bool(m.group(2)) != bool(m.group(5)):
        return None
    return m.group(1), m.group(3), m.group(4), bool(m.group(2))


def text_width(text: str, height: float = TEXT) -> float:
    """The advance in mm of a dimension text as `dim_texts` sets it: its limits stacked, the wider line counted."""
    got = split_limits(text)
    if got is None:
        return metrics.width(text, height)
    main, upper, lower, paren = got
    w = metrics.width(main, height) + DEV_GAP + max(metrics.width(upper, DEV), metrics.width(lower, DEV))
    return w + (metrics.width("()", height) + DEV_GAP if paren else 0.0)


def dim_texts(at, text: str, height: float, anchor: str, angle: float = 0.0, layer: str = "dims") -> list:
    """A dimension text's `Text`s at `at` (its baseline's `anchor` point, turned `angle`°): one, or with its two limit
    deviations stacked (ISO 129-1 §8): the nominal at `height`, the upper deviation above the lower one, `DEV` high,
    left-aligned after it, the lower on the nominal's baseline; a fit's parentheses round the pair."""
    got = split_limits(text)
    if got is None:
        return [Text(at, text, height, anchor, angle, layer)]
    main, upper, lower, paren = got
    a = math.radians(angle)
    r, up = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
    x = -{"start": 0.0, "middle": 0.5, "end": 1.0}[anchor] * text_width(text, height)

    def put(dx, dy, t, h):
        return Text(_add(_add(at, r, dx), up, dy), t, h, "start", angle, layer)

    out = [put(x, 0.0, main + (" (" if paren else ""), height)]
    x += metrics.width(main + (" (" if paren else ""), height) + (0.0 if paren else DEV_GAP)
    out += [put(x, STACK, upper, DEV), put(x, 0.0, lower, DEV)]
    if paren:
        out.append(put(x + max(metrics.width(upper, DEV), metrics.width(lower, DEV)) + 0.2, 0.0, ")", height))
    return out


@dataclass(frozen=True)
class DimMark:
    """One dimension on its view (the module docstring): `kind` (`linear`, `diameter`, `angle`), points `a` and `b`
    (model mm, the view's 2D coordinates), the measuring direction `along` (unit 2D, linear), the circle's radius `r`
    (diameter, model mm), the arms (angle: unit 2D) and the `text`; `expr` what a `not placed` note names, `ref` the
    record it draws (`("auto", i)` or `("dims", i)`, `Sheet.auto`/`Sheet.dims`; () for none)."""

    kind: str
    text: str
    a: tuple
    b: tuple | None = None
    along: tuple | None = None
    r: float = 0.0
    arm_a: tuple | None = None
    arm_b: tuple | None = None
    sweep: float = 0.0
    expr: str = ""
    ref: tuple = ()


@dataclass(frozen=True)
class OrdinateMark:
    """An ordinate on the view's `edge` (`bottom`: a value along the view's x; `left`: along its y) at `at` along it
    (model mm, the view's 2D coordinates), its line from `start` (the hole nearest the edge, `clear` mm of the model
    left round it; None: from the edge) and its `text`; the table ids of the `holes` and the `cuts` (`CutOutMark`) it
    locates, `others` when it must stay with those in a table (a step's face, the origin's 0), the shop `axis` it
    measures and its record's `ref`."""

    edge: str
    at: float
    text: str
    start: tuple | None = None
    clear: float = 0.0
    holes: tuple = ()
    others: bool = False
    axis: str = ""
    ref: tuple = ()
    cuts: tuple = ()


@dataclass(frozen=True)
class CalloutMark:
    """A callout's leader from the circle of radius `r` about `at` (model mm; `r` 0: from the point) and its
    `text`; a hole callout's table ids (`holes`) and `face`, which a hole table (`drawing.place`) prints it by, its
    record's `ref`, and `far` when its view sees those holes from the far side (the table then has a `Face`
    column); its `head`, an arrow or the filled triangle a datum stands on (ISO 5459); the `cuts` (`CutOutMark`) whose size it gives, which their table gives instead."""

    at: tuple
    text: str
    r: float = 0.0
    holes: tuple = ()
    face: str = ""
    ref: tuple = ()
    far: bool = False
    cuts: tuple = ()
    head: str = "arrow"


@dataclass(frozen=True)
class CutOutMark:
    """A cut-out or pocket as its view's table gives it (`drawing.place`, a dense view; else nothing is drawn): its
    table id `text` at `at` (model mm, the view's 2D coordinates), its reference `point` (`(axis, value)` along the
    view's two shop axes, as printed), its `size` from that point and its record's `ref`."""

    at: tuple
    text: str
    point: tuple
    size: str
    ref: tuple = ()


@dataclass(frozen=True)
class TableMark:
    """Rows a view's table always gives (a sweep's path, point by point): their `header`, the `rows` of cells and their
    record's `ref`."""

    header: tuple
    rows: tuple
    ref: tuple = ()


@dataclass(frozen=True)
class LabelMark:
    """A hole's table id `text` beside its circle of radius `r` about `at` (model mm), to its lower right."""

    at: tuple
    text: str
    r: float = 0.0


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


def linear_side(mark, box, at) -> tuple | None:
    """The unit normal pointing to the side of the view's box a linear dimension goes on (the side nearer its
    points), None for no direction."""
    A, B = at(mark.a), at(mark.b)
    d = _unit(mark.along)
    if d is None:
        return None
    n = (-d[1], d[0])
    corners = [at((x, y)) for x in (box[0], box[2]) for y in (box[1], box[3])] if box else [A, B]
    hi, lo = max(_dot(c, n) for c in corners), min(_dot(c, n) for c in corners)
    la, lb = _dot(A, n), _dot(B, n)
    return n if hi - max(la, lb) <= min(la, lb) - lo + 1e-9 else (-n[0], -n[1])


def _linear(mark, box, at, offset: float = OFFSET, far: bool = False) -> list:
    A, B = at(mark.a), at(mark.b)
    d = _unit(mark.along)
    if d is None:
        return []
    n = (-d[1], d[0])
    corners = [at((x, y)) for x in (box[0], box[2]) for y in (box[1], box[3])] if box else [A, B]
    hi, lo = max(_dot(c, n) for c in corners), min(_dot(c, n) for c in corners)
    la, lb = _dot(A, n), _dot(B, n)
    sign = 1.0 if hi - max(la, lb) <= min(la, lb) - lo + 1e-9 else -1.0
    sign = -sign if far else sign  # `far`: on the side away from its points
    level = hi + offset if sign > 0 else lo - offset
    A2, B2 = _add(A, n, level - la), _add(B, n, level - lb)
    out = []
    for P, P2, l in ((A, A2, la), (B, B2, lb)):
        if abs(level - l) > GAP + 1e-9:
            out.append(Seg(_add(P, n, GAP * sign), _add(P2, n, PAST * sign), "dim"))
    u = _unit((B2[0] - A2[0], B2[1] - A2[1]))
    span = math.dist(A2, B2)
    w = text_width(mark.text, TEXT)
    mid = ((A2[0] + B2[0]) / 2, (A2[1] + B2[1]) / 2)
    angle = _readable(d)
    r = (math.cos(math.radians(angle)), math.sin(math.radians(angle)))  # the text's reading direction
    if u is not None:
        lo_t, hi_t = 0.0, span  # the dimension line along `u` from A2
        if span < w + 2 * ROOM:  # no room between the extension lines: the text past the end it reads toward
            end = B2 if _dot((B2[0] - A2[0], B2[1] - A2[1]), r) >= 0 else A2
            mid = _add(end, r, OUTSIDE + w / 2)
            t = _dot((mid[0] - A2[0], mid[1] - A2[1]), u)
            lo_t, hi_t = min(lo_t, t - w / 2), max(hi_t, t + w / 2)
        if span < 2 * HEAD + ROOM:  # too short for both arrows inside: outside, pointing in
            lo_t, hi_t = min(lo_t, -(HEAD + ROOM)), max(hi_t, span + HEAD + ROOM)
            heads = _head(A2, (-u[0], -u[1])) + _head(B2, u)
        else:
            heads = _head(A2, u) + _head(B2, (-u[0], -u[1]))
        out.append(Seg(_add(A2, u, lo_t), _add(A2, u, hi_t), "dim"))
        out += heads
    up = (-math.sin(math.radians(angle)), math.cos(math.radians(angle)))
    out += dim_texts(_add(mid, up, LIFT), mark.text, TEXT, "middle", angle)
    return out


def _ordinate(mark, box, at, s) -> list:
    box = box or (0.0, 0.0, 0.0, 0.0)
    lo = at((box[0], box[1]))
    half = TEXT * CAP_HEIGHT / 2
    if mark.edge == "bottom":
        x, edge = at((mark.at, 0.0))[0], lo[1]
        end = edge - REACH
        top = at(mark.start)[1] - mark.clear * s - GAP if mark.start is not None else edge - GAP
        top = top if top > end + GAP else edge - GAP
        return [Seg((x, top), (x, end), "dim"), Text((x + half, end - LIFT), mark.text, TEXT, "end", 90.0, "dims")]
    y, edge = at((0.0, mark.at))[1], lo[0]
    end = edge - REACH
    right = at(mark.start)[0] - mark.clear * s - GAP if mark.start is not None else edge - GAP
    right = right if right > end + GAP else edge - GAP
    return [Seg((right, y), (end, y), "dim"), Text((end - LIFT, y - half), mark.text, TEXT, "end", 0.0, "dims")]


def _label(mark, at, s) -> list:
    C, R = at(mark.at), mark.r * s
    d = R / math.sqrt(2) + 0.6
    return [Text((C[0] + d, C[1] - d - LABEL * CAP_HEIGHT), mark.text, LABEL, "start", 0.0, "dims")]


def _diameter(mark, at, s) -> list:
    C, R = at(mark.a), mark.r * s
    u = (math.sqrt(0.5), math.sqrt(0.5))
    P, Q = _add(C, u, R), _add(C, u, R + LEADER)
    w = text_width(mark.text, TEXT)
    out = [Seg(P, Q, "dim"), Seg(Q, (Q[0] + SHOULDER + w, Q[1]), "dim"), *_head(P, u)]
    out += dim_texts((Q[0] + SHOULDER, Q[1] + LIFT), mark.text, TEXT, "start")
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


def _angle(mark, at, s, extra: float = 0.0) -> list:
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
    reach = max(ARC, min(math.dist(A, V), math.dist(B, V))) + extra
    out = [Arc(V, reach, a0, a0 + sweep, "dim")]
    for ang in (a0, a0 + sweep):
        e = (math.cos(math.radians(ang)), math.sin(math.radians(ang)))
        out.append(Seg(V, _add(V, e, reach + PAST), "dim"))
    mid = math.radians(a0 + sweep / 2)
    out.append(Text(_add(V, (math.cos(mid), math.sin(mid)), reach + LIFT + TEXT / 2), mark.text, TEXT, "middle", 0.0,
                    "dims"))
    return out


MARKS = (DimMark, OrdinateMark, CalloutMark, LabelMark, CutOutMark, TableMark)


def dim_prims(mark, box, origin, s) -> list:
    """`mark`'s primitives on the sheet (the module docstring), its view's (0, 0) at `origin`, `s` its scale and `box`
    its view's box (model mm)."""
    def at(q):
        return (origin[0] + q[0] * s, origin[1] + q[1] * s)

    if isinstance(mark, OrdinateMark):
        return _ordinate(mark, box, at, s)
    if isinstance(mark, CalloutMark):
        return _diameter(DimMark("diameter", mark.text, mark.at, r=mark.r), at, s)
    if isinstance(mark, LabelMark):
        return _label(mark, at, s)
    if isinstance(mark, (CutOutMark, TableMark)):  # only a table's
        return []
    if mark.kind == "linear":
        return _linear(mark, box, at)
    if mark.kind == "diameter":
        return _diameter(mark, at, s)
    return _angle(mark, at, s)
