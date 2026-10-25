"""The sheet (M9 spec §2, §4): sizes, the scale, the views laid out in projection, the marks sections and details
put on their parent views, the frame and the title block. Sheet mm, (0, 0) at the sheet's lower left, y up. Pure.

- `SHEETS`: ISO 5457's A4, A3 and A2, landscape (A4 may turn portrait), a 20mm filing margin on the left and 10mm
  elsewhere (`frame_box`); the drawing area is the frame less `PAD` inside it and the title block's height
  (`drawing_area`).
- `SCALES`: ISO 5455's list, largest first, as `(a, b)` for `a:b`; `parse_scale` reads `"1:2"`, `(1, 2)` or 0.5.
- `choose(size_at, sheet=, scale=, largest=)`: the spec §4 rule. `size_at(scale)` gives the laid-out views' size at
  a scale (it is not linear: gaps, bands and labels are sheet mm). The steps (`ladder`): 5:1, then 2:1, on A4 for a
  part whose largest size is under 50mm (`ENLARGE_UNDER`); else 1:1 on the smaller of A4 and A3 that fits; else 1:2
  there; else 1:5 on the smallest sheet; else A2 at what fits. `sheet=` keeps the steps' scales on that sheet alone;
  a forced scale goes on the first sheet that holds it, and is refused (`bad-drawing-args`) naming the sheet that
  would.
- `Item` and `layout(items, projection, scale)`: the projection grid (spec §2, ISO 5456-2). `front` at (0, 0); a
  view seen from the right, left, above or below a view sits on the far side of it in first angle and on the near
  side in third (`neighbour`). Views in one column share their x origin and views in one row their y, so they stay
  aligned; columns and rows are spaced by their views' bands (`Item.band`, M9b's dimensions) plus `GAP`. A slot not
  joined to `front`'s through taken slots (`in_projection`) counts as none. Views with no slot (the iso, details,
  sections out of projection, a `back` with no side view) go in the free space, each where the laid-out box stays the
  most sheet-shaped, upper right first; the iso always level with the top (spec §2: the upper-right free space).
- `CutMark` and `DetailMark` (spec §3): a section's cut line (the `cut` kind across the view, `CUT_PAST` past it,
  with viewing arrows and the letter at each end) and a detail's thin circle and letter, drawn at sheet sizes on the
  parent; `Item.marks`, which also take a declared dimension (`drawing.dimension.DimMark`, M9b) and the automatic
  ordinates, callouts and hole ids (`drawing.dimension.MARKS`).
- `title_block(fields, ...)` (ISO 7200's fields, 180mm wide, bottom right, with the projection symbol), `frame`
  (the border and ISO 5457's centring marks) and `compose`, which puts it all on a `Sheet`."""
import math
from dataclasses import dataclass, replace

from aicad.drawing import text as text_metrics
from aicad.drawing.decl import refused
from aicad.drawing.dimension import MARKS, dim_prims
from aicad.drawing.model import (
    Arc,
    Hatch,
    Placed,
    Poly,
    Seg,
    Sheet,
    Symbol,
    Text,
    View2D,
    box_of,
    canonical,
    moved,
)

SHEETS = {"A4": (297.0, 210.0), "A3": (420.0, 297.0), "A2": (594.0, 420.0)}  # ISO 5457, landscape
ORDER = ("A4", "A3", "A2")
MARGIN_LEFT = 20.0  # the filing margin (ISO 5457)
MARGIN = 10.0
CENTRING = 5.0  # a centring mark runs this far inside the frame
PAD = 5.0  # mm kept clear inside the frame and above the title block
SCALES = ((50, 1), (20, 1), (10, 1), (5, 1), (2, 1), (1, 1), (1, 2), (1, 5), (1, 10), (1, 20), (1, 50))  # ISO 5455
ENLARGE = ((5, 1), (2, 1))  # the enlargements a small part gets on A4 (spec §4)
ENLARGE_UNDER = 50.0  # mm: a part whose largest size is under this is enlarged where it fits
GAP = 10.0  # mm between views (spec §2), past their bands
BAND = 0.0  # mm a view keeps clear round it for its dimensions (M9b sets it)
TEXT, SMALL = 3.5, 2.5  # ISO 128-20's text heights, mm
LABEL_GAP = 3.0  # a label's baseline above its view
ARROW, HEAD = 7.0, 2.5  # a viewing arrow's length and head
CUT_PAST = 5.0  # a cut line runs this far past its view
TITLE_W, ROW = 180.0, 9.0
NOTE_PITCH = 4.5  # mm between the drawing's notes' baselines
PROJECTIONS = ("first", "third")
FREE_ASPECT = math.sqrt(2)  # the sheet shape a free view's place keeps the layout near


