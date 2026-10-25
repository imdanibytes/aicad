"""The placement rule (M9 spec §9; M9b Task 9): where a view's dimensions, ordinates, callouts and hole ids go, so
their texts never meet each other or the view's lines. Sheet mm, Helvetica's widths (`drawing.text`). Pure.

`place_marks(box, marks, origin, s, lines=(), name="")` places one view's marks (`drawing.dimension.MARKS`; its
`box` in model mm, its (0, 0) at `origin` on the sheet, `s` sheet mm per model mm, `lines` its own primitives on the
sheet) and returns a `Placement`. In order:

1. **Ordinates** (ISO 129-1 §9.3) in one band along the view's bottom and left edges. Values closer than `PITCH`
   are jogged apart along their edge (the least total move that keeps them in order), the extension line kinked
   between the edge and the band.
2. **Dense views** (the M9b decision): a view locating more than `DENSE` holes, or one whose ordinates cannot be
   jogged apart within their edge, locates its holes by a **hole table** instead (ISO 129-1's tabular
   dimensioning): the holes' ordinates are not drawn (the origin's `0` and a pocket's corners still are), and a
   table of `Hole | <x> | <y>` (the view's shop axes; a `Face` column when the holes come from more than one
   face) is made, in blocks side by side, with a `Holes | Size` table of the view's hole callouts beside it
   (`Placement.table_prims`, its upper left at (0, 0); `drawing.sheet` puts it in the free space as a view of its
   own). The hole callouts' leaders are dropped: a dense view's leaders were what crossed and piled up, and the ids
   beside the holes tie each hole to its row, its letter to its size.
3. **Hole ids** (`A1`), `LABEL` high, at the first of the circle's four diagonal spots where the text meets no other
   text, line or hole; in table mode more spots are tried. An id with no free spot is dropped (`not placed`).
4. **Linear dimensions** outside the view's box, on the side nearer their points, in bands `BAND` apart from
   `FIRST` (past the ordinates' band on the bottom and left), the shortest spans first and so nearest; a text that
   meets another text, a line or the view, or a dimension line that runs over another on its band, moves out a
   band, at most `MOVES` times, then is listed `not placed: <expression>`. Angles move their arc out the same way.
5. **Callouts** (hole callouts, edge callouts, declared diameters): a leader from the hole's circle, up and out at
   45° to a ring round the view's box, then clockwise round the ring to the first spot where the text, on a
   `SHOULDER` mm shoulder, meets nothing and the leader crosses no text or other leader; rings `BAND` apart, at most
   `MOVES` further out. Callouts on one side stack as they walk the ring; two shoulders keep `KNEE` apart, so no
   two leaders meet at one knee.

`Placement`: the primitives (sheet mm), the notes (`not placed: ...`), what each mark's record became (`outcomes`:
`{ref: "drawn" | "table" | "not placed"}`), the count not placed, whether the view went to table mode, and the box
of it all (`extent`). `text_box(t)` is a text's box as the writers set it."""
import math
import re
from dataclasses import dataclass
from itertools import pairwise

from aicad.drawing import text as metrics
from aicad.drawing.dimension import (
    GAP,
    LABEL,
    LIFT,
    REACH,
    TEXT,
    CalloutMark,
    DimMark,
    LabelMark,
    OrdinateMark,
    _angle,
    _head,
    _linear,
    linear_side,
)
from aicad.drawing.model import Arc, Poly, Seg, Text, box_of
from aicad.drawing.text import CAP_HEIGHT

