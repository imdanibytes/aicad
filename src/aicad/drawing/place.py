"""The placement rule (M9 spec §9): where a view's dimensions, ordinates, callouts and hole ids go, so
their texts never meet each other or the view's lines. Sheet mm, Helvetica's widths (`drawing.text`). Pure.

`place_marks(box, marks, origin, s, lines=(), name="")` places one view's marks (`drawing.dimension.MARKS`; its
`box` in model mm, its (0, 0) at `origin` on the sheet, `s` sheet mm per model mm, `lines` its own primitives on the
sheet) and returns a `MarkPlacement`. In order:

1. **Ordinates** (ISO 129-1 §9.3) in one band along the view's bottom and left edges. Values closer than `PITCH`
   are jogged apart along their edge (the least total move that keeps them in order), the extension line kinked
   between the edge and the band.
2. **Dense views** (the M9b decision): a view locating more than `DENSE` holes, or one whose ordinates cannot be
   jogged apart within their edge, locates its holes by a **hole table** instead (ISO 129-1's tabular
   dimensioning): the holes' ordinates are not drawn (the origin's `0` and a pocket's corners still are), and a
   table of `Hole | <x> | <y>` (the view's shop axes; a `Face` column when the holes come from more than one
   face, or any from the far side) is made, in blocks side by side, with a `Holes | Size` table of the view's hole callouts beside it
   (`MarkPlacement.table_prims`, its upper left at (0, 0); `drawing.sheet` puts it in the free space as a view of its
   own). The hole callouts' leaders are dropped: a dense view's leaders were what crossed and piled up, and the ids
   beside the holes tie each hole to its row, its letter to its size. **Cut-outs** (`CutOutMark`: pockets, slots,
   windows) go the same way in a view with more than `DENSE` of them, or whose ordinates still do not fit with its
   holes in a table: an id in each, a `Cut-out | <x> | <y>` table of their reference points and a `Cut-outs | Size`
   one, a row for all alike. A `TableMark`'s rows (a sweep's path) are always in the table.
3. **Hole ids** (`A1`), `LABEL` high, at the first of the circle's four diagonal spots where the text meets no other
   text, line or hole and reads as its own hole's (`_own`: nearer it than any other callout's hole, by circle or by
   centre, so `L1` never sits beside `K1`'s hole); in table mode more spots are tried. An id with no free spot
   beside its hole goes up to `FAR` mm out on a thin leader from its circle (`crowded`); one with none there either is
   dropped (`not placed`). Fix: a spot is clean when the id keeps `READ` mm from every other text, is
   nearer its own hole than any other (of its letter too) and sits by a point of its circle within the view's drawn
   lines' box; an id with only a free spot is placed there but `crowded`, as is a pair of holes at least `APART` mm
   apart whose circles come within `READ` on the sheet, and any two texts that overlap (`MarkPlacement.crowded`, a
   `crowded: ...` note), which `drawing.sheet` counts like a mark not placed. Every id keeps `READ` clear round it
   for the texts placed after.
4. **Linear dimensions** outside the view's box, on the side nearer their points, in bands `BAND` apart from
   `FIRST` (past the ordinates' band on the bottom and left), the shortest spans first and so nearest; a text that
   meets another text, a line or the view, or a dimension line that runs over another on its band, moves out a
   band, at most `MOVES` times, then is listed `not placed: <expression>`. Angles move their arc out the same way.
5. **Callouts** (hole callouts, edge callouts, declared diameters), in the order of the side each is nearest: a
   straight leader from the hole's circle, in any direction, to the cheapest spot on a ring round the view's box
   (rings `BAND` apart, at most `MOVES` further out) where the text, on a `SHOULDER` mm shoulder, meets nothing and
   the leader runs through no text. A spot costs its leader's length (so leaders stay short and take the nearest
   free side), `RING_COST` a ring out, `OVER_COST` a mm the text runs past the view's ends and `CROSS_COST` for
   each soft crossing (`_Space.crossings`: a hidden line, an ordinate's or a linear dimension's line, `ZONE` for an
   ordinate band, so the free sides come first). A leader crossing anything hard (another leader or shoulder, a
   hole circle not its own, a visible line inside the view, running on a line) is taken only when no clean spot is
   within `REACH_MORE` mm, and counts in `MarkPlacement.crossed`, which `drawing.sheet` treats as a
   mark not placed when it picks the scale. A leader whose tip would lie on the circle outside the view's box (a
   saddle's half bore, whose arc there is not drawn) runs on through the centre to the far side (`_tip`). Callouts
   on one side stack along it; two shoulders keep `KNEE` apart,
   so no two leaders meet at one knee.

`MarkPlacement`: the primitives (sheet mm), the notes (`not placed: ...`), what each mark's record became (`outcomes`:
`{ref: "drawn" | "table" | "not placed"}`), the count not placed, whether its holes went in a table, the box of it
all (`extent`), the hole table, the callouts whose leaders cross something hard (`crossed`) and each leader's
`(tip, knee, shoulder's end, centre)` (`leaders`). With `table_on_cross`, a view whose hole callouts' leaders cross
locates its holes by a table instead. `text_box(t)` is a text's box as the writers set it."""
import math
import re
from dataclasses import dataclass
from itertools import pairwise

from aicad.drawing import symbols
from aicad.drawing import text as metrics
from aicad.drawing.callouts import far_text
from aicad.drawing.dimension import (
    DEV,
    GAP,
    LABEL,
    LIFT,
    REACH,
    STACK,
    TEXT,
    CalloutMark,
    CutOutMark,
    DimMark,
    LabelMark,
    OrdinateMark,
    TableMark,
    _angle,
    _head,
    _linear,
    dim_texts,
    linear_side,
    text_width,
)
from aicad.drawing.model import Arc, Poly, Seg, Text, box_of
from aicad.drawing.text import CAP_HEIGHT

