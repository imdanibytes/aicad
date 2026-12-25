"""The drawing model (M9 spec §1, Principle 2): plain 2D primitives in millimetres, which the kernel builds and the
SVG, PDF, PNG and DXF writers only print. Pure: no OCP, no kernel.

- Line primitives: `Seg`, `Arc` (a full circle is 0..360), `Poly`, each of a line `kind` (`KINDS`, ISO 128-2's
  types: `visible`, `hidden`, `centre`, `thread`, `outline`, `cut`, and `thin`: continuous narrow, for what is no
  edge of the part: a detail's circle, the viewing arrows, hatch lines, the title block's cells; and `dim`: continuous
  narrow on the writers' `dims` layer, a dimension's extension and dimension lines and arrowheads).
- `Text`, `Hatch` (ISO 128-50: loops, angle, pitch) and `Symbol` (a drawing symbol drawn as paths, spec §5).
- `canon` puts a primitive in its one canonical form (rounded, endpoints ordered, arcs counter-clockwise from
  [0, 360); None for an arc of no sweep), `sort_key` orders primitives so HLR's own order never reaches the bytes
  (Principle 3), `canonical` does both (keys that tie at 1e-4mm ordered at full precision) and drops duplicates.
- `View2D`: one view's primitives, its box, label and whether its lines are approximate (polygonal HLR).
- Geometry the views, sections and details share: `box_of`, `distance` (a point to a primitive), `samples`,
  `moved`.
- `PlacedView` (a view on the sheet, in sheet mm) and `Sheet` (one drawing sheet: its views, its frame and title block,
  its notes), which `aicad.drawing.sheet` lays out and the writers print."""
import math
from dataclasses import dataclass, fields, replace

KINDS = ("visible", "outline", "hidden", "centre", "thread", "cut", "thin", "dim")
LAYERS = ("visible", "hidden", "centre", "thread", "thin", "hatch", "dims", "text", "frame")  # the writers' <g>s
WIDE = ("visible", "outline", "cut")  # ISO 128-20: the wide lines; the rest are narrow
ANCHORS = ("start", "middle", "end")  # a text's `at` is its baseline's start, middle or end
PLACES = 6  # coordinates are kept to 1e-6mm
KEY_PLACES = 4  # and keyed to 1e-4mm


def _r(x: float) -> float:
    return round(float(x), PLACES) + 0.0


def _pt(p) -> tuple:
    return (_r(p[0]), _r(p[1]))


def _kind(kind: str) -> str:
    if kind not in KINDS:
        raise ValueError(  # builtin-ok: the kernel's own misuse, never a model's
            f"a line kind is one of {', '.join(KINDS)}, got {kind!r}")
    return kind


@dataclass(frozen=True)
class Seg:
    """A straight line from `a` to `b` (x, y mm)."""

    a: tuple
    b: tuple
    kind: str = "visible"

    def __post_init__(self):
        _kind(self.kind)


@dataclass(frozen=True)
class Arc:
    """A circular arc about `c` of radius `r`, from `a0` to `a1` degrees counter-clockwise; 0..360 a full circle."""

    c: tuple
    r: float
    a0: float
    a1: float
    kind: str = "visible"

    def __post_init__(self):
        _kind(self.kind)

    @property
    def full(self) -> bool:
        return self.a1 - self.a0 >= 360 - 1e-9

    def point(self, deg: float) -> tuple:
        t = math.radians(deg)
        return (self.c[0] + self.r * math.cos(t), self.c[1] + self.r * math.sin(t))


@dataclass(frozen=True)
class Poly:
    """An open or closed (last point equal to the first) polyline through `points`."""

    points: tuple
    kind: str = "visible"

    def __post_init__(self):
        _kind(self.kind)


@dataclass(frozen=True)
class Text:
    """A line of text, its baseline's `anchor` at `at`, `height` mm (3.5 or 2.5, ISO 128-20), turned `angle` deg."""

    at: tuple
    text: str
    height: float = 3.5
    anchor: str = "start"
    angle: float = 0.0
    layer: str = "text"