FIRST, BAND = 10.0, 7.0  # spec §9: the first band's distance from the view, and the bands' pitch
MOVES = 6  # a mark moves out at most this many bands
PITCH = 4.0  # mm between ordinate values' centres along their edge (their texts 2.5mm across)
KINK = (1.5, 5.0)  # a jogged ordinate's line bends between these distances past the edge
SPREAD = 5.0  # an ordinate's value may jog this far past the view's ends
SHOULDER = 5.0  # a callout's shoulder (spec §9)
CALLOUT_ROOM = 1.5  # mm a callout's text keeps clear of everything, so it never reads as part of another
RING = 6.0  # a callout's first ring from the view's box
KNEE = 3.0  # mm two callouts' shoulders keep apart, so no two leaders read as one (M9b Task 10)
STEP = 1.5  # mm between the spots tried round a ring
RING_COST, OVER_COST = 20.0, 2.0  # a callout's spot costs its leader (mm), this a ring out, this a mm past the view
DENSE = 12  # more holes than this to locate in one view: a hole table
ROW, CELL, SMALL = 4.5, 1.2, 2.5  # a hole table's row pitch, cell padding and text height
MIN_ROWS = 12  # a table block holds at least this many rows
CELL_MM = 8.0  # the obstacle grid's squares, at least
CLEAR = 0.4  # mm kept between a text and anything else
ASCENT, DESCENT = 0.75, 0.21  # a Helvetica line's extent above and below its baseline, in em
OBSTACLE_KINDS = ("visible", "outline", "hidden", "thread", "cut")  # a view's lines hole ids keep off


def text_box(t: Text) -> tuple:
    """`(x0, y0, x1, y1)` of `t` as set in Helvetica: its advance along the baseline, `ASCENT` above it and `DESCENT`
    below, turned by its angle."""
    w = metrics.width(t.text, t.height)
    f = {"start": 0.0, "middle": 0.5, "end": 1.0}[t.anchor]
    a = math.radians(t.angle)
    c, s = math.cos(a), math.sin(a)
    xs, ys = [], []
    for u in (-f * w, (1 - f) * w):
        for v in (-DESCENT * t.height, ASCENT * t.height):
            xs.append(t.at[0] + u * c - v * s)
            ys.append(t.at[1] + u * s + v * c)
    return (min(xs), min(ys), max(xs), max(ys))


def meets(a, b, pad: float = 0.0) -> bool:
    """Whether boxes `a` and `b` overlap, or come closer than `pad`."""
    return a[0] < b[2] + pad and b[0] < a[2] + pad and a[1] < b[3] + pad and b[1] < a[3] + pad


def seg_hits(p, q, r, pad: float = 0.0) -> bool:
    """Whether the segment `p`-`q` passes through box `r` grown by `pad` (Liang-Barsky)."""
    x0, y0, x1, y1 = r[0] - pad, r[1] - pad, r[2] + pad, r[3] + pad
    dx, dy = q[0] - p[0], q[1] - p[1]
    t0, t1 = 0.0, 1.0
    for d, lo, hi, s in ((dx, x0, x1, p[0]), (dy, y0, y1, p[1])):
        if abs(d) < 1e-12:
            if s < lo or s > hi:
                return False
            continue
        a, b = (lo - s) / d, (hi - s) / d
        if a > b:
            a, b = b, a
        t0, t1 = max(t0, a), min(t1, b)
        if t0 > t1:
            return False
    return True


def circle_hits(c, r, box, pad: float = 0.0) -> bool:
    """Whether the circle about `c` of radius `r` passes through `box` grown by `pad`."""
    x0, y0, x1, y1 = box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad
    near = math.hypot(max(x0 - c[0], 0.0, c[0] - x1), max(y0 - c[1], 0.0, c[1] - y1))
    far = max(math.hypot(x - c[0], y - c[1]) for x in (x0, x1) for y in (y0, y1))
    return near <= r <= far


def _cross(p1, p2, q1, q2) -> bool:
    """Whether segments `p1`-`p2` and `q1`-`q2` cross."""
    def o(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    return o(p1, p2, q1) * o(p1, p2, q2) < 0 and o(q1, q2, p1) * o(q1, q2, p2) < 0


def _seg_box(p, q) -> tuple:
    return (min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1]))


def _segments(p) -> list:
    """A line primitive as straight pieces (a part arc in eight)."""
    if isinstance(p, Seg):
        return [(p.a, p.b)]
    if isinstance(p, Poly):
        return list(pairwise(p.points))
    if isinstance(p, Arc):
        return list(pairwise([p.point(p.a0 + (p.a1 - p.a0) * k / 8) for k in range(9)]))
    return []