# --- sizes and scales ----------------------------------------------------------------------------------------------


def size_of(name: str, portrait: bool = False) -> tuple:
    w, h = SHEETS[name]
    return (h, w) if portrait else (w, h)


def frame_box(name: str, portrait: bool = False) -> tuple:
    """The frame's `(x0, y0, x1, y1)`: the sheet less its margins."""
    w, h = size_of(name, portrait)
    return (MARGIN_LEFT, MARGIN, w - MARGIN, h - MARGIN)


def drawing_area(name: str, portrait: bool = False) -> tuple:
    """`(x0, y0, x1, y1)` the views may use: the frame less `PAD`, above the title block."""
    x0, y0, x1, y1 = frame_box(name, portrait)
    return (x0 + PAD, y0 + TITLE_H + PAD, x1 - PAD, y1 - PAD)


def scale_value(s) -> float:
    return s[0] / s[1]


def scale_text(s) -> str:
    return f"{s[0]}:{s[1]}"


def parse_scale(x) -> tuple:
    """`x` (`"1:2"`, `(1, 2)`, 0.5 or 5) as one of `SCALES`, refused (`bad-drawing-args`) when not in the list."""
    got = None
    if isinstance(x, str) and ":" in x:
        try:
            a, b = (float(v) for v in x.split(":"))
            got = a / b
        except (ValueError, ZeroDivisionError):
            got = None
    elif isinstance(x, tuple) and len(x) == 2 and x[1]:
        got = x[0] / x[1]
    elif isinstance(x, (int, float)) and not isinstance(x, bool):
        got = float(x)
    for s in SCALES:
        if got is not None and abs(scale_value(s) - got) < 1e-9 * max(1.0, got):
            return s
    raise refused(f"scale {x!r} is not in ISO 5455's list: {', '.join(scale_text(s) for s in SCALES)}")


def _fit(size_at, name: str, s) -> bool | None:
    """The orientation (`True` portrait) in which `name` holds the views at `s`, None when it does not."""
    w, h = size_at(scale_value(s))
    for portrait in ((False, True) if name == "A4" and h > w else (False,)):
        x0, y0, x1, y1 = drawing_area(name, portrait)
        if w <= x1 - x0 + 1e-9 and h <= y1 - y0 + 1e-9:
            return portrait
    return None


def choose(size_at, sheet: str | None = None, scale=None, largest: float | None = None) -> tuple:
    """`(sheet, portrait, scale)` by the module docstring's rule; `size_at(value)` is the laid-out size (w, h) mm,
    `largest` the part's largest size (mm; None: never enlarged)."""
    if sheet is not None and sheet not in SHEETS:
        raise refused(f"sheet {sheet!r} is none of {', '.join(ORDER)}")
    names = (sheet,) if sheet else ORDER
    if scale is not None:
        s = parse_scale(scale)
        for name in names:
            portrait = _fit(size_at, name, s)
            if portrait is not None:
                return name, portrait, s
        w, h = size_at(scale_value(s))
        holder = next((n for n in ORDER if _fit(size_at, n, s) is not None), None)
        best = next((t for t in SCALES if _fit(size_at, names[-1], t) is not None), None)
        where = f"{holder} holds it" if holder else "no sheet up to A2 holds it"
        if best is not None:
            where += f"; {names[-1]} holds {scale_text(best)}"
        raise refused(f"scale {scale_text(s)} does not fit {' or '.join(names)}: the views take {w:.0f} x {h:.0f}mm "
                      f"there; {where}")
    for s, where in ladder(largest):
        for name in names if sheet else where:
            portrait = _fit(size_at, name, s)
            if portrait is not None:
                return name, portrait, s
    last = names[-1]
    best = next((t for t in SCALES if _fit(size_at, last, t) is not None), None)
    if best is not None:
        return last, _fit(size_at, last, best), best
    w, h = size_at(scale_value(SCALES[-1]))
    raise refused(f"the views do not fit {last} even at {scale_text(SCALES[-1])}: they take {w:.0f} x {h:.0f}mm")