@dataclass(frozen=True)
class Hatch:
    """Section hatching (ISO 128-50): `loops` (the outer first, then the holes, each a tuple of points), lines at
    `angle` deg, `pitch` mm apart."""

    loops: tuple
    angle: float = 45.0
    pitch: float = 3.0


@dataclass(frozen=True)
class Symbol:
    """A drawing symbol (`counterbore`, `countersink`, `depth`, `diameter`, a projection symbol), drawn as paths by
    the writers, `size` mm high at `at`."""

    name: str
    at: tuple
    size: float = 3.5


LINES = (Seg, Arc, Poly)
_ORDER = {Seg: 0, Arc: 1, Poly: 2, Hatch: 3, Symbol: 4, Text: 5}


def _norm_deg(a: float) -> float:
    a = math.fmod(a, 360.0)
    return a + 360.0 if a < 0 else a


def canon(p):
    """`p` in its canonical form: coordinates rounded to 1e-6mm, a segment's endpoints and a polyline's direction in
    ascending order, an arc's start in [0, 360) and its end after it (a full circle 0..360); None for an arc whose
    sweep rounds to nothing (no line, never a full circle)."""
    if isinstance(p, Seg):
        a, b = _pt(p.a), _pt(p.b)
        return Seg(*sorted((a, b)), p.kind)
    if isinstance(p, Arc):
        sweep = p.a1 - p.a0
        if abs(sweep) < 10 ** -PLACES:
            return None
        if sweep >= 360 - 1e-9:
            a0, a1 = 0.0, 360.0
        else:
            a0 = _r(_norm_deg(p.a0))
            a0 = 0.0 if a0 >= 360 else a0
            a1 = _r(a0 + _norm_deg(sweep) if _norm_deg(sweep) > 0 else a0 + 360.0)
            if a1 <= a0:
                return None
        return Arc(_pt(p.c), _r(p.r), a0, a1, p.kind)
    if isinstance(p, Poly):
        pts = tuple(_pt(q) for q in p.points)
        return Poly(min(pts, pts[::-1]), p.kind)
    if isinstance(p, Text):
        return replace(p, at=_pt(p.at), height=_r(p.height), angle=_r(p.angle))
    if isinstance(p, Hatch):
        return Hatch(tuple(tuple(_pt(q) for q in loop) for loop in p.loops), _r(p.angle), _r(p.pitch))
    if isinstance(p, Symbol):
        return replace(p, at=_pt(p.at), size=_r(p.size))
    raise TypeError(f"not a drawing primitive: {p!r}")  # builtin-ok: a writer's misuse


def _k(x: float) -> float:
    return round(x, KEY_PLACES) + 0.0


def sort_key(p) -> tuple:
    """The canonical order: by type, then kind (or layer), then rounded coordinates, then the rest."""
    kind = getattr(p, "kind", None) or getattr(p, "layer", "") or ""
    if isinstance(p, Seg):
        geo = (_k(p.a[0]), _k(p.a[1]), _k(p.b[0]), _k(p.b[1]))
    elif isinstance(p, Arc):
        geo = (_k(p.c[0]), _k(p.c[1]), _k(p.r), _k(p.a0), _k(p.a1))
    elif isinstance(p, Poly):
        geo = tuple(_k(c) for q in p.points for c in q)
    elif isinstance(p, Hatch):
        geo = (_k(p.angle), _k(p.pitch)) + tuple(_k(c) for loop in p.loops for q in loop for c in q)
    elif isinstance(p, Symbol):
        geo = (p.name, _k(p.at[0]), _k(p.at[1]), _k(p.size))
    else:
        geo = (_k(p.at[0]), _k(p.at[1]), p.text, _k(p.height), p.anchor, _k(p.angle))
    return (_ORDER[type(p)], kind, geo)