class _Space:
    """What a new text must keep off: texts' boxes, lines and circles, and the view's box (`view`), which only hole
    ids may sit in; kept in a grid of `CELL_MM` squares so a test looks only at what lies near."""

    def __init__(self, view):
        self.view = view
        self.cell = max(CELL_MM, (view[2] - view[0]) / 32, (view[3] - view[1]) / 32)  # a huge view: coarser
        self.grid: dict = {}  # (i, j) -> [entry]; an entry: ("r", box) | ("s", p, q, box) | ("c", c, r, box)
        self.leaders = []
        x0, y0, x1, y1 = view
        for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.add_seg(p, q)

    def _cells(self, box):
        k = self.cell
        i0, j0 = math.floor(box[0] / k), math.floor(box[1] / k)
        i1, j1 = math.floor(box[2] / k), math.floor(box[3] / k)
        return [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]

    def _put(self, entry) -> None:
        for c in self._cells(entry[-1]):
            self.grid.setdefault(c, []).append(entry)

    def _near(self, box, pad: float) -> list:
        seen, out = set(), []
        for c in self._cells((box[0] - pad, box[1] - pad, box[2] + pad, box[3] + pad)):
            for e in self.grid.get(c, ()):
                if id(e) not in seen:
                    seen.add(id(e))
                    out.append(e)
        return out

    def add_text(self, box) -> None:
        self._put(("r", tuple(box)))

    def add_zone(self, box) -> None:
        """A box other texts keep out of, which lines may cross (an ordinate band)."""
        self._put(("z", tuple(box)))

    def add_seg(self, p, q) -> None:
        self._put(("s", p, q, _seg_box(p, q)))

    def add_line(self, prim) -> None:
        if isinstance(prim, Arc) and prim.full:
            c, r = prim.c, prim.r
            self._put(("c", c, r, (c[0] - r, c[1] - r, c[0] + r, c[1] + r)))
            return
        for p, q in _segments(prim):
            self.add_seg(p, q)

    def add(self, prims) -> None:
        for p in prims:
            if isinstance(p, Text):
                self.add_text(text_box(p))
            else:
                self.add_line(p)

    def free(self, box, inside: bool = False) -> bool:
        """Whether a text at `box` meets nothing; outside the view's box unless `inside`."""
        if not inside and meets(box, self.view, CLEAR):
            return False
        for e in self._near(box, CLEAR):
            if not meets(box, e[-1], CLEAR):
                continue
            if e[0] in "rz" or (e[0] == "s" and seg_hits(e[1], e[2], box, CLEAR)) or \
                    (e[0] == "c" and circle_hits(e[1], e[2], box, CLEAR)):
                return False
        return True

    def line_free(self, p, q, leaders: bool = False, zones: bool = False) -> bool:
        """Whether the segment `p`-`q` crosses no text (nor, `zones`, an ordinate band; nor, `leaders`, another
        leader)."""
        kinds = "rz" if zones else "r"
        if any(e[0] in kinds and seg_hits(p, q, e[1], 0.2) for e in self._near(_seg_box(p, q), 0.2)):
            return False
        return not (leaders and any(_cross(p, q, a, b) for a, b in self.leaders))


@dataclass(frozen=True)
class Placement:
    """One view's marks placed (the module docstring)."""

    prims: tuple
    notes: tuple
    outcomes: dict
    unplaced: int
    table: bool
    extent: tuple
    table_prims: tuple = ()


def _at(origin, s):
    def at(q):
        return (origin[0] + q[0] * s, origin[1] + q[1] * s)
    return at


def _isotonic(ys) -> list:
    """The non-decreasing sequence nearest `ys` in least squares (pool adjacent violators)."""
    blocks = []  # [mean, count]
    for y in ys:
        blocks.append([y, 1])
        while len(blocks) > 1 and blocks[-2][0] > blocks[-1][0]:
            m2, n2 = blocks.pop()
            m1, n1 = blocks.pop()
            blocks.append([(m1 * n1 + m2 * n2) / (n1 + n2), n1 + n2])
    out = []
    for m, n in blocks:
        out += [m] * n
    return out


def spread(ps, lo: float, hi: float, pitch: float = PITCH) -> list | None:
    """Positions for the sorted values `ps`, in order, at least `pitch` apart, within [`lo`, `hi`], moved the least
    in total (squared); None when they cannot fit."""
    n = len(ps)
    if n == 0:
        return []
    if (n - 1) * pitch > hi - lo + 1e-9:
        return None
    r = _isotonic([p - i * pitch for i, p in enumerate(ps)])
    top = hi - (n - 1) * pitch
    return [min(max(v, lo), top) + i * pitch for i, v in enumerate(r)]