def ladder(largest: float | None = None) -> list:
    """The spec §4 rule's steps, `(scale, sheets)` tried in order: the enlargements on A4 for a part whose
    `largest` size is under `ENLARGE_UNDER`, then 1:1 and 1:2 on A4 or A3, then 1:5 on any sheet."""
    small = largest is not None and largest < ENLARGE_UNDER - 1e-9
    return ([(s, ("A4",)) for s in ENLARGE] if small else []) + \
        [((1, 1), ("A4", "A3")), ((1, 2), ("A4", "A3")), ((1, 5), ORDER)]


# --- marks on a parent view ----------------------------------------------------------------------------------------


@dataclass(frozen=True)
class CutMark:
    """A section's cut line on its parent view: the plane's trace through `point` along the unit `along` (the view's
    2D coordinates, model mm), the viewing direction `look` (unit, in the view's plane) and the `label`."""

    label: str
    point: tuple
    along: tuple
    look: tuple


@dataclass(frozen=True)
class DetailMark:
    """A detail's circle on its parent view: `centre` (model mm), `radius`, `label`."""

    label: str
    centre: tuple
    radius: float


def _arrow(tail, look) -> list:
    tip = (tail[0] + look[0] * ARROW, tail[1] + look[1] * ARROW)
    out = [Seg(tail, tip, "thin")]
    for s in (-1, 1):
        a = math.radians(180 + s * 15)
        dx = look[0] * math.cos(a) - look[1] * math.sin(a)
        dy = look[0] * math.sin(a) + look[1] * math.cos(a)
        out.append(Seg(tip, (tip[0] + dx * HEAD / math.cos(math.radians(15)),
                             tip[1] + dy * HEAD / math.cos(math.radians(15))), "thin"))
    return out


def _chord(box, point, along) -> tuple | None:
    """The part of the line through `point` along `along` inside `box`, as (t0, t1), None when it misses."""
    lo, hi = -math.inf, math.inf
    for k in (0, 1):
        if abs(along[k]) < 1e-12:
            if not box[k] - 1e-9 <= point[k] <= box[k + 2] + 1e-9:
                return None
            continue
        t0, t1 = (box[k] - point[k]) / along[k], (box[k + 2] - point[k]) / along[k]
        lo, hi = max(lo, min(t0, t1)), min(hi, max(t0, t1))
    return (lo, hi) if hi >= lo else None