FIRST, BAND = 10.0, 7.0  # spec §9: the first band's distance from the view, and the bands' pitch
MOVES = 6  # a mark moves out at most this many bands
PITCH = 4.0  # mm between ordinate values' centres along their edge (their texts 2.5mm across)
KINK = (1.5, 5.0)  # a jogged ordinate's line bends between these distances past the edge
SPREAD = 5.0  # an ordinate's value may jog this far past the view's ends
WIDE_RUN = 1.5  # times its edge an edge's ordinates may run on past the view before the crowded ones are left out
SHOULDER = 5.0  # a callout's shoulder (spec §9)
CALLOUT_ROOM = 1.5  # mm a callout's text keeps clear of everything, so it never reads as part of another
RING = 6.0  # a callout's first ring from the view's box
KNEE = 3.0  # mm two callouts' shoulders keep apart, so no two leaders read as one
STEP = 1.5  # mm between the spots tried round a ring
RING_COST, OVER_COST = 20.0, 2.0  # a callout's spot costs its leader (mm), this a ring out, this a mm past the view
REACH_MORE = 120.0  # mm a leader may run past the nearest spot's before one that crosses something is taken
CROSS_COST, HARD_COST = 6.0, 400.0  # and this an ordinate's line it crosses, this anything else (`_Space.crossings`)
ZONE = 10  # an ordinate band a leader runs through costs as many crossings: the free sides first
DIM_LINE = 2  # and a linear dimension's line this many
OWN = 1.0  # mm a hole id is nearer its own hole's circle than any other's
DENSE = 12  # more holes than this to locate in one view: a hole table
ROW, CELL, SMALL = 4.5, 1.2, 2.5  # a hole table's row pitch, cell padding and text height
MIN_ROWS = 12  # a table block holds at least this many rows
CELL_MM = 8.0  # the obstacle grid's squares, at least
CLEAR = 0.4  # mm kept between a text and anything else
ARC_TOL = 0.5  # mm a hole's circle point may lie past the view's drawn lines' box and still be by the part
READ = 1.5  # mm a hole id keeps from every other text, so two ids never read as one run
APART = 2.0  # mm (model) two holes' circles are apart at least for their drawn circles to have to be `READ` apart
ASCENT, DESCENT = 0.75, 0.21  # a Helvetica line's extent above and below its baseline, in em
OBSTACLE_KINDS = ("visible", "outline", "hidden", "thread", "cut")  # a view's lines hole ids keep off