def _ordinates(marks, B, at, s, space, wide: bool) -> tuple[list, bool]:
    """`(prims, fitted)`: the ordinate marks drawn in their band, jogged apart (the module docstring, step 1);
    `fitted` False when an edge's values do not fit (then, `wide`, they run on past the view's end)."""
    out, fitted = [], True
    half = TEXT * CAP_HEIGHT / 2
    for edge in ("bottom", "left"):
        ms = [m for m in marks if m.edge == edge]
        if not ms:
            continue
        i = 0 if edge == "bottom" else 1
        pos = [at((m.at, 0.0))[0] if i == 0 else at((0.0, m.at))[1] for m in ms]
        order = sorted(range(len(ms)), key=lambda k: (pos[k], ms[k].text))
        lo, hi = B[i] - SPREAD, B[i + 2] + SPREAD
        got = spread([pos[k] for k in order], lo, hi)
        if got is None:
            fitted = False
            if not wide:
                return [], False
            got = spread([pos[k] for k in order], lo, math.inf)
        edge_at = B[1 - i]  # the view's bottom (y) or left (x)
        end = edge_at - REACH
        for k, q in zip(order, got):
            m, p = ms[k], pos[k]
            if m.start is not None:
                inner = at(m.start)[1 - i] - m.clear * s - GAP
                inner = inner if inner > end + GAP else edge_at - GAP
            else:
                inner = edge_at - GAP

            def pt(along, across, i=i):
                return (along, across) if i == 0 else (across, along)

            if abs(q - p) < 1e-6:
                line = Seg(pt(p, inner), pt(p, end), "dim")
            else:
                k0, k1 = edge_at - KINK[0], edge_at - KINK[1]
                pts = ([pt(p, inner)] if inner > k0 + 1e-9 else []) + [pt(p, k0), pt(q, k1), pt(q, end)]
                line = Poly(tuple(pts), "dim")
            if i == 0:
                t = Text((q + half, end - LIFT), m.text, TEXT, "end", 90.0, "dims")
            else:
                t = Text((end - LIFT, q - half), m.text, TEXT, "end", 0.0, "dims")
            out += [line, t]
        if got:  # the band itself, so no other text sits among its lines
            deep = max(metrics.width(m.text, TEXT) for m in ms) + REACH + LIFT
            lo_q, hi_q = min(got) - 2.0, max(got) + 2.0
            zone = (lo_q, edge_at - deep, hi_q, edge_at) if i == 0 else (edge_at - deep, lo_q, edge_at, hi_q)
            space.add_zone(zone)
    space.add(out)
    return out, fitted


def _ids(labels, at, s, space) -> tuple[list, list]:
    """`(prims, dropped)`: each hole id at its first free spot (the module docstring, step 3)."""
    out, dropped = [], []
    cap, asc, desc = LABEL * CAP_HEIGHT, LABEL * ASCENT, LABEL * DESCENT
    for m in sorted(labels, key=lambda m: _natural(m.text)):
        C, R = at(m.at), m.r * s
        spots = []
        for extra in (0.0, 1.5, 3.5):
            d = R / math.sqrt(2) + 0.8 + extra / math.sqrt(2)
            spots += [Text((C[0] + d, C[1] - d - asc), m.text, LABEL, "start"),
                      Text((C[0] + d, C[1] + d + desc), m.text, LABEL, "start"),
                      Text((C[0] - d, C[1] - d - asc), m.text, LABEL, "end"),
                      Text((C[0] - d, C[1] + d + desc), m.text, LABEL, "end")]
            e = R + 0.8 + extra
            spots += [Text((C[0] + e, C[1] - cap / 2), m.text, LABEL, "start"),
                      Text((C[0] - e, C[1] - cap / 2), m.text, LABEL, "end"),
                      Text((C[0], C[1] + e + desc), m.text, LABEL, "middle"),
                      Text((C[0], C[1] - e - asc), m.text, LABEL, "middle")]
        for t in spots:
            t = Text(t.at, t.text, t.height, t.anchor, 0.0, "dims")
            box = text_box(t)
            if space.free(box, inside=True):
                space.add_text(box)
                out.append(t)
                break
        else:
            dropped.append(m.text)
    return out, dropped