def mark_prims(mark, box, origin, s) -> list:
    """`mark`'s primitives on the sheet, its parent's (0, 0) at `origin` and `s` its scale, `box` the parent's
    (model mm)."""
    if isinstance(mark, MARKS):
        return dim_prims(mark, box, origin, s)

    def at(q):
        return (origin[0] + q[0] * s, origin[1] + q[1] * s)

    if isinstance(mark, DetailMark):
        c, r = at(mark.centre), mark.radius * s
        d = (r + 1.0) / math.sqrt(2)
        return [Arc(c, r, 0.0, 360.0, "thin"), Text((c[0] + d, c[1] + d), mark.label, TEXT, "start")]
    span = _chord(box, mark.point, mark.along) if box else None
    t0, t1 = span if span else (0.0, 0.0)
    a, b = at(_on(mark.point, mark.along, t0)), at(_on(mark.point, mark.along, t1))
    u = mark.along
    a = (a[0] - u[0] * CUT_PAST, a[1] - u[1] * CUT_PAST)
    b = (b[0] + u[0] * CUT_PAST, b[1] + u[1] * CUT_PAST)
    out = [Seg(a, b, "cut")]
    for end, out_dir in ((a, (-u[0], -u[1])), (b, u)):
        out += _arrow(end, mark.look)
        mid = (end[0] + mark.look[0] * ARROW / 2 + out_dir[0] * (TEXT * 0.6 + 1.0),
               end[1] + mark.look[1] * ARROW / 2 + out_dir[1] * (TEXT * 0.6 + 1.0) - TEXT * 0.36)
        out.append(Text(mid, mark.label, TEXT, "middle"))
    return out


def _on(p, d, t):
    return (p[0] + d[0] * t, p[1] + d[1] * t)


# --- the layout ----------------------------------------------------------------------------------------------------


@dataclass(frozen=True)
class Item:
    """One view to lay out: its `key`, its `View2D`, its `slot` `(column, row)` in the projection grid or None (free
    space), its own `scale` (a detail's, sheet mm per model mm) or None for the sheet's, its `band` (M9b), its printed
    `label` ("" for none) and the `marks` drawn on it."""

    key: str
    view: View2D
    slot: tuple | None = None
    scale: float | None = None
    band: float = BAND
    label: str = ""
    marks: tuple = ()


SEEN = ("right", "left", "above", "below")


def neighbour(slot: tuple, seen_from: str, projection: str = "first") -> tuple:
    """The slot of a view of the view at `slot` seen from its `seen_from` side (ISO 5456-2): the far side in first
    angle, the near side in third."""
    dx, dy = {"right": (1, 0), "left": (-1, 0), "above": (0, 1), "below": (0, -1)}[seen_from]
    k = -1 if projection == "first" else 1
    return (slot[0] + k * dx, slot[1] + k * dy)


def slots(projection: str = "first") -> dict:
    """The standard views' slots: `front` at (0, 0), the others where `projection` puts them (`back` beyond the
    left view in first angle, beyond the right one in third); `iso` free."""
    if projection not in PROJECTIONS:
        raise refused(f"projection {projection!r} is none of {', '.join(PROJECTIONS)}")
    o = (0, 0)
    return {"front": o, "top": neighbour(o, "above", projection), "bottom": neighbour(o, "below", projection),
            "right": neighbour(o, "right", projection), "left": neighbour(o, "left", projection), "back": (2, 0)}


def _scale(item, s) -> float:
    return item.scale if item.scale is not None else s


def _rect(item, s) -> tuple:
    """The item's extent relative to its own (0, 0) at scale `s`: its box, its marks, its band and its label."""
    k = _scale(item, s)
    box = item.view.box or (0.0, 0.0, 0.0, 0.0)
    x0, y0, x1, y1 = box[0] * k, box[1] * k, box[2] * k, box[3] * k
    for m in item.marks:
        got = box_of([p for p in mark_prims(m, item.view.box, (0.0, 0.0), k) if not isinstance(p, Text)])
        if got:
            pad = TEXT + 1.5  # the letters beyond the arrows and the line's ends
            x0, y0, x1, y1 = min(x0, got[0] - pad), min(y0, got[1] - pad), max(x1, got[2] + pad), max(y1, got[3] + pad)
    x0, y0, x1, y1 = x0 - item.band, y0 - item.band, x1 + item.band, y1 + item.band
    if item.label:  # centred over the view's box (`place`), as wide as Helvetica sets it
        y1 += LABEL_GAP + TEXT
        cx, half = (box[0] + box[2]) / 2 * k, text_metrics.width(item.label, TEXT) / 2
        x0, x1 = min(x0, cx - half), max(x1, cx + half)
    return (x0, y0, x1, y1)