def canonical(prims) -> tuple:
    """`prims` canonical, duplicates and arcs of no sweep dropped, sorted by `sort_key` and, where two keys tie at
    1e-4mm, by their fields in full precision: the input's order never reaches the output."""
    seen = {}
    for p in prims:
        c = canon(p)
        if c is not None:
            seen.setdefault((sort_key(c), tuple(getattr(c, f.name) for f in fields(c))), c)
    return tuple(seen[k] for k in sorted(seen))


def box_of(prims) -> tuple | None:
    """`(xmin, ymin, xmax, ymax)` of the line primitives and hatches (an arc's own extremes included), None if none."""
    xs, ys = [], []
    for p in prims:
        for q in _extent_points(p):
            xs.append(q[0])
            ys.append(q[1])
    if not xs:
        return None
    return (_r(min(xs)), _r(min(ys)), _r(max(xs)), _r(max(ys)))


def _extent_points(p) -> list:
    if isinstance(p, Seg):
        return [p.a, p.b]
    if isinstance(p, Poly):
        return list(p.points)
    if isinstance(p, Arc):
        out = [p.point(p.a0), p.point(p.a1)]
        for k in range(-4, 9):  # the axis extremes the sweep passes
            if p.a0 <= 90 * k <= p.a1:
                out.append(p.point(90 * k))
        return out
    if isinstance(p, Hatch):
        return [q for loop in p.loops for q in loop]
    return []


def _to_seg(p, a, b) -> float:
    ax, ay = a
    dx, dy = b[0] - ax, b[1] - ay
    n = dx * dx + dy * dy
    t = 0.0 if n == 0 else max(0.0, min(1.0, ((p[0] - ax) * dx + (p[1] - ay) * dy) / n))
    return math.hypot(p[0] - ax - t * dx, p[1] - ay - t * dy)


def _on_sweep(arc: Arc, deg: float) -> bool:
    if arc.full:
        return True
    d = _norm_deg(deg - arc.a0)
    return d <= arc.a1 - arc.a0 + 1e-9


def distance(point, p) -> float:
    """The distance (mm) from `point` to the line primitive `p`."""
    if isinstance(p, Seg):
        return _to_seg(point, p.a, p.b)
    if isinstance(p, Poly):
        return min(_to_seg(point, a, b) for a, b in zip(p.points, p.points[1:])) if len(p.points) > 1 else \
            math.dist(point, p.points[0])
    if isinstance(p, Arc):
        dx, dy = point[0] - p.c[0], point[1] - p.c[1]
        if _on_sweep(p, math.degrees(math.atan2(dy, dx))):
            return abs(math.hypot(dx, dy) - p.r)
        return min(math.dist(point, p.point(p.a0)), math.dist(point, p.point(p.a1)))
    raise TypeError(f"not a line primitive: {p!r}")  # builtin-ok: a writer's misuse


def samples(p, n: int = 9) -> list:
    """`n` points along the line primitive `p`, its ends included (a polyline's every vertex as well)."""
    if isinstance(p, Seg):
        return [(p.a[0] + (p.b[0] - p.a[0]) * k / (n - 1), p.a[1] + (p.b[1] - p.a[1]) * k / (n - 1))
                for k in range(n)]
    if isinstance(p, Arc):
        return [p.point(p.a0 + (p.a1 - p.a0) * k / (n - 1)) for k in range(n)]
    if isinstance(p, Poly):
        out = list(p.points)
        for a, b in zip(p.points, p.points[1:]):
            out.append(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2))
        return out
    raise TypeError(f"not a line primitive: {p!r}")  # builtin-ok: a writer's misuse


def moved(p, dx: float = 0.0, dy: float = 0.0, scale: float = 1.0):
    """`p` scaled by `scale` (over 0) about the origin, then shifted by (dx, dy)."""
    if not scale > 0:
        raise ValueError(  # builtin-ok: the kernel's own misuse (a negative scale would turn arcs and texts round)
            f"moved() scales by a factor over 0, got {scale!r}")
    def m(q):
        return (q[0] * scale + dx, q[1] * scale + dy)

    if isinstance(p, Seg):
        return Seg(m(p.a), m(p.b), p.kind)
    if isinstance(p, Arc):
        return Arc(m(p.c), p.r * scale, p.a0, p.a1, p.kind)
    if isinstance(p, Poly):
        return Poly(tuple(m(q) for q in p.points), p.kind)
    if isinstance(p, Hatch):
        return Hatch(tuple(tuple(m(q) for q in loop) for loop in p.loops), p.angle, p.pitch * scale)
    if isinstance(p, Symbol):
        return replace(p, at=m(p.at), size=p.size * scale)
    return replace(p, at=m(p.at))