def _natural(hole: str) -> tuple:
    m = re.fullmatch(r"([A-Za-z]*)(\d*)(.*)", hole)
    return (m.group(1), int(m.group(2)) if m.group(2) else -1, m.group(3)) if m else (hole, -1, "")


def _parallel(seg, d) -> bool:
    u = (seg.b[0] - seg.a[0], seg.b[1] - seg.a[1])
    n = math.hypot(*u) * math.hypot(*d)
    return n > 0 and abs(abs(u[0] * d[0] + u[1] * d[1]) / n - 1.0) < 1e-6


def _linears(marks, box, B, at, space, base: dict) -> tuple[list, list]:
    """`(prims, not_placed)`: the linear dimensions in their bands (the module docstring, step 4)."""
    out, missed = [], []
    taken: dict = {}  # (side, band) -> [(lo, hi)] spans along the dimension line

    def span_of(m):
        A, Bp = at(m.a), at(m.b)
        d = m.along
        n = math.hypot(*d) or 1.0
        return abs((Bp[0] - A[0]) * d[0] + (Bp[1] - A[1]) * d[1]) / n

    for m in sorted(marks, key=lambda m: (span_of(m), m.text, m.a, m.b)):
        side = linear_side(m, box, at)
        if side is None:
            missed.append(m)
            continue
        done = False
        # the nearer side, else the far one (its own ordinates may fill the nearer); first with its extension lines
        # crossing no text, then letting them cross one (an id, an ordinate's value)
        for ext_free, far in ((True, False), (True, True), (False, False), (False, True)):
            key = (round(side[0], 6), round(side[1], 6)) if not far else (round(-side[0], 6), round(-side[1], 6))
            first = base.get(key, FIRST)
            for band in range(MOVES + 1):
                prims = _linear(m, box, at, first + BAND * band, far)
                texts = [p for p in prims if isinstance(p, Text)]
                lines = [p for p in prims if isinstance(p, Seg)]
                dim_line = max(lines, key=lambda p: math.dist(p.a, p.b)) if lines else None
                u = (-key[1], key[0])
                lo_hi = None
                if dim_line is not None:
                    a, b = (dim_line.a[0] * u[0] + dim_line.a[1] * u[1], dim_line.b[0] * u[0] + dim_line.b[1] * u[1])
                    lo_hi = (min(a, b) - 1.0, max(a, b) + 1.0)
                if lo_hi and any(lo_hi[0] < h and l < lo_hi[1] for l, h in taken.get((key, band), [])):
                    continue
                if not all(space.free(text_box(t)) for t in texts):
                    continue
                if not all(space.line_free(p.a, p.b) for p in lines if ext_free or _parallel(p, m.along)):
                    continue
                if lo_hi:
                    taken.setdefault((key, band), []).append(lo_hi)
                space.add(prims)
                out += prims
                done = True
                break
            if done:
                break
        if not done:
            missed.append(m)
    return out, missed


def _angles(marks, at, s, space) -> tuple[list, list]:
    out, missed = [], []
    for m in marks:
        for band in range(MOVES + 1):
            prims = _angle(m, at, s, BAND * band)
            if all(space.free(text_box(t), inside=True) for t in prims if isinstance(t, Text)):
                space.add(prims)
                out += prims
                break
        else:
            missed.append(m)
    return out, missed


def _ring_point(R, t: float) -> tuple:
    """The point `t` mm clockwise round the rectangle `R` from its upper left corner, and its side."""
    x0, y0, x1, y1 = R
    w, h = x1 - x0, y1 - y0
    t %= 2 * (w + h)
    if t < w:
        return (x0 + t, y1), "top"
    t -= w
    if t < h:
        return (x1, y1 - t), "right"
    t -= h
    if t < w:
        return (x1 - t, y0), "bottom"
    return (x0, y0 + t - w), "left"


def _ring_param(R, p) -> float:
    x0, y0, x1, y1 = R
    w, h = x1 - x0, y1 - y0
    if abs(p[1] - y1) < 1e-9:
        return p[0] - x0
    if abs(p[0] - x1) < 1e-9:
        return w + (y1 - p[1])
    if abs(p[1] - y0) < 1e-9:
        return w + h + (x1 - p[0])
    return 2 * w + h + (p[1] - y0)


