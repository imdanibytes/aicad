"""What the sheet writers share (M9 spec §5): a `Sheet` flattened into a `scene`, its layers in order, each a list of
strokes, fills and text runs in sheet mm, so the SVG, PDF and PNG writers only print it and draw it the same way.
Pure.

- **Layers** (`model.LAYERS`): `visible` (the `visible` and `outline` kinds), `hidden`, `centre` (and the `cut` kind, a
  chain line too), `thread`, `thin`, `hatch` (a `Hatch` as its lines, `drawing.hatch`), `dims` (the `dim` kind, and
  a `Text` on that layer), `text` (a `Text`'s own layer) and `frame` (everything of `Sheet.frame`, whatever its kind).
- **Line widths** (ISO 128-20, the 0.7 group): wide 0.5mm (`visible`, `outline`, `cut`), narrow 0.25mm.
- **Dash patterns** (ISO 128-20 §4's line elements, in multiples of the line width d): `hidden` (type 02) dashes
  12d with gaps 3d; `centre` and `cut` (type 04) long dashes 24d, gaps 3d and dots 0.5d. `dash(points, pattern)`
  cuts a polyline into its dashes for a writer that has no dashes of its own (the PNG).
- **The cut line** (ISO 128-40's cutting plane): a narrow chain, wide for `CUT_END` mm at each end (the part of it
  past the view, `sheet.CUT_PAST`), so it never hides the edges it crosses.
- **Text** (`Glyphs`): a `Text` split by `drawing.text.runs` into its WinAnsi runs and its symbols, each placed by
  Helvetica's AFM widths (`drawing.text.width`) from the anchor, so a text takes the same room in every writer; a
  symbol is drawn at the text's capital height (`CAP_HEIGHT` of its size), turned with the text.
- **Symbols** (Decision 3): `drawing.symbols`' paths as strokes `SYMBOL_STROKE` of their height h wide (ISO 3098's
  d = h/10), their fills filled, their centre lines a chain scaled to h.
- **Order:** each layer's primitives in `model.canonical` order whatever the sheet's order (Principle 3); `num`
  prints every number, to 0.001mm."""
import math
from dataclasses import dataclass
from itertools import pairwise

from aicad.drawing import hatch, symbols
from aicad.drawing import text as metrics
from aicad.drawing.model import (
    LAYERS,
    WIDE,
    Arc,
    Hatch,
    Poly,
    Seg,
    Symbol,
    Text,
    canonical,
)

_LAYER_OF = {"visible": "visible", "outline": "visible", "hidden": "hidden", "centre": "centre", "cut": "centre",
             "thread": "thread", "thin": "thin", "dim": "dims"}
WIDTH_WIDE, WIDTH_NARROW = 0.5, 0.25  # mm, ISO 128-20's 0.7 group
PATTERNS = {"hidden": (12.0, 3.0), "centre": (24.0, 3.0, 0.5, 3.0), "cut": (24.0, 3.0, 0.5, 3.0)}  # x line width
CUT_END = 5.0  # mm of a cut line drawn wide at each end
SYMBOL_STROKE = 0.1  # of h
SYMBOL_CHAIN = (1.2, 0.2, 0.1, 0.2)  # a symbol's centre line, of h


def num(x: float) -> str:
    """`x` to 0.001, with no trailing zeros and no `-0`: the one formatter of every number a writer prints."""
    s = f"{round(float(x), 3):.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def width_of(kind: str) -> float:
    return WIDTH_WIDE if kind in WIDE else WIDTH_NARROW


def pattern_of(kind: str, width: float) -> tuple | None:
    """The kind's dash pattern in mm (on, off, on, off ...) at line width `width`, None for a continuous line."""
    p = PATTERNS.get(kind)
    return None if p is None else tuple(round(v * width, 6) for v in p)


def dashes(pattern, width: float) -> tuple:
    """`pattern` as drawn with butt caps at line width `width`: each dash (a dot too) at least `width` long."""
    return tuple(max(v, width) if i % 2 == 0 else v for i, v in enumerate(pattern))


@dataclass(frozen=True)
class Stroke:
    """A line to stroke: `path` (a `Seg`, `Arc` or `Poly` in sheet mm), `width` mm and `dash` (mm, or None)."""

    path: object
    width: float
    dash: tuple | None = None


@dataclass(frozen=True)
class Fill:
    """A closed polygon filled black (a symbol's arrowhead)."""

    points: tuple


@dataclass(frozen=True)
class Glyphs:
    """A run of text with no symbol in it, its baseline's start at `at`, `size` mm (the em), turned `angle` deg, and
    its `width` by Helvetica's widths."""

    at: tuple
    text: str
    size: float
    angle: float
    width: float


def _turn(origin, angle):
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))

    def f(q):
        return (origin[0] + q[0] * c - q[1] * s, origin[1] + q[0] * s + q[1] * c)
    return f


def symbol_items(sym, turn=None) -> list:
    """A placed `drawing.symbols.SymbolPaths`'s strokes and fills, its points mapped by `turn` (a rotation) when given."""
    h = sym.height / symbols.SYMBOLS[sym.name].height
    t = turn or (lambda q: q)
    w = round(h * SYMBOL_STROKE, 6)
    out = [Stroke(Poly(tuple(t(q) for q in path), "thin"), w) for path in sym.lines]
    for cx, cy, r in sym.circles:
        c = t((cx, cy))
        out.append(Stroke(Arc(c, r, 0.0, 360.0, "thin"), w))
    out += [Fill(tuple(t(q) for q in path)) for path in sym.fills]
    chain = tuple(round(v * h, 6) for v in SYMBOL_CHAIN)
    out += [Stroke(Poly(tuple(t(q) for q in path), "thin"), round(w / 2, 6), chain) for path in sym.centre]
    return out