def in_projection(slot_of: dict) -> set:
    """The keys of `slot_of` (`{key: slot}`) whose slots join `front`'s (0, 0) through taken slots side by side: a
    view that is not (`back` with no left or right view between, say) would sit where another view belongs, so it
    goes in the free space with its name for a label. Every key when (0, 0) is not taken."""
    taken = {}
    for key, slot in slot_of.items():
        taken.setdefault(slot, key)
    if (0, 0) not in taken:
        return set(slot_of)
    seen, todo = {(0, 0)}, [(0, 0)]
    while todo:
        c, r = todo.pop()
        for q in ((c + 1, r), (c - 1, r), (c, r + 1), (c, r - 1)):
            if q in taken and q not in seen:
                seen.add(q)
                todo.append(q)
    return {key for key, slot in slot_of.items() if slot in seen}


def _overlaps(a, b, gap) -> bool:
    return a[0] < b[2] + gap - 1e-9 and b[0] < a[2] + gap - 1e-9 and a[1] < b[3] + gap - 1e-9 and \
        b[1] < a[3] + gap - 1e-9


def _union(rects) -> tuple:
    return (min(r[0] for r in rects), min(r[1] for r in rects), max(r[2] for r in rects), max(r[3] for r in rects))


def layout(items, projection: str = "first", scale: float = 1.0) -> tuple:
    """`(origins, box)`: each item's (0, 0) in layout mm (`{key: (x, y)}`) and the box of them all, at the sheet's
    `scale` (the module docstring's grid, then the free views)."""
    if projection not in PROJECTIONS:
        raise refused(f"projection {projection!r} is none of {', '.join(PROJECTIONS)}")
    rects = {it.key: _rect(it, scale) for it in items}
    joined = in_projection({it.key: it.slot for it in items if it.slot is not None})
    grid = {}
    free = []
    for it in items:
        if it.slot is None or it.slot in grid or it.key not in joined:
            free.append(it)
        else:
            grid[it.slot] = it
    origins, placed = {}, []
    if grid:
        cols = sorted({c for c, _ in grid})
        rows = sorted({r for _, r in grid})
        col_x, row_y = {}, {}
        x = 0.0
        for c in cols:
            lo = min(rects[it.key][0] for (cc, _), it in grid.items() if cc == c)
            hi = max(rects[it.key][2] for (cc, _), it in grid.items() if cc == c)
            col_x[c] = x - lo
            x += hi - lo + GAP
        y = 0.0
        for r in rows:
            lo = min(rects[it.key][1] for (_, rr), it in grid.items() if rr == r)
            hi = max(rects[it.key][3] for (_, rr), it in grid.items() if rr == r)
            row_y[r] = y - lo
            y += hi - lo + GAP
        for (c, r), it in sorted(grid.items()):
            o = (col_x[c], row_y[r])
            origins[it.key] = o
            q = rects[it.key]
            placed.append((q[0] + o[0], q[1] + o[1], q[2] + o[0], q[3] + o[1]))
    for it in free:
        q = rects[it.key]
        w, h = q[2] - q[0], q[3] - q[1]
        if not placed:
            pos = (0.0, 0.0)
        else:
            u = _union(placed)
            xs = sorted({u[0]} | {p[2] + GAP for p in placed})
            tops = [u[3]] if it.key == "iso" else sorted({u[3]} | {p[1] - GAP for p in placed}, reverse=True)
            best = None
            for x0 in xs:
                for top in tops:
                    cand = (x0, top - h, x0 + w, top)
                    if any(_overlaps(cand, p, GAP) for p in placed):
                        continue
                    nu = _union(placed + [cand])
                    W, H = nu[2] - nu[0], nu[3] - nu[1]
                    score = (round(max(W / FREE_ASPECT, H), 6), round(W * H, 3), -x0, -top)
                    if best is None or score < best[0]:
                        best = (score, cand)
            pos = (best[1][0], best[1][1])
        origins[it.key] = (pos[0] - q[0], pos[1] - q[1])
        placed.append((pos[0], pos[1], pos[0] + w, pos[1] + h))
    return origins, (_union(placed) if placed else (0.0, 0.0, 0.0, 0.0))