def _exit(C, R, mid_x: float) -> tuple:
    """Where the ray from `C` (inside `R`) up and out at 45° (away from the view's middle `mid_x`) leaves `R`."""
    k = 1.0
    t = min((R[2] - C[0]) if k > 0 else (C[0] - R[0]), R[3] - C[1])
    return (C[0] + k * t, C[1] + t) if t >= 0 else (min(max(C[0], R[0]), R[2]), R[3])


def _callout_at(C, R0, Q, right, text) -> tuple:
    """A callout's primitives with its shoulder starting at `Q` (a spot on a ring) toward the `right` or left, and
    its text."""
    k = 1.0 if right else -1.0
    S = (Q[0] + k * SHOULDER, Q[1])
    t = Text((S[0] + k * 1.0, Q[1] - TEXT * CAP_HEIGHT / 2), text, TEXT, "start" if right else "end", 0.0, "dims")
    dx, dy = Q[0] - C[0], Q[1] - C[1]
    n = math.hypot(dx, dy) or 1.0
    u = (dx / n, dy / n)
    P = (C[0] + u[0] * R0, C[1] + u[1] * R0)
    prims = [Seg(P, Q, "dim"), Seg(Q, S, "dim"), *_head(P, u)]
    return prims, t, P


def _overhang(box, B) -> float:
    return max(0.0, box[2] - B[2]) + max(0.0, B[0] - box[0])


def _callouts(marks, B, at, s, space) -> tuple[list, list]:
    """`(prims, not_placed)`: each callout's leader and text (the module docstring, step 5)."""
    out, missed = [], []
    mid_x = (B[0] + B[2]) / 2
    shoulders = []  # the placed callouts' (Q, S): a leader's knee and its shoulder's end

    def apart(Q, S) -> bool:
        lo, hi = min(Q[0], S[0]), max(Q[0], S[0])
        return all(abs(Q[1] - q[1]) >= KNEE or lo - max(q[0], e[0]) >= KNEE or min(q[0], e[0]) - hi >= KNEE
                   for q, e in shoulders)

    def start(m):
        C = at(m.a if isinstance(m, DimMark) else m.at)
        R = (B[0] - RING, B[1] - RING, B[2] + RING, B[3] + RING)
        return _ring_param(R, _exit(C, R, mid_x))

    for m in sorted(marks, key=lambda m: (start(m), m.text)):
        C = at(m.a if isinstance(m, DimMark) else m.at)
        R0 = m.r * s
        w = metrics.width(m.text, TEXT)
        done = False
        # the cheapest free spot round the rings, clockwise from the 45° exit: its leader's length, a ring out costing
        # `RING_COST`, the text's run past the view's ends `OVER_COST` a mm; leaders cross only when nothing else is
        # free
        for strict in (True, False):
            spots = []
            for ring in range(MOVES + 1):
                d = RING + BAND * ring
                R = (B[0] - d, B[1] - d, B[2] + d, B[3] + d)
                t0 = _ring_param(R, _exit(C, R, mid_x))
                perim = 2 * (R[2] - R[0] + R[3] - R[1])
                for k in range(int(perim / STEP)):
                    Q = _ring_point(R, t0 + k * STEP)[0]
                    spots.append((math.dist(Q, C) + RING_COST * ring, R, t0 + k * STEP))
            spots.sort(key=lambda x: x[0])
            best = None
            for cost, R, t in spots:
                if best is not None and cost >= best[0]:
                    break
                Q, side = _ring_point(R, t)
                base = Q[1] - TEXT * CAP_HEIGHT / 2
                # on the top and bottom the text may run either way; on a side, away from the view
                for right in ((True, False) if side in ("top", "bottom") else (side == "right",)):
                    x0 = Q[0] + SHOULDER + 1.0 if right else Q[0] - SHOULDER - 1.0 - w
                    box = (x0, base - DESCENT * TEXT, x0 + w, base + ASCENT * TEXT)
                    c = cost + OVER_COST * _overhang(box, B)
                    if best is not None and c >= best[0]:
                        continue
                    m_ = CALLOUT_ROOM
                    if not space.free((box[0] - m_, box[1] - m_, box[2] + m_, box[3] + m_)):
                        continue
                    n = math.dist(Q, C) or 1.0
                    P = (C[0] + (Q[0] - C[0]) / n * R0, C[1] + (Q[1] - C[1]) / n * R0)
                    S = (Q[0] + (SHOULDER if right else -SHOULDER), Q[1])
                    if not (apart(Q, S) and space.line_free(P, Q, leaders=strict, zones=strict)
                            and space.line_free(Q, S)):
                        continue
                    best = (c, right, Q)
            if best is not None:
                _, right, Q = best
                prims, txt, P = _callout_at(C, R0, Q, right, m.text)
                space.add(prims[:2] + [txt])
                space.leaders.append((P, Q))
                shoulders.append((Q, (Q[0] + (SHOULDER if right else -SHOULDER), Q[1])))
                out += prims + [txt]
                done = True
                break
        if not done:
            missed.append(m)
    return out, missed