def text_items(t: Text) -> list:
    """A `Text`'s runs (`Glyphs`) and symbols, laid out by Helvetica's widths from its anchor and turned about it."""
    pieces = metrics.runs(t.text)
    total = metrics.width(t.text, t.height)
    x = {"start": 0.0, "middle": -total / 2, "end": -total}[t.anchor]
    turn = _turn(t.at, t.angle)
    h = t.height * metrics.CAP_HEIGHT
    out, uprights = [], []
    for kind, value in pieces:
        if kind == "text":
            w = metrics.width(value, t.height)
            out.append(Glyphs(turn((x, 0.0)), value, t.height, t.angle, w))
            x += w
        else:
            sym = symbols.symbol(value, h, x, 0.0)
            if value == "upright":
                uprights.append(x + sym.width / 2)
            else:
                out += symbol_items(sym, turn)
            x += symbols.advance(next(c for c, n in symbols.SYMBOL_CHARS.items() if n == value)) * h
    if uprights:  # a tolerance frame or a datum's box: its uprights, and the two rules from first to last
        low, high = (y * h for y in symbols.FRAMED)
        lines = [((x, low), (x, high)) for x in uprights] + [((uprights[0], y), (uprights[-1], y)) for y in (low, high)]
        out += [Stroke(Poly((turn(a), turn(b)), "thin"), round(h * SYMBOL_STROKE, 6)) for a, b in lines]
    return out


def items_of(p) -> list:
    """One primitive's strokes, fills and text runs."""
    if isinstance(p, (Seg, Arc, Poly)) and p.kind == "cut":
        pts = polyline(p, 0.1)
        ends = [Stroke(Poly(tuple(e), "cut"), WIDTH_WIDE) for e in (_run(pts, CUT_END), _run(pts[::-1], CUT_END))]
        return [Stroke(p, WIDTH_NARROW, pattern_of("cut", WIDTH_NARROW)), *ends]
    if isinstance(p, (Seg, Arc, Poly)):
        w = width_of(p.kind)
        return [Stroke(p, w, pattern_of(p.kind, w))]
    if isinstance(p, Hatch):
        return [Stroke(s, WIDTH_NARROW) for s in hatch.lines(p)]
    if isinstance(p, Symbol):
        return symbol_items(symbols.symbol(p.name, p.size, *p.at))
    if isinstance(p, Text):
        return text_items(p)
    raise TypeError(f"not a drawing primitive: {p!r}")  # builtin-ok: a writer's misuse


def layer_of(p, in_frame: bool = False) -> str:
    if in_frame:
        return "frame"
    if isinstance(p, Hatch):
        return "hatch"
    if isinstance(p, Text):
        return p.layer if p.layer in LAYERS else "text"
    if isinstance(p, Symbol):
        return "text"
    return _LAYER_OF[p.kind]


def scene(sheet) -> list[tuple[str, list]]:
    """`[(layer, items)]` in `LAYERS` order, the empty layers left out: each layer's primitives canonical, in order,
    then flattened (`items_of`)."""
    by = {name: [] for name in LAYERS}
    for v in sheet.views:
        for p in v.prims:
            by[layer_of(p)].append(p)
    for p in sheet.frame:
        by["frame"].append(p)
    return [(name, [it for p in canonical(prims) for it in items_of(p)]) for name, prims in by.items() if prims]


def polyline(path, step: float) -> list:
    """A line primitive as points, an arc in chords of at most `step` mm (at least 8 a full circle)."""
    if isinstance(path, Seg):
        return [path.a, path.b]
    if isinstance(path, Poly):
        return list(path.points)
    sweep = path.a1 - path.a0
    n = max(2 if sweep < 360 else 8, math.ceil(math.radians(sweep) * path.r / max(step, 1e-9)))
    return [path.point(path.a0 + sweep * k / n) for k in range(n + 1)]


def _run(points, length: float) -> list:
    """The first `length` mm of the polyline `points` (all of it when shorter)."""
    out = [points[0]]
    for a, b in pairwise(points):
        d = math.dist(a, b)
        if d >= length:
            t = length / d if d else 0.0
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
            return out
        out.append(b)
        length -= d
    return out


def dash(points, pattern) -> list:
    """The polyline `points` cut into its dashes (lists of points) by `pattern` (mm: on, off, ...), the pattern
    running on along the whole line from its start."""
    out, cur = [], None
    i, left = 0, pattern[0]
    for a, b in pairwise(points):
        seg = math.dist(a, b)
        t = 0.0
        while seg - t > 1e-12:
            step = min(left, seg - t)
            q0 = (a[0] + (b[0] - a[0]) * t / seg, a[1] + (b[1] - a[1]) * t / seg)
            t += step
            q1 = (a[0] + (b[0] - a[0]) * t / seg, a[1] + (b[1] - a[1]) * t / seg)
            if i % 2 == 0:
                if cur is None:
                    cur = [q0]
                cur.append(q1)
            left -= step
            if left <= 1e-12:
                if cur is not None:
                    out.append(cur)
                    cur = None
                i = (i + 1) % len(pattern)
                left = pattern[i]
    if cur is not None:
        out.append(cur)
    return out