def laid_out_size(items, projection: str = "first"):
    """`size_at` for `choose`: the laid-out box's (w, h) at a scale."""
    def size_at(s):
        box = layout(items, projection, s)[1]
        return (box[2] - box[0], box[3] - box[1])
    return size_at


def place(item, origin, s) -> Placed:
    """`item` on the sheet, its (0, 0) at `origin`: its primitives moved and scaled (a hatch's pitch stays sheet mm),
    its marks and its label added."""
    k = _scale(item, s)
    prims = []
    for p in item.view.prims:
        q = moved(p, origin[0], origin[1], k)
        prims.append(replace(q, pitch=p.pitch) if isinstance(p, Hatch) else q)
    for m in item.marks:
        prims += mark_prims(m, item.view.box, origin, k)
    if item.label:
        box = item.view.box or (0.0, 0.0, 0.0, 0.0)
        top = origin[1] + box[3] * k + item.band + LABEL_GAP
        prims.append(Text((origin[0] + (box[0] + box[2]) / 2 * k, top), item.label, TEXT, "middle"))
    prims = canonical(prims)
    return Placed(item.key, item.label, (float(origin[0]), float(origin[1])), float(k), prims, box_of(prims))


# --- the frame and the title block ---------------------------------------------------------------------------------

# ISO 7200's fields: (key, caption, width mm), row by row from the top
TITLE_ROWS = (
    (("title", "Title", 120.0), ("number", "Drawing number", 60.0)),
    (("part", "Part and instances", 180.0),),
    (("material", "Material", 55.0), ("process", "Process", 35.0), ("mass", "Mass", 35.0),
     ("tolerance", "General tolerance", 55.0)),
    (("scale", "Scale", 22.0), ("size", "Size", 18.0), ("sheet", "Sheet", 18.0), ("units", "Units", 18.0),
     ("projection", "Projection", 30.0), ("revision", "Revision", 40.0), ("version", "Made with", 34.0)),
)
TITLE_H = ROW * len(TITLE_ROWS)


def fit_text(s: str, height: float, room: float) -> str:
    """`s` cut to `room` mm at `height` (Helvetica's widths, `drawing.text`), ending `…` when cut."""
    if text_metrics.width(s, height) <= room:
        return s
    while s and text_metrics.width(s + "…", height) > room:
        s = s[:-1]
    return s.rstrip() + "…"


def title_block(fields: dict, right: float, bottom: float) -> list:
    """The title block's primitives, its lower right at `(right, bottom)`: the cells (`TITLE_ROWS`), each its caption
    (2.5mm) and value (3.5mm, cut to fit), and the projection cell's symbol (`fields["projection"]`: `first` or
    `third`)."""
    x0, top = right - TITLE_W, bottom + TITLE_H
    out = [Poly(((x0, bottom), (right, bottom), (right, top), (x0, top), (x0, bottom)), "visible")]
    for i, row in enumerate(TITLE_ROWS):
        y1 = top - i * ROW
        y0 = y1 - ROW
        if i:
            out.append(Seg((x0, y1), (right, y1), "thin"))
        x = x0
        for j, (key, caption, w) in enumerate(row):
            if j:
                out.append(Seg((x, y0), (x, y1), "thin"))
            if key == "projection":
                name = f"{fields.get('projection', 'first')}-angle"
                out.append(Symbol(name, (x + (w - 5.5 * TEXT) / 2, y0 + (ROW - 2 * TEXT) / 2), TEXT))
            else:
                out.append(Text((x + 1.0, y1 - 3.0), caption, SMALL, "start"))
                value = str(fields.get(key, "") or "")
                if value:
                    out.append(Text((x + 1.0, y0 + 1.6), fit_text(value, TEXT, w - 2.0), TEXT, "start"))
            x += w
    return out