def _grid(rows, x: float, top: float) -> tuple[list, float]:
    """`(prims, width)`: `rows` of cells (the first the header) as a ruled table, its upper left at (`x`, `top`)."""
    widths = [max(metrics.width(r[j], SMALL) for r in rows) + 2 * CELL for j in range(len(rows[0]))]
    W, H = sum(widths), ROW * len(rows)
    out = [Poly(((x, top), (x + W, top), (x + W, top - H), (x, top - H), (x, top)), "thin")]
    out += [Seg((x, top - ROW * i), (x + W, top - ROW * i), "thin") for i in range(1, len(rows))]
    cx = x
    for w in widths[:-1]:
        cx += w
        out.append(Seg((cx, top), (cx, top - H), "thin"))
    for i, row in enumerate(rows):
        cx = x
        base = top - ROW * (i + 1) + (ROW - SMALL * CAP_HEIGHT) / 2
        for j, cell in enumerate(row):
            if cell:
                out.append(Text((cx + CELL, base), cell, SMALL, "start", 0.0, "dims"))
            cx += widths[j]
    return out, W


def _run(holes) -> str:
    """Table ids as `A1-A4` where they run on in one letter, else listed."""
    ids = sorted(holes, key=_natural)
    keys = [_natural(h) for h in ids]
    if len(ids) > 2 and all(k[0] == keys[0][0] and k[2] == "" for k in keys) and \
            [k[1] for k in keys] == list(range(keys[0][1], keys[0][1] + len(ids))):
        return f"{ids[0]}-{ids[-1]}"
    return ", ".join(ids)