def text_box(t: Text) -> tuple:
    """`(x0, y0, x1, y1)` of `t` as set in Helvetica: its advance along the baseline, `ASCENT` above it and `DESCENT`
    below, turned by its angle."""
    w = metrics.width(t.text, t.height)
    f = {"start": 0.0, "middle": 0.5, "end": 1.0}[t.anchor]
    a = math.radians(t.angle)
    c, s = math.cos(a), math.sin(a)
    ascent, descent = _set(t.text)
    xs, ys = [], []
    for u in (-f * w, (1 - f) * w):
        for v in (-descent * t.height, ascent * t.height):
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
    ids may sit in; kept in a grid of `CELL_MM` squares so a test looks only at what lies near. Each line and circle
    carries what it is (`tag`: `visible` or `hidden` for the view's own, `hole` for a hole's circle, `box` for the box's sides, `dim` for a linear dimension's,
    `ord` for an ordinate's, `lead` for a callout's leader and shoulder, `keep` for a section's cut line), which a
    leader's crossings are judged by (`crossings`)."""

    def __init__(self, view):
        self.view = view
        self.cell = max(CELL_MM, (view[2] - view[0]) / 32, (view[3] - view[1]) / 32)  # a huge view: coarser
        self.grid: dict = {}  # (i, j) -> [entry]; ("r", box) | ("z", box) | ("s", p, q, tag, box) | ("c", c, r, tag, box)
        x0, y0, x1, y1 = view
        for p, q in (((x0, y0), (x1, y0)), ((x1, y0), (x1, y1)), ((x1, y1), (x0, y1)), ((x0, y1), (x0, y0))):
            self.add_seg(p, q, "box")

    def _cells(self, box):
        k = self.cell
        i0, j0 = math.floor(box[0] / k), math.floor(box[1] / k)
        i1, j1 = math.floor(box[2] / k), math.floor(box[3] / k)
        return [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]

    def _put(self, entry) -> None:
        for c in self._cells(entry[-1]):
            self.grid.setdefault(c, []).append(entry)

    def _near(self, box, pad: float) -> list:
        return list(self._box_entries(box, pad))

    def _box_entries(self, box, pad: float):
        """The entries whose boxes meet `box` grown by `pad`, each once; a generator, so a test may stop at the first
        that decides it."""
        e9 = pad + 1e-9
        x0, y0, x1, y1 = box[0] - e9, box[1] - e9, box[2] + e9, box[3] + e9
        k, grid = self.cell, self.grid
        seen = set()
        for i in range(math.floor(x0 / k), math.floor(x1 / k) + 1):
            for j in range(math.floor(y0 / k), math.floor(y1 / k) + 1):
                for e in grid.get((i, j), ()):
                    r = e[-1]
                    if r[0] > x1 or r[2] < x0 or r[1] > y1 or r[3] < y0:
                        continue
                    n = id(e)
                    if n not in seen:
                        seen.add(n)
                        yield e

    def _near_seg(self, p, q, pad: float) -> list:
        """`_near` for the segment `p`-`q` (`_seg_entries`)."""
        return list(self._seg_entries(p, q, pad))

    def _seg_entries(self, p, q, pad: float):
        """The entries near the segment `p`-`q`, each once, from `p`'s end on: only the cells it runs through, grown
        by `pad`, column by column (a segment whose padded box spans at most two cells each way, or upright, takes
        its box's), and only entries whose boxes meet the padded segment's box; a generator, so a test may stop at
        the first that decides it (the leaders' cost)."""
        k, e9 = self.cell, pad + 1e-9  # the pre-check a hair wide, so rounding never drops a touching entry
        bx0, by0 = min(p[0], q[0]) - e9, min(p[1], q[1]) - e9
        bx1, by1 = max(p[0], q[0]) + e9, max(p[1], q[1]) + e9
        i0, j0, i1, j1 = math.floor(bx0 / k), math.floor(by0 / k), math.floor(bx1 / k), math.floor(by1 / k)
        dx = q[0] - p[0]
        if (i1 - i0 <= 1 and j1 - j0 <= 1) or abs(dx) < 1e-9:
            cells = [(i, j) for i in range(i0, i1 + 1) for j in range(j0, j1 + 1)]
        else:  # column by column: the y the segment spans across each column (padded), and those cells
            cells = []
            slope = (q[1] - p[1]) / dx
            lo_x, hi_x = min(p[0], q[0]), max(p[0], q[0])
            for i in (range(i0, i1 + 1) if dx > 0 else range(i1, i0 - 1, -1)):
                xa, xb = max(lo_x, i * k - e9), min(hi_x, (i + 1) * k + e9)
                if xa > xb:
                    continue
                ya, yb = p[1] + slope * (xa - p[0]), p[1] + slope * (xb - p[0])
                cells += [(i, j) for j in range(math.floor((min(ya, yb) - e9) / k),
                                                math.floor((max(ya, yb) + e9) / k) + 1)]
        seen = set()
        grid = self.grid
        for c in cells:
            for e in grid.get(c, ()):
                r = e[-1]
                if r[0] > bx1 or r[2] < bx0 or r[1] > by1 or r[3] < by0:
                    continue
                i = id(e)
                if i not in seen:
                    seen.add(i)
                    yield e

    def copy(self) -> "_Space":
        """A copy to place into without changing this one."""
        out = _Space.__new__(_Space)
        out.view, out.cell = self.view, self.cell
        out.grid = {c: list(es) for c, es in self.grid.items()}
        return out

    def add_text(self, box) -> None:
        self._put(("r", tuple(box)))

    def add_room(self, box) -> None:
        """A box other texts keep out of, which leaders may cross (a hole id's room, `READ`)."""
        self._put(("g", tuple(box)))

    def add_zone(self, box) -> None:
        """A box other texts keep out of, which lines may cross (an ordinate band)."""
        self._put(("z", tuple(box)))

    def add_seg(self, p, q, tag: str = "visible") -> None:
        self._put(("s", p, q, tag, _seg_box(p, q)))

    def add_line(self, prim, tag: str = "visible") -> None:
        if isinstance(prim, Arc) and prim.full:
            c, r = prim.c, prim.r
            self._put(("c", c, r, tag, (c[0] - r, c[1] - r, c[0] + r, c[1] + r)))
            return
        for p, q in _segments(prim):
            self.add_seg(p, q, tag)

    def add(self, prims, tag: str = "visible") -> None:
        for p in prims:
            if isinstance(p, Text):
                self.add_text(text_box(p))
            else:
                self.add_line(p, tag)

    def on_line(self, p, tol: float = 0.3) -> bool:
        """Whether the point `p` lies on one of the view's own visible lines (within `tol` mm)."""
        for e in self._near((p[0], p[1], p[0], p[1]), tol):
            if e[0] == "s" and e[3] == "visible" and _seg_dist(p, e[1], e[2]) <= tol:
                return True
            if e[0] == "c" and e[3] == "visible" and abs(math.dist(p, e[1]) - e[2]) <= tol:
                return True
        return False

    def free(self, box, inside: bool = False, text_pad: float = CLEAR) -> bool:
        """Whether a text at `box` meets nothing; outside the view's box unless `inside`; other texts kept `text_pad`
        mm off."""
        if not inside and meets(box, self.view, CLEAR):
            return False
        pad = max(CLEAR, text_pad)
        for e in self._box_entries(box, pad):
            if not meets(box, e[-1], text_pad if e[0] == "r" else CLEAR):
                continue
            if e[0] in "rzg" or (e[0] == "s" and seg_hits(e[1], e[2], box, CLEAR)) or \
                    (e[0] == "c" and circle_hits(e[1], e[2], box, CLEAR)):
                return False
        return True

    def line_free(self, p, q) -> bool:
        """Whether the segment `p`-`q` crosses no text."""
        return not any(e[0] == "r" and seg_hits(p, q, e[1], 0.2) for e in self._seg_entries(p, q, 0.2))

    def crossings(self, p, q, own=None, stop: bool = False) -> tuple[int, int] | None:
        """`(hard, soft)`: what the leader `p`-`q` crosses, None when it runs through a text. Hard: another leader or shoulder, a hole
        circle other than its own (about `own`), a visible line of the view past the one it leaves the view by. Soft:
        a hidden line, an ordinate's line, a linear dimension's (`DIM_LINE` each) and a section's cut line, which a
        leader may cross where nothing else is free, and an ordinate band (`ZONE` of them). Running on a line is hard;
        touching one at an end is no crossing. `stop`: return at the first hard crossing."""
        hard = soft = seen = 0
        for e in self._seg_entries(p, q, 0.2):
            if e[0] == "g":
                continue
            if e[0] in "rz":
                if e[0] == "r" and seg_hits(p, q, e[1], 0.2):
                    return None
                if e[0] == "z" and seg_hits(p, q, e[1]):
                    soft += ZONE
                continue
            if e[0] == "c":
                if (own is None or math.dist(e[1], own) > 1e-6) and _seg_circle(p, q, e[1], e[2]):
                    hard += 1
                    if stop:
                        break
                continue
            if e[0] != "s" or e[3] == "box":
                continue
            if _along(p, q, e[1], e[2]):  # running on a line reads as part of it
                hard += 1
                continue
            if not _crosses(p, q, e[1], e[2]):
                continue
            if e[3] == "visible":
                seen += 1
            elif e[3] == "lead":
                hard += 1
            else:
                soft += DIM_LINE if e[3] == "dim" else 1
            if stop and hard + max(0, seen - 1):
                break
        return hard + max(0, seen - 1), soft


def _seg_dist(p, a, b) -> float:
    """The distance from the point `p` to the segment `a`-`b`."""
    d = (b[0] - a[0], b[1] - a[1])
    n = d[0] * d[0] + d[1] * d[1]
    t = 0.0 if n < 1e-18 else max(0.0, min(1.0, ((p[0] - a[0]) * d[0] + (p[1] - a[1]) * d[1]) / n))
    return math.dist(p, (a[0] + t * d[0], a[1] + t * d[1]))


def _crosses(p1, p2, q1, q2, end: float = 0.05) -> bool:
    """Whether segments `p1`-`p2` and `q1`-`q2` cross, more than `end` mm from either's ends."""
    d1 = (p2[0] - p1[0], p2[1] - p1[1])
    d2 = (q2[0] - q1[0], q2[1] - q1[1])
    den = d1[0] * d2[1] - d1[1] * d2[0]
    l1, l2 = math.hypot(*d1), math.hypot(*d2)
    if abs(den) < 1e-12 * max(l1 * l2, 1e-12) or l1 < 2 * end or l2 < 2 * end:
        return False
    w = (q1[0] - p1[0], q1[1] - p1[1])
    t = (w[0] * d2[1] - w[1] * d2[0]) / den
    u = (w[0] * d1[1] - w[1] * d1[0]) / den
    return end / l1 < t < 1 - end / l1 and end / l2 < u < 1 - end / l2


def _along(p, q, a, b, tol: float = 1.0, run: float = 3.0, sin_max: float = 0.17) -> bool:
    """Whether the segment `p`-`q` runs on or beside `a`-`b`: within 10° of it (`sin_max`) and `tol` mm of it for
    more than `run` mm, so it would read as part of that line."""
    d = (q[0] - p[0], q[1] - p[1])
    e = (b[0] - a[0], b[1] - a[1])
    ld, le = math.hypot(*d), math.hypot(*e)
    if ld < run or le < run or abs(d[0] * e[1] - d[1] * e[0]) > sin_max * ld * le:
        return False
    u = (e[0] / le, e[1] / le)

    def off(x):  # signed distance from the line a-b, and position along it
        return (x[0] - a[0]) * u[1] - (x[1] - a[1]) * u[0], (x[0] - a[0]) * u[0] + (x[1] - a[1]) * u[1]

    (o0, t0), (o1, t1) = off(p), off(q)
    if abs(t1 - t0) < 1e-12:
        return False
    # the stretch of p-q within `tol` of the line (its offset is linear in t), clipped to a-b's extent
    lo, hi = sorted(((-tol - o0) / (o1 - o0), (tol - o0) / (o1 - o0))) if abs(o1 - o0) > 1e-12 else \
        ((0.0, 1.0) if abs(o0) <= tol else (1.0, 0.0))
    lo, hi = max(lo, 0.0), min(hi, 1.0)
    if hi <= lo:
        return False
    ta, tb = sorted((t0 + (t1 - t0) * lo, t0 + (t1 - t0) * hi))
    return min(tb, le) - max(ta, 0.0) > run * abs(t1 - t0) / ld


def _seg_circle(p, q, c, r) -> bool:
    """Whether the segment `p`-`q` crosses the circle about `c` of radius `r` (passes within it and out)."""
    dx, dy = q[0] - p[0], q[1] - p[1]
    n = dx * dx + dy * dy
    t = 0.0 if n < 1e-18 else max(0.0, min(1.0, ((c[0] - p[0]) * dx + (c[1] - p[1]) * dy) / n))
    near = math.hypot(p[0] + dx * t - c[0], p[1] + dy * t - c[1])
    return near < r - 1e-6 and max(math.dist(p, c), math.dist(q, c)) > r + 1e-6


@dataclass(frozen=True)
class MarkPlacement:
    """One view's marks placed (the module docstring)."""

    prims: tuple
    notes: tuple
    outcomes: dict
    unplaced: int
    table: bool
    extent: tuple
    table_prims: tuple = ()
    crossed: int = 0
    leaders: tuple = ()
    crowded: int = 0


def _at(origin, s):
    def at(q):
        return (origin[0] + q[0] * s, origin[1] + q[1] * s)
    return at


def isotonic(ys) -> list:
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
    r = isotonic([p - i * pitch for i, p in enumerate(ps)])
    top = hi - (n - 1) * pitch
    return [min(max(v, lo), top) + i * pitch for i, v in enumerate(r)]


def _ordinates(marks, B, at, s, space, wide: bool, dropped: list | None = None) -> tuple[list, bool]:
    """`(prims, fitted)`: the ordinate marks drawn in their band, jogged apart (the module docstring, step 1);
    `fitted` False when an edge's values do not fit (then, `wide`, they run on past the view's end, as far as
    `WIDE_RUN` times the edge; past that, each value too near the one before is left out and added to `dropped`: so
    many values no scale lays them out, a lattice's corners, which only a larger scale or sheet can space)."""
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
            if dropped is not None and got and got[-1] > lo + WIDE_RUN * (hi - lo):
                kept, last = [], -math.inf
                for k in order:  # the origin's 0 and every value a pitch past the last kept, in order along the edge
                    if pos[k] >= last + PITCH - 1e-9 and lo - 1e-9 <= pos[k] <= hi + 1e-9:
                        kept.append(k)
                        last = pos[k]
                dropped += [ms[k] for k in order if k not in kept]
                ms_kept = [ms[k] for k in kept]
                pos = [pos[k] for k in kept]
                ms = ms_kept
                order = list(range(len(ms)))
                got = spread(pos, lo, hi) or pos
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
    space.add(out, "ord")
    return out, fitted


def _ids(labels, at, s, space, shape=None) -> tuple[list, list, list]:
    """`(prims, dropped, crowded)`: each hole id at its first clean spot (`READ` mm from every other text, and nearer
    its own hole than any other, of its letter or not), else at its first free spot (the module docstring, step 3),
    else further out on a leader (`_far_id`); either is `crowded`: the scale search treats it as a mark not placed. `shape`: the box of the view's
    visible lines (sheet mm); a clean spot is beside a point of the circle within it."""
    out, dropped, crowded, leaders = [], [], [], []
    cap, asc, desc = LABEL * CAP_HEIGHT, LABEL * ASCENT, LABEL * DESCENT
    for m in sorted(labels, key=lambda m: _natural(m.text)):
        C, R = at(m.at), m.r * s
        spots = []  # (text, its direction from the centre)
        r2 = 1 / math.sqrt(2)
        for extra in (0.0, 1.5, 3.5):
            d = R * r2 + 0.8 + extra * r2
            spots += [(Text((C[0] + d, C[1] - d - asc), m.text, LABEL, "start"), (r2, -r2)),
                      (Text((C[0] + d, C[1] + d + desc), m.text, LABEL, "start"), (r2, r2)),
                      (Text((C[0] - d, C[1] - d - asc), m.text, LABEL, "end"), (-r2, -r2)),
                      (Text((C[0] - d, C[1] + d + desc), m.text, LABEL, "end"), (-r2, r2))]
            e = R + 0.8 + extra
            spots += [(Text((C[0] + e, C[1] - cap / 2), m.text, LABEL, "start"), (1.0, 0.0)),
                      (Text((C[0] - e, C[1] - cap / 2), m.text, LABEL, "end"), (-1.0, 0.0)),
                      (Text((C[0], C[1] + e + desc), m.text, LABEL, "middle"), (0.0, 1.0)),
                      (Text((C[0], C[1] - e - asc), m.text, LABEL, "middle"), (0.0, -1.0))]
        # a spot beside a part of the circle off the view's drawn lines (a saddle's half bore, whose
        # arc below the part is not there) would float in empty space: only the spots beside the part are clean
        drawn = [t for t, u in spots if shape is None or (
            shape[0] - ARC_TOL <= C[0] + R * u[0] <= shape[2] + ARC_TOL and
            shape[1] - ARC_TOL <= C[1] + R * u[1] <= shape[3] + ARC_TOL)]
        if R <= 0 or not drawn:
            drawn = [t for t, _ in spots]
        spots = drawn + [t for t, _ in spots if t not in drawn]  # only a crowded id sits by the undrawn part
        letter = _natural(m.text)[0]
        every = [(at(o.at), o.r * s) for o in labels if o is not m and math.dist(o.at, m.at) > 1e-9]
        others = [(at(o.at), o.r * s) for o in labels if o is not m and math.dist(o.at, m.at) > 1e-9 and
                  _natural(o.text)[0] != letter]  # one letter is one callout: its own ids may sit as they fall
        spots = [Text(t.at, t.text, t.height, t.anchor, 0.0, "dims") for t in spots]
        boxes = [text_box(t) for t in spots]
        got = next((i for i, b in enumerate(boxes[:len(drawn)]) if space.free(b, inside=True, text_pad=READ) and
                    _own(b, C, R, every)), None)
        if got is None:
            got = next((i for i, b in enumerate(boxes) if space.free(b, inside=True) and _own(b, C, R, others)), None)
            if got is not None:
                crowded.append(m.text)
        if got is None:  # last: further out on a short leader from its circle, `crowded` (a larger scale is better)
            far = _far_id(m, C, R, space, others)
            if far is None:
                dropped.append(m.text)
                continue
            text, leader = far
            crowded.append(m.text)
            space.add_text(text_box(text))
            space.add(leader, "lead")
            out.append(text)
            leaders += leader
            continue
        space.add_text(boxes[got])
        out.append(spots[got])
    g = READ - CLEAR  # the texts placed after keep `READ` off every id
    for t in out:
        b = text_box(t)
        space.add_room((b[0] - g, b[1] - g, b[2] + g, b[3] + g))
    return out + leaders, dropped, crowded


FAR = (6.0, 10.0, 15.0, 22.0)  # mm past a hole's circle a crowded id may sit, on a leader, when no spot by it is free


def _far_id(m, C, R, space, others):
    """`(text, [leader])`: hole id `m` (its circle's centre `C`, radius `R` on the sheet) at the first free spot `FAR`
    mm out in one of eight directions, nearer its own hole than any other callout's (`_own`), on a thin leader from
    its circle; else None."""
    cap, asc, desc = LABEL * CAP_HEIGHT, LABEL * ASCENT, LABEL * DESCENT
    r2 = 1 / math.sqrt(2)
    for extra in FAR:
        for u in ((r2, -r2), (r2, r2), (-r2, -r2), (-r2, r2), (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)):
            e = R + extra
            x, y = C[0] + u[0] * e, C[1] + u[1] * e
            anchor = "start" if u[0] > 1e-9 else "end" if u[0] < -1e-9 else "middle"
            base = y - cap / 2 if abs(u[1]) < 1e-9 else (y + desc if u[1] > 0 else y - asc)
            t = Text((x + 0.5 * u[0], base), m.text, LABEL, anchor, 0.0, "dims")
            b = text_box(t)
            if not (space.free(b, inside=True, text_pad=READ) and _own(b, C, R, others)):
                continue
            return t, [Seg((C[0] + u[0] * R, C[1] + u[1] * R), (x, y), "dim")]
    return None


def _side_by_side(spans, pad: float = 0.0):
    """The pairs of `spans` (`(lo, hi, thing)`) whose extents overlap or come closer than `pad`, as `(thing, thing)`:
    a sweep in the order of their low ends, the only order in which the first span past one ends the search."""
    spans = sorted(spans, key=lambda x: x[0])
    for i, (_, hi, a) in enumerate(spans):
        for lo, _, b in spans[i + 1:]:
            if lo >= hi + pad:
                break
            yield a, b


def _close_holes(labels, s) -> list:
    """The pairs of hole ids whose circles lie `APART` mm or more apart in the model but under `READ` mm apart on the
    sheet at `s` (their marks run together, so neither hole nor id reads as its own; a larger scale
    parts them). Holes whose circles meet or nearly do in the model are left alone: no scale parts them."""
    spans = [(m.at[0] - m.r, m.at[0] + m.r, m) for m in labels if m.r > 0]
    out = []
    for a, b in _side_by_side(spans, READ / s):
        gap = math.dist(a.at, b.at) - a.r - b.r
        if APART - 1e-9 <= gap < READ / s - 1e-9:
            out.append((a.text, b.text, gap * s))
    return out


def _stacked(p: Text, q: Text) -> bool:
    """Whether `p` and `q` are one dimension's two limit deviations (`dimension.dim_texts`): `DEV` high, one angle,
    left-aligned, one `STACK` above the other."""
    if p.height != DEV or q.height != DEV or p.angle != q.angle or p.anchor != q.anchor:
        return False
    a = math.radians(p.angle)
    dx, dy = q.at[0] - p.at[0], q.at[1] - p.at[1]
    along, up = dx * math.cos(a) + dy * math.sin(a), -dx * math.sin(a) + dy * math.cos(a)
    return abs(along) < 1e-6 and abs(abs(up) - STACK) < 1e-6


def _text_clashes(prims) -> list:
    """The pairs of texts among `prims` whose boxes as set overlap (`text_box`), a dimension's own stacked deviations
    apart (`_stacked`)."""
    boxes = [(text_box(p), p) for p in prims if isinstance(p, Text)]
    return [(p.text, q.text) for (a, p), (b, q) in _side_by_side([(b[0], b[2], (b, p)) for b, p in boxes])
            if b[1] < a[3] and a[1] < b[3] and not _stacked(p, q)]


def _own(box, C, R, others) -> bool:
    """Whether the id at `box` reads as its own hole's (about `C`, radius `R`): nearer it, by `OWN` mm, than any
    other callout's hole's circle (`others`: `[(centre, radius)]`) or than its centre (a large bore's circle may pass
    near), so `L1` never sits beside `K1`'s hole."""
    def gap(c, r):
        return math.hypot(max(box[0] - c[0], 0.0, c[0] - box[2]), max(box[1] - c[1], 0.0, c[1] - box[3])) - r
    mid = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
    mine, near = gap(C, R), math.dist(mid, C)
    return all(gap(c, r) >= mine + OWN or math.dist(mid, c) >= near + OWN for c, r in others)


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
                space.add(prims, "dim")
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
                space.add(prims, "dim")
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


def _tip(C, R0, Q, space) -> tuple:
    """A leader's arrow tip on the circle of radius `R0` about `C`, toward `Q`; where the view draws no line there
    and does on the far side (a saddle's half bore, a bore through an edge: that part of its arc is not drawn), the
    leader runs on through the centre to the far side instead (M9c showcase)."""
    n = math.dist(Q, C) or 1.0
    u = ((Q[0] - C[0]) / n, (Q[1] - C[1]) / n)
    P = (C[0] + u[0] * R0, C[1] + u[1] * R0)
    if R0 > 0 and space is not None and not space.on_line(P):
        far = (C[0] - u[0] * R0, C[1] - u[1] * R0)
        if space.on_line(far):
            return far
    return P


def _set(text: str) -> tuple:
    """`(ascent, descent)` of a line of `text`, in em: a framed one's reaches its rules."""
    if "│" not in text:
        return ASCENT, DESCENT
    low, high = symbols.FRAMED
    return max(ASCENT, high * CAP_HEIGHT), max(DESCENT, -low * CAP_HEIGHT)


def _stand(P, u) -> list:
    """A datum's filled triangle, standing on the surface at `P`, its leader away along the unit `u`."""
    a, n = 0.6 * TEXT, (-u[1], u[0])
    top = (P[0] + u[0] * a, P[1] + u[1] * a)
    feet = [(P[0] + k * n[0] * a / 2, P[1] + k * n[1] * a / 2) for k in (1, -1)]
    # filled by strokes from its foot to its point: a writer has lines, not areas
    rungs = [Seg((feet[0][0] + (feet[1][0] - feet[0][0]) * k / 8, feet[0][1] + (feet[1][1] - feet[0][1]) * k / 8), top,
                 "dim") for k in range(9)]
    return [Seg(*feet, "dim"), *rungs]


def _callout_at(C, R0, Q, right, text, space=None, head: str = "arrow") -> tuple:
    """`(prims, texts, P)`: a callout's leader and shoulder starting at `Q` (a spot on a ring) toward the `right` or
    left, its text's `Text`s (`dimension.dim_texts`: limits stacked) and its arrow's tip."""
    k = 1.0 if right else -1.0
    S = (Q[0] + k * SHOULDER, Q[1])
    t = dim_texts((S[0] + k * 1.0, Q[1] - TEXT * CAP_HEIGHT / 2), text, TEXT, "start" if right else "end")
    dx, dy = Q[0] - C[0], Q[1] - C[1]
    n = math.hypot(dx, dy) or 1.0
    u = (dx / n, dy / n)
    P = _tip(C, R0, Q, space)
    prims = [Seg(P, Q, "dim"), Seg(Q, S, "dim"), *(_head(P, u) if head == "arrow" else _stand(P, u))]
    return prims, t, P


def _overhang(box, B) -> float:
    return max(0.0, box[2] - B[2]) + max(0.0, B[0] - box[0])


def _nearest_side(C, B) -> float:
    """Where on the ring round the box `B` the point `C` is nearest (`_ring_param`): the order callouts are placed in,
    so those on one side stack in turn."""
    R = (B[0] - RING, B[1] - RING, B[2] + RING, B[3] + RING)
    gaps = ((C[0] - R[0], (R[0], min(max(C[1], R[1]), R[3]))), (R[2] - C[0], (R[2], min(max(C[1], R[1]), R[3]))),
            (C[1] - R[1], (min(max(C[0], R[0]), R[2]), R[1])), (R[3] - C[1], (min(max(C[0], R[0]), R[2]), R[3])))
    return _ring_param(R, min(gaps, key=lambda g: g[0])[1])


def _callouts(marks, B, at, s, space) -> tuple[list, list, int, list]:
    """`_placed_callouts` in each of three orders (by side, by the gap to the box's edge, the widest first), on a copy
    of `space` each: the one with the fewest leaders crossing something, then the fewest not placed, then the
    shortest leaders in all (a greedy placement's first callouts can box in the later ones); an order placing every
    callout with none crossing is taken without trying the later ones."""
    def centre(m):
        return at(m.a if isinstance(m, DimMark) else m.at)

    def edge_gap(m):
        C = centre(m)
        return min(C[0] - B[0], B[2] - C[0], C[1] - B[1], B[3] - C[1])

    orders = (lambda m: (_nearest_side(centre(m), B), m.text),
              lambda m: (round(edge_gap(m), 6), _nearest_side(centre(m), B), m.text),
              lambda m: (-metrics.width(m.text, TEXT), _nearest_side(centre(m), B), m.text))
    best = None
    for key in orders if len(marks) > 1 else orders[:1]:
        got = _placed_callouts(sorted(marks, key=key), B, at, s, space.copy())
        score = (got[2], len(got[1]), round(sum(math.dist(P, Q) for P, Q, _, _ in got[3]), 6))
        if best is None or score < best[0]:
            best = (score, got)
        if not score[0] and not score[1]:  # every callout placed, none crossing: the other orders are not tried
            break
    return best[1]


def _placed_callouts(marks, B, at, s, space) -> tuple[list, list, int, list]:
    """`(prims, not_placed, crossed, leaders)`: each callout's leader and text (the module docstring, step 5);
    `crossed` counts those whose leaders could only cross something hard (`_Space.crossings`); `leaders` are each
    one's `(P, Q, S, C)`: its arrow's tip, knee and shoulder's end, and the centre it leads from."""
    out, missed, crossed = [], [], 0
    shoulders = []  # the placed callouts' (Q, S): a leader's knee and its shoulder's end
    leaders = []  # (P, Q, S, centre) each

    def apart(Q, S) -> bool:
        lo, hi = min(Q[0], S[0]), max(Q[0], S[0])
        return all(abs(Q[1] - q[1]) >= KNEE or lo - max(q[0], e[0]) >= KNEE or min(q[0], e[0]) - hi >= KNEE
                   for q, e in shoulders)

    def centre(m):
        return at(m.a if isinstance(m, DimMark) else m.at)

    for m in marks:
        C = centre(m)
        R0 = m.r * s
        w = text_width(m.text, TEXT)
        # every spot round the rings, cheapest first: its leader's length, a ring out `RING_COST`, the text's run past
        # the view's ends `OVER_COST` a mm, a soft crossing `CROSS_COST`; a hard crossing only when nothing else is
        # free (then `HARD_COST` each, and it counts as `crossed`)
        spots = []
        for ring in range(MOVES + 1):
            d = RING + BAND * ring
            R = (B[0] - d, B[1] - d, B[2] + d, B[3] + d)
            perim = 2 * (R[2] - R[0] + R[3] - R[1])
            for k in range(int(perim / STEP)):
                Q = _ring_point(R, k * STEP)[0]
                spots.append((math.dist(Q, C) + RING_COST * ring, k, R))
        spots.sort(key=lambda x: (x[0], x[1], x[2]))
        best = None
        near = spots[0][0] if spots else 0.0
        for clean, reach in ((True, near + REACH_MORE), (False, near + REACH_MORE), (False, math.inf)):
            best = _spot(spots, C, R0, w, B, space, apart, clean, reach, _set(m.text))
            if best is not None:
                break
        if best is None:
            missed.append(m)
            continue
        _, right, Q, hard = best
        crossed += hard > 0
        prims, txt, P = _callout_at(C, R0, Q, right, m.text, space, m.head if isinstance(m, CalloutMark) else "arrow")
        space.add(prims[:2], "lead")
        for t in txt:
            space.add_text(text_box(t))
        S = (Q[0] + (SHOULDER if right else -SHOULDER), Q[1])
        shoulders.append((Q, S))
        leaders.append((P, Q, S, C))
        out += prims + txt
    return out, missed, crossed, leaders


def _spot(spots, C, R0, w, B, space, apart, clean: bool, reach: float, tall: tuple = (ASCENT, DESCENT)):
    """The cheapest of `spots` (the callout's `(cost, k, ring)`, sorted) costing under `reach`, for a callout from the
    circle of radius `R0` about `C`, its text `w` wide and `tall` (`_set`): `(cost, right, Q, hard)`, None when none is free; `clean`, none
    whose leader crosses anything hard (`_Space.crossings`)."""
    best = None
    for cost, k, R in spots:
        if (best is not None and cost >= best[0]) or cost > reach:
            break
        Q, side = _ring_point(R, k * STEP)
        base = Q[1] - TEXT * CAP_HEIGHT / 2
        P = _tip(C, R0, Q, space)
        # on the top and bottom the text may run either way; on a side, away from the view
        for right in ((True, False) if side in ("top", "bottom") else (side == "right",)):
            x0 = Q[0] + SHOULDER + 1.0 if right else Q[0] - SHOULDER - 1.0 - w
            box = (x0, base - tall[1] * TEXT, x0 + w, base + tall[0] * TEXT)
            c = cost + OVER_COST * _overhang(box, B)
            if best is not None and c >= best[0]:
                continue
            m_ = CALLOUT_ROOM
            if not space.free((box[0] - m_, box[1] - m_, box[2] + m_, box[3] + m_)):
                continue
            S = (Q[0] + (SHOULDER if right else -SHOULDER), Q[1])
            if not apart(Q, S) or seg_hits(P, Q, box, 0.2):  # its leader not through its own text either
                continue
            b = space.crossings(Q, S, stop=clean)
            a = space.crossings(P, Q, C, stop=clean) if b is not None and not (clean and b[0]) else None
            if a is None or b is None:  # through a text (or, `clean`, across something)
                continue
            hard, soft = a[0] + b[0], a[1] + b[1]
            if clean and hard:
                continue
            c += CROSS_COST * soft + HARD_COST * hard
            if best is None or c < best[0]:
                best = (c, right, Q, hard)
    return best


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


def _hole_tables(labels, ords, calls) -> list:
    """The hole table's `(header, rows)`s (the module docstring, step 2): the holes' `Hole | <x> | <y>` (and `Face`),
    then each callout's `Holes | Size`."""
    ids = sorted({m.text for m in labels}, key=_natural)
    vals: dict = {}
    head = {"bottom": "x", "left": "y"}
    for m in ords:
        for h in m.holes:
            vals.setdefault(h, {})[m.edge] = m.text
        if m.axis:
            head[m.edge] = m.axis
    face = {h: c.face for c in calls for h in c.holes}
    faces = len(set(face.values())) > 1 or any(c.far for c in calls)
    header = ["Hole", head["bottom"].upper(), head["left"].upper()] + (["Face"] if faces else [])
    rows = [[h, vals.get(h, {}).get("bottom", ""), vals.get(h, {}).get("left", "")] +
            ([face.get(h, "")] if faces else []) for h in ids]
    # a far-side callout's `from -Z (far side)` is the Face column's there
    sizes = [[_run(c.holes), c.text.removesuffix(f", {far_text(c.face)}") if c.far else c.text]
             for c in sorted(calls, key=lambda c: _natural(min(c.holes, key=_natural)))]
    return [(header, rows), (["Holes", "Size"], sizes)]


def _cut_tables(cuts) -> list:
    """The cut-outs' `(header, rows)`s (the module docstring, step 2): each one's reference point, then the size of all
    those alike."""
    cuts = sorted(cuts, key=lambda c: _natural(c.text))
    alike: dict = {}
    for c in cuts:
        alike.setdefault(c.size, []).append(c.text)
    axes = [ax.upper() for ax, _ in cuts[0].point]
    return [(["Cut-out", *axes], [[c.text, *(v for _, v in c.point)] for c in cuts]),
            (["Cut-outs", f"Size, from {', '.join(axes)}"], [[_run(ids), size] for size, ids in alike.items()])]


def _tables(tables, block_h: float) -> list:
    """The primitives of `tables` (`(header, rows)` each, those with no rows left out) side by side from (0, 0) down,
    each in blocks of at most `block_h` (at least `MIN_ROWS` rows)."""
    per = max(MIN_ROWS, int((block_h - ROW) // ROW))
    out, x = [], 0.0
    for header, rows in tables:
        for b in range(0, len(rows), per):
            got, w = _grid([list(header), *rows[b:b + per]], x, 0.0)
            out += got
            x += w + 4.0
    return out


def place_marks(box, marks, origin, s, lines=(), name: str = "", keep=(), table_on_cross: bool = False) -> MarkPlacement:
    """`marks` (`drawing.dimension.MARKS`) of a view whose box is `box` (model mm), its (0, 0) at `origin` on the
    sheet at `s`, placed (the module docstring). `lines`: the view's own primitives on the sheet (those of
    `OBSTACLE_KINDS` are what hole ids keep off); `keep`: other marks' primitives already on it (a section's cut line
    and letters), which every text keeps off; `name`: the view's, for the notes. `table_on_cross`: a view whose hole
    callouts' leaders could only cross something (`MarkPlacement.crossed`) locates its holes by a table instead."""
    got = _place(box, marks, origin, s, lines, name, keep, False)
    if table_on_cross and got.crossed and not got.table and any(isinstance(m, CalloutMark) and m.holes
                                                                for m in marks):
        return _place(box, marks, origin, s, lines, name, keep, True)
    return got


def _place(box, marks, origin, s, lines, name, keep, force_table) -> MarkPlacement:
    at = _at(origin, s)
    box = box or (0.0, 0.0, 0.0, 0.0)
    B = (*at((box[0], box[1])), *at((box[2], box[3])))
    ords = [m for m in marks if isinstance(m, OrdinateMark)]
    labels = holes = [m for m in marks if isinstance(m, LabelMark)]
    hole_calls = [m for m in marks if isinstance(m, CalloutMark) and m.holes]
    cut_outs = [m for m in marks if isinstance(m, CutOutMark)]
    cut_calls = [m for m in marks if isinstance(m, CalloutMark) and m.cuts]
    other_calls = [m for m in marks if isinstance(m, CalloutMark) and not (m.holes or m.cuts)] + \
        [m for m in marks if isinstance(m, DimMark) and m.kind == "diameter"]
    linears = [m for m in marks if isinstance(m, DimMark) and m.kind == "linear"]
    angles = [m for m in marks if isinstance(m, DimMark) and m.kind == "angle"]
    outcomes = {}
    notes = []

    def base_space():
        sp = _Space(B)
        for p in lines:
            if getattr(p, "kind", None) in OBSTACLE_KINDS:
                sp.add_line(p, "visible" if p.kind in ("visible", "outline") else "hidden")
        for m in (m for m in labels if m.r > 0):  # every hole's circle, whether or not the view's lines hold it
            sp.add_line(Arc(at(m.at), m.r * s, 0.0, 360.0, "visible"), "hole")
        for p in keep:  # its letters are kept clear by texts; a dimension's lines may cross them
            if isinstance(p, Text):
                sp.add_zone(text_box(p))
            else:
                sp.add_line(p, "keep")
        return sp

    located = {h for m in ords for h in m.holes}
    table = len(located) > DENSE or (force_table and bool(located))  # the holes in a table
    cut_table = len(cut_outs) > DENSE  # and the cut-outs
    while True:  # what its edges have no room for goes in a table: the holes first, then the cut-outs
        space = base_space()
        crowded_ords: list = []  # ordinates left out: too many values along an edge for any spacing (`_ordinates`)
        kept = [m for m in ords if m.others or not (m.holes or m.cuts) or (m.holes and not table) or
                (m.cuts and not cut_table)]
        whole = bool(located) and not table
        prims, fitted = _ordinates(kept, B, at, s, space, wide=not whole, dropped=crowded_ords)
        if whole and not fitted:
            table = True
        elif crowded_ords and cut_outs and not cut_table:
            cut_table = True
        else:
            break
    tabled = [m for m in ords if m not in kept] + [m for m in marks if isinstance(m, TableMark)] + \
        (cut_outs if cut_table else [])
    for calls, gone in ((hole_calls, table), (cut_calls, cut_table)):
        if gone:
            tabled += calls
        else:
            other_calls = calls + other_calls
    outcomes.update({m.ref: "table" for m in tabled if m.ref})
    if cut_table:
        labels = labels + [LabelMark(m.at, m.text) for m in cut_outs]
    shape = box_of([p for p in lines if getattr(p, "kind", None) in ("visible", "outline")])
    id_prims, dropped, crowded = _ids(labels, at, s, space, shape)
    prims += id_prims
    on = f" on {name}" if name else ""
    notes += [f"not placed: hole id {h}{on}" for h in dropped]
    notes += [f"crowded: the id of {h}{on} runs into another text or sits as near another hole as its own"
              for h in crowded]
    close = _close_holes(labels, s)
    notes += [f"crowded: holes {a} and {b}{on} are {g:.1f}mm apart on the sheet" for a, b, g in close]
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
    got, missed_c, crossed, leaders = _callouts(other_calls, B, at, s, space)
    prims += got
    for m in crowded_ords:
        notes.append(f"not placed: the ordinate {m.text}{f' on {name}' if name else ''} (its edge's values do not "
                     "fit at this scale)")
        if m.ref:
            outcomes[m.ref] = "not placed"
    for m in missed + missed_a + missed_c:
        notes.append(f"not placed: {m.expr if isinstance(m, DimMark) and m.expr else m.text}"
                     f"{f' on {name}' if name else ''}")
        if m.ref:
            outcomes[m.ref] = "not placed"
    for m in marks:
        if getattr(m, "ref", ()) and m.ref not in outcomes:
            outcomes[m.ref] = "drawn"
    clashes = _text_clashes(prims)  # none by construction; any left is reported, and counted as crowded
    notes += [f"texts overlap: {a!r} and {b!r}{on}" for a, b in clashes]
    tables = [(m.header, m.rows) for m in marks if isinstance(m, TableMark)]
    if cut_table:
        tables = _cut_tables(cut_outs) + tables
    if table:
        tables = _hole_tables(holes, ords, hole_calls) + tables
    rows = _tables(tables, max(B[3] - B[1], 120.0))
    return MarkPlacement(tuple(prims), tuple(notes), outcomes, len(dropped) + len(missed) + len(missed_a) +
                     len(missed_c) + len(crowded_ords), table, _extent(prims, B), tuple(rows), crossed, tuple(leaders),
                     len(crowded) + len(clashes) + len(close))


def _extent(prims, B) -> tuple:
    """The box of the view's box and `prims`, texts as set (`text_box`)."""
    boxes = [B] + [text_box(p) for p in prims if isinstance(p, Text)]
    lb = box_of([p for p in prims if not isinstance(p, Text)])
    if lb:
        boxes.append(lb)
    return (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
