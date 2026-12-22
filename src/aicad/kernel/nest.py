"""Nesting flat parts on stock sheets (spec 2026-10-28 §5): true shapes (shapely), each turned in quarter turns,
placed bottom-left over candidate points read off the placed parts' boxes, the largest first, `gap` apart and from
the sheet's edge. Neutral: it nests any 2D outline, so a sheet part's flat and a routed part's profile share it.

`nest(items, sheet, gap)` takes `NestItem`s (an id, a shapely polygon at any place, and optionally the drawing
primitives that draw it) and returns the `NestSheet`s used, each holding its `NestPlaced` parts; an item larger than the
sheet either way round is left in `unplaced`. `nest_view` draws one sheet as a drawing view, for the DXF writer."""
from dataclasses import dataclass, field

from shapely import affinity
from shapely.strtree import STRtree

from aicad.errors import AicadError

TURNS = (0, 90, 180, 270)
EPS = 1e-6


@dataclass
class NestItem:
    """One part to nest: its `id` (what the sheet's text names it by), its outline `polygon` (holes as interiors),
    and the `prims` (`aicad.drawing.model` lines in the polygon's coordinates) that draw it, if any."""

    id: str
    polygon: object
    prims: list = field(default_factory=list)


@dataclass
class NestPlaced:
    """An item on a sheet: turned `turn` degrees counter-clockwise about the origin, then moved by `shift`; `polygon`
    where it now lies."""

    item: NestItem
    turn: int
    shift: tuple
    polygon: object

    def place(self, q: tuple) -> tuple:
        """The point `q` of the item's own coordinates where it lies on the sheet."""
        x, y = _turned(q, self.turn)
        return (x + self.shift[0], y + self.shift[1])


@dataclass
class NestSheet:
    """One stock sheet, `size` (width along x, height along y), and the parts placed on it."""

    size: tuple
    placed: list = field(default_factory=list)

    @property
    def utilisation(self) -> float:
        """The share of the sheet's area its parts' material covers."""
        return sum(p.polygon.area for p in self.placed) / (self.size[0] * self.size[1])


@dataclass
class Nest:
    sheets: list
    unplaced: list
    gap: float


def _turned(q, turn: int) -> tuple:
    x, y = q
    return {0: (x, y), 90: (-y, x), 180: (-x, -y), 270: (y, -x)}[turn]


def nest(items, sheet: tuple, gap: float) -> Nest:
    """Every item on as few sheets of `sheet` (width, height) as the bottom-left rule fills, the largest first."""
    if gap < 0:
        raise AicadError(f"nested parts cannot stand {gap:g}mm apart: give a gap of 0 or more", code="bad-feature-args")
    w, h = sheet
    order = sorted(items, key=lambda it: (-it.polygon.area, it.id))
    sheets: list[NestSheet] = []
    unplaced = []
    for item in order:
        for s in sheets:
            got = _place(item, s, gap)
            if got is not None:
                s.placed.append(got)
                break
        else:
            s = NestSheet((w, h))
            got = _place(item, s, gap)
            if got is None:
                unplaced.append(item)
                continue
            s.placed.append(got)
            sheets.append(s)
    return Nest(sheets, unplaced, gap)


def _place(item: NestItem, sheet: NestSheet, gap: float) -> NestPlaced | None:
    """The lowest, then leftmost, place on `sheet` for `item` over its four turns, or None."""
    w, h = sheet.size
    tree = STRtree([p.polygon for p in sheet.placed]) if sheet.placed else None
    xs = sorted({gap} | {p.polygon.bounds[2] + gap for p in sheet.placed})
    ys = sorted({gap} | {p.polygon.bounds[3] + gap for p in sheet.placed})
    best = None
    for turn in TURNS:
        shape = affinity.rotate(item.polygon, turn, origin=(0, 0)) if turn else item.polygon
        x0, y0, x1, y1 = shape.bounds
        bw, bh = x1 - x0, y1 - y0
        if bw > w - 2 * gap + EPS or bh > h - 2 * gap + EPS:
            continue
        for y in ys:
            if y + bh > h - gap + EPS or (best is not None and y > best[0] + EPS):
                break
            for x in xs:
                if x + bw > w - gap + EPS:
                    break
                if best is not None and (y > best[0] + EPS or (y > best[0] - EPS and x > best[1] - EPS)):
                    break
                moved = affinity.translate(shape, x - x0, y - y0)
                if tree is not None and _hits(moved, tree, gap):
                    continue
                best = (y, x, turn, (x - x0, y - y0), moved)
                break
    if best is None:
        return None
    return NestPlaced(item, best[2], best[3], best[4])


def _hits(shape, tree, gap: float) -> bool:
    """Whether `shape` comes nearer than `gap` to a placed part (`tree`), or lies over one, whatever the gap: read off
    `shape` drawn in by `EPS`, so parts that only touch at a gap of 0 are clear of each other."""
    return len(tree.query(shape.buffer(-EPS), predicate="dwithin", distance=max(gap - EPS, 0.0))) > 0


def nest_view(sheet: NestSheet, name: str):
    """`sheet` as one drawing view: each part's lines (its prims, else its outline) on `VISIBLE`, the sheet's edge on
    `THIN`, each part's id at its middle on `TEXT`."""
    from aicad.drawing.model import Arc, Poly, Seg, Text, View2D

    w, h = sheet.size
    prims = [Poly(((0, 0), (w, 0), (w, h), (0, h), (0, 0)), "thin")]
    for p in sheet.placed:
        lines = p.item.prims or _outline_prims(p.item.polygon)
        for e in lines:
            if isinstance(e, Seg):
                prims.append(Seg(p.place(e.a), p.place(e.b), e.kind))
            elif isinstance(e, Poly):
                prims.append(Poly(tuple(p.place(q) for q in e.points), e.kind))
            elif isinstance(e, Arc):
                a0, a1 = e.a0 + p.turn, e.a1 + p.turn
                if e.full:
                    a0, a1 = 0.0, 360.0
                elif a0 >= 360:
                    a0, a1 = a0 - 360, a1 - 360
                prims.append(Arc(p.place(e.c), e.r, a0, a1, e.kind))
        c = p.polygon.representative_point() if not p.polygon.centroid.within(p.polygon) else p.polygon.centroid
        prims.append(Text((round(c.x, 3), round(c.y, 3)), p.item.id, 3.5, "middle"))
    return View2D.of(name, prims, label=f"nest {name}, {w:g} x {h:g}mm")


def _outline_prims(polygon) -> list:
    from aicad.drawing.model import Poly

    polys = getattr(polygon, "geoms", [polygon])
    out = []
    for g in polys:
        for ring in (g.exterior, *g.interiors):
            out.append(Poly(tuple((round(x, 6), round(y, 6)) for x, y in ring.coords)))
    return out