def _table(labels, ords, calls, x, top, block_h) -> list:
    """The hole table's primitives (the module docstring, step 2), its upper left at (`x`, `top`): the holes'
    `Hole | <x> | <y>` (and `Face`) in blocks side by side, then each callout's `Holes | Size`."""
    ids = sorted({m.text for m in labels}, key=_natural)
    vals: dict = {}
    head = {"bottom": "x", "left": "y"}
    for m in ords:
        for h in m.holes:
            vals.setdefault(h, {})[m.edge] = m.text
        if m.axis:
            head[m.edge] = m.axis
    face = {h: c.face for c in calls for h in c.holes}
    faces = len(set(face.values())) > 1
    header = ["Hole", head["bottom"].upper(), head["left"].upper()] + (["Face"] if faces else [])
    rows = [[h, vals.get(h, {}).get("bottom", ""), vals.get(h, {}).get("left", "")] +
            ([face.get(h, "")] if faces else []) for h in ids]
    per = max(MIN_ROWS, int((block_h - ROW) // ROW))
    out, bx = [], x
    for b in range(0, len(rows), per):
        got, w = _grid([header] + rows[b:b + per], bx, top)
        out += got
        bx += w + 4.0
    sizes = [["Holes", "Size"]] + [[_run(c.holes), c.text] for c in sorted(calls, key=lambda c: _natural(
        min(c.holes, key=_natural)))]
    if len(sizes) > 1:
        out += _grid(sizes, bx, top)[0]
    return out


def place_marks(box, marks, origin, s, lines=(), name: str = "", keep=()) -> Placement:
    """`marks` (`drawing.dimension.MARKS`) of a view whose box is `box` (model mm), its (0, 0) at `origin` on the
    sheet at `s`, placed (the module docstring). `lines`: the view's own primitives on the sheet (those of
    `OBSTACLE_KINDS` are what hole ids keep off); `keep`: other marks' primitives already on it (a section's cut line
    and letters), which every text keeps off; `name`: the view's, for the notes."""
    at = _at(origin, s)
    box = box or (0.0, 0.0, 0.0, 0.0)
    B = (*at((box[0], box[1])), *at((box[2], box[3])))
    ords = [m for m in marks if isinstance(m, OrdinateMark)]
    labels = [m for m in marks if isinstance(m, LabelMark)]
    hole_calls = [m for m in marks if isinstance(m, CalloutMark) and m.holes]
    other_calls = [m for m in marks if isinstance(m, CalloutMark) and not m.holes] + \
        [m for m in marks if isinstance(m, DimMark) and m.kind == "diameter"]
    linears = [m for m in marks if isinstance(m, DimMark) and m.kind == "linear"]
    angles = [m for m in marks if isinstance(m, DimMark) and m.kind == "angle"]
    outcomes = {}
    notes = []

    def base_space():
        sp = _Space(B)
        for p in lines:
            if getattr(p, "kind", None) in OBSTACLE_KINDS:
                sp.add_line(p)
        for p in keep:  # its letters are kept clear by texts; a dimension's lines may cross them
            if isinstance(p, Text):
                sp.add_zone(text_box(p))
            else:
                sp.add_line(p)
        return sp

    located = {h for m in ords for h in m.holes}
    table = len(located) > DENSE
    space = base_space()
    prims = []
    if not table:
        prims, fitted = _ordinates(ords, B, at, s, space, wide=False)
        if not fitted and located:
            table = True
        elif not fitted:
            space = base_space()
            prims, _ = _ordinates(ords, B, at, s, space, wide=True)
    if table:
        space = base_space()
        kept = [m for m in ords if not m.holes or m.others]
        for m in ords:
            if m.ref:
                outcomes[m.ref] = "drawn" if m in kept else "table"
        prims, _ = _ordinates(kept, B, at, s, space, wide=True)
        for m in hole_calls:
            if m.ref:
                outcomes[m.ref] = "table"
    else:
        other_calls = hole_calls + other_calls
    id_prims, dropped = _ids(labels, at, s, space)
    prims += id_prims
    notes += [f"not placed: hole id {h}{f' on {name}' if name else ''}" for h in dropped]
    base = {}
    for key, i, sign in (((0.0, -1.0), 1, -1), ((-1.0, 0.0), 0, -1)):
        ts = [text_box(p) for p in prims if isinstance(p, Text) and p.height == TEXT]
        if ts:
            reach = min(t[i] for t in ts) if sign < 0 else max(t[i + 2] for t in ts)
            base[key] = max(FIRST, B[i] - reach + 4.0 + TEXT)
    got, missed = _linears(linears, box, B, at, space, base)
    prims += got
    got, missed_a = _angles(angles, at, s, space)
    prims += got
    got, missed_c = _callouts(other_calls, B, at, s, space)
    prims += got
    for m in missed + missed_a + missed_c:
        notes.append(f"not placed: {m.expr if isinstance(m, DimMark) and m.expr else m.text}"
                     f"{f' on {name}' if name else ''}")
        if m.ref:
            outcomes[m.ref] = "not placed"
    for m in marks:
        if getattr(m, "ref", ()) and m.ref not in outcomes:
            outcomes[m.ref] = "drawn"
    rows = _table(labels, ords, hole_calls, 0.0, 0.0, max(B[3] - B[1], 120.0)) if table else []
    return Placement(tuple(prims), tuple(notes), outcomes, len(dropped) + len(missed) + len(missed_a) +
                     len(missed_c), table, _extent(prims, B), tuple(rows))


def _extent(prims, B) -> tuple:
    """The box of the view's box and `prims`, texts as set (`text_box`)."""
    boxes = [B] + [text_box(p) for p in prims if isinstance(p, Text)]
    lb = box_of([p for p in prims if not isinstance(p, Text)])
    if lb:
        boxes.append(lb)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