def frame(name: str, portrait: bool = False) -> list:
    """The border (wide) and the four centring marks (ISO 5457: from the sheet's edge to `CENTRING` inside the
    frame, at the middle of each side; the bottom one stops at the frame where the title block is)."""
    w, h = size_of(name, portrait)
    x0, y0, x1, y1 = frame_box(name, portrait)
    out = [Poly(((x0, y0), (x1, y0), (x1, y1), (x0, y1), (x0, y0)), "visible")]
    out += [Seg((0.0, h / 2), (x0 + CENTRING, h / 2), "visible"), Seg((x1 - CENTRING, h / 2), (w, h / 2), "visible"),
            Seg((w / 2, 0.0), (w / 2, y0 + (0.0 if w / 2 > x1 - TITLE_W else CENTRING)), "visible"),
            Seg((w / 2, y1 - CENTRING), (w / 2, h), "visible")]
    return out


def note_prims(texts, name: str, portrait: bool = False) -> tuple[list, list]:
    """`(prims, left)`: the drawing's notes (`Note`, spec §7) numbered `1. ...` down the strip left of the title block
    and below the drawing area, each cut to its room (`fit_text`); `left`, those the strip has no line for."""
    fx0, fy0, fx1, _ = frame_box(name, portrait)
    room = fx1 - TITLE_W - fx0 - 2 * PAD
    lines = int((TITLE_H + PAD - 2) // NOTE_PITCH)
    if room < 20 or not texts:
        return [], list(texts)
    out = []
    for i, t in enumerate(texts[:lines]):
        y = fy0 + TITLE_H + PAD - NOTE_PITCH * (i + 1)
        out.append(Text((fx0 + PAD, y), fit_text(f"{i + 1}. {t}", SMALL, room), SMALL, "start"))
    return out, list(texts[lines:])


def compose(items, fields: dict, *, projection: str = "first", sheet: str | None = None, scale=None,
            notes=(), largest: float | None = None, drawn_notes=(), dims=(), auto=()) -> Sheet:
    """The `Sheet`: the sheet and scale `choose`n for `items`, the views laid out and centred in the drawing area, the
    frame and the title block (`fields`, with the scale, size and sheet filled in), and the drawing's own notes
    (`drawn_notes`, `note_prims`). `largest`: the part's largest size, mm (default the largest side of the
    orthographic views drawn at the sheet's scale). `dims`: the declared dimensions' records, kept on the sheet; `auto`
    the automatic ones' (`kernel.drawing_auto`)."""
    if largest is None:
        boxes = [it.view.box for it in items if it.scale is None and it.key != "iso" and it.view.box is not None]
        largest = max((max(b[2] - b[0], b[3] - b[1]) for b in boxes), default=None)
    name, portrait, s = choose(laid_out_size(items, projection), sheet, scale, largest)
    k = scale_value(s)
    origins, box = layout(items, projection, k)
    ax0, ay0, ax1, ay1 = drawing_area(name, portrait)
    dx = ax0 + ((ax1 - ax0) - (box[2] - box[0])) / 2 - box[0]
    dy = ay0 + ((ay1 - ay0) - (box[3] - box[1])) / 2 - box[1]
    views = tuple(place(it, (origins[it.key][0] + dx, origins[it.key][1] + dy), k) for it in items)
    w, h = size_of(name, portrait)
    _, fy0, fx1, _ = frame_box(name, portrait)
    filled = {**fields, "scale": scale_text(s), "size": f"{name}{' portrait' if portrait else ''}",
              "sheet": "1/1", "units": "mm", "projection": projection}
    written, left = note_prims(list(drawn_notes), name, portrait)
    notes = tuple(notes) + tuple(f"note not drawn (no room left of the title block): {t}" for t in left)
    prims = canonical(frame(name, portrait) + title_block(filled, fx1, fy0) + written)
    return Sheet(name, w, h, scale_text(s), views, prims, 1, 1, notes, tuple(dims), tuple(auto))