@dataclass(frozen=True)
class View2D:
    """One view: `name` (`front`, `top`, ...), its primitives in canonical order (model mm, the projected shop origin
    at (0, 0)), their `box` (`(xmin, ymin, xmax, ymax)`, None when empty), its `label`, and `approximate` when its
    lines came from polygonal HLR (Principle 5: the label then says so)."""

    name: str
    prims: tuple
    box: tuple | None
    label: str = ""
    approximate: bool = False

    @classmethod
    def of(cls, name: str, prims, label: str = "", approximate: bool = False) -> "View2D":
        """A view of `prims`, made canonical (`canonical`) and boxed."""
        prims = canonical(prims)
        return cls(name, prims, box_of(prims), label, approximate)

    def with_prims(self, more) -> "View2D":
        """This view with `more` primitives added (annotations), re-sorted and re-boxed."""
        return View2D.of(self.name, self.prims + tuple(more), self.label, self.approximate)

    def of_kind(self, *kinds) -> list:
        return [p for p in self.prims if getattr(p, "kind", None) in kinds]


@dataclass(frozen=True)
class PlacedView:
    """A view on the sheet: its `key` (a view name, a section's or a detail's label), its `label` as printed, the
    sheet point its own (0, 0) went to (`origin`), its `scale` (sheet mm per model mm), and its primitives moved
    there (`prims`, sheet mm, canonical, its marks and label included) and their `box`."""

    key: str
    label: str
    origin: tuple
    scale: float
    prims: tuple
    box: tuple | None


class Unsized(str):
    """A note of something the drawing leaves the shop without (a cut's shape, a hole no view sees end on), said on the
    sheet itself too (`sheet.noted`); `view` where it is seen."""

    view: str | None = None

    def __new__(cls, note: str, view: str | None = None):
        got = super().__new__(cls, note)
        got.view = view
        return got


@dataclass(frozen=True)
class Sheet:
    """One drawing sheet, in sheet mm with (0, 0) at its lower left: its `size` (`A3`), `width` and `height` (as
    turned: an A4 portrait is 210 wide), its `scale` (`1:2`), its `views` (`PlacedView`, in layout order), its `frame`
    (the border, centring marks and title block: the writers' `frame` layer), its `number` of `of` sheets, and its
    `notes` (what a reader should know that the views do not show: a view left out, a mark not placed), and its
    declared `dims` (M9b: `kernel.drawing_dims`' records, plain dicts, in declaration order) and its `auto` ones
    (spec §8: `kernel.drawing_auto`'s records: overall sizes, ordinates, callouts, pockets, edges), each with its
    `placed` (spec §9, `drawing.place`): `drawn`, `table` (a hole located by, or a callout printed in, a hole table:
    a view of its own keyed `<view> holes`) or `not placed` (listed in the notes); and its `findings` (spec §10's
    `undimensioned-feature` infos, `drawing.lint`: `Diagnostic`s, which no writer draws)."""

    size: str
    width: float
    height: float
    scale: str
    views: tuple
    frame: tuple
    number: int = 1
    of: int = 1
    notes: tuple = ()
    dims: tuple = ()
    auto: tuple = ()
    findings: tuple = ()

    @property
    def prims(self) -> tuple:
        """Every primitive on the sheet: the views' then the frame's."""
        return tuple(p for v in self.views for p in v.prims) + tuple(self.frame)

    def view(self, key: str) -> PlacedView:
        return next(v for v in self.views if v.key == key)
