"""The DXF writer (M9 spec §13): a part drawing's views at 1:1 in model mm, as ASCII DXF R12 (AC1009), written by
hand so the bytes are the same for the same drawing. Pure: no OCP, no kernel.

- **Where the views go:** each view at 1:1, laid out as on the sheet but unscaled. The plan view (`top`, else the
  first) has its own (0, 0), the projected shop origin, at (0, 0), so a CAM import lines up with the shop-frame STEP
  in `fab/parts/`; every other view is offset by its sheet origin's distance from the plan's divided by the sheet
  scale, rounded to whole mm (so a view's coordinates stay its model coordinates plus whole mm, and views that share
  a sheet column or row still share it). A detail is drawn at 1:1 too, where its sheet place implies. `placements`
  gives each view's offset.
- **A sheet's primitives back to model mm:** `(q - origin) / scale + offset`; a text's height and a hatch's pitch
  are divided by the scale too, so the drawing looks as on the sheet when plotted at its scale. Coordinates kept to
  1e-6mm (`model.PLACES`), so what the sheet rounded comes back within 1e-6 / scale.
- **A list or mapping of `View2D`s** (model mm already) goes in as it is: the plan at (0, 0), the others in a row to
  its right, `GAP` mm apart.
- **Layers** (`LAYER_TABLE`): `VISIBLE` (the `visible` and `outline` kinds), `HIDDEN` (linetype `DASHED`), `CENTER`
  (`CENTER`: the `centre` kind and the cut line), `THREAD`, `THIN`, `HATCH`, `DIMS`, `TEXT`, and `FRAME` (the
  sheet's border and title block, scaled back like the views; only with `frame=True`, off by default: a CAM import
  wants the part). The layers are `paint.layer_of`'s, so a primitive sits where it sits in every writer.
- **Linetypes:** `CONTINUOUS`, `DASHED` (ISO 128-20 type 02 at the 0.5mm group: 6mm dashes, 1.5mm gaps) and `CENTER`
  (type 04: 12mm, gap 1.5, dot 0.25, gap 1.5), at `$LTSCALE` 1.
- **Entities:** `LINE`; `ARC` (degrees counter-clockwise, as the model keeps them); `CIRCLE` (a full arc); `POLYLINE`
  with its `VERTEX`es and `SEQEND` (closed by flag 1 when its last point is its first); `TEXT` (its height, its
  rotation, its anchor as 72 = 0, 1, 2 for start, middle, end on the baseline, with the second alignment point);
  a `Hatch` as its lines (`drawing.hatch.lines`) on `HATCH`; a `Symbol` as its paths (`paint.symbol_items`: lines,
  circles, its fills as closed polylines). Dimensions are their lines and texts on `DIMS` (R12's `DIMENSION` blocks
  are left out: a shop's CAM reads geometry), so no `BLOCKS` section is needed.
- **Text:** ASCII; `⌀` and `Ø` as `%%c`, `°` as `%%d`, `±` as `%%p`, anything else as `\\U+XXXX`.
- **Header:** `$ACADVER` AC1009, `$DWGCODEPAGE` ANSI_1252, millimetres (`$MEASUREMENT` 1, `$INSUNITS` 4, `$LUNITS`
  2), and `$EXTMIN`/`$EXTMAX` from the geometry written (text insertion points included).
- **Determinism:** each layer's primitives in `model.canonical` order whatever the input's order (Principle 3),
  layers in `model.LAYERS` order, every number through `num`."""
import math
from collections.abc import Mapping

from aicad.drawing import hatch, symbols
from aicad.drawing.model import (
    LAYERS,
    PLACES,
    Arc,
    Hatch,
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
from aicad.drawing.paint import Fill, Stroke, layer_of, symbol_items
from aicad.drawing.sheet import parse_scale, scale_value

GAP = 20.0  # mm between views given as View2Ds
# name: (colour (ACI), linetype)
LAYER_TABLE = {"visible": ("VISIBLE", 7, "CONTINUOUS"), "hidden": ("HIDDEN", 4, "DASHED"),
               "centre": ("CENTER", 1, "CENTER"), "thread": ("THREAD", 3, "CONTINUOUS"),
               "thin": ("THIN", 8, "CONTINUOUS"), "hatch": ("HATCH", 8, "CONTINUOUS"),
               "dims": ("DIMS", 6, "CONTINUOUS"), "text": ("TEXT", 2, "CONTINUOUS"),
               "frame": ("FRAME", 8, "CONTINUOUS")}
LTYPES = (("CONTINUOUS", "Solid line", ()), ("DASHED", "ISO dashed __ __ __", (6.0, -1.5)),
          ("CENTER", "ISO long dash dot ____ . ____", (12.0, -1.5, 0.25, -1.5)))
ALIGN = {"start": 0, "middle": 1, "end": 2}
SPECIAL = {"⌀": "%%c", "Ø": "%%c", "°": "%%d", "±": "%%p"}


def num(x: float) -> str:
    """`x` to 1e-6, with no trailing zeros and no `-0`: the one formatter of every number the writer prints."""
    s = f"{round(float(x), PLACES):.{PLACES}f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def dxf_text(s: str) -> str:
    """`s` as R12 TEXT: ASCII, the `%%` codes for ⌀, ° and ±, `\\U+XXXX` for the rest, controls as spaces."""
    out = []
    for ch in s:
        if ch in SPECIAL:
            out.append(SPECIAL[ch])
        elif ord(ch) < 32 or ord(ch) == 127:
            out.append(" ")
        elif ord(ch) < 127:
            out.append(ch)
        else:
            out.append(f"\\U+{ord(ch):04X}")
    return "".join(out)


def _plan(keys) -> int:
    return keys.index("top") if "top" in keys else 0


def placements(source) -> list[tuple]:
    """`[(key, origin, scale, offset)]`, one per view in order: a view's primitive at `q` (its own coordinates:
    sheet mm for a `Sheet`'s, model mm for a `View2D`'s) goes to `(q - origin) / scale + offset` in the DXF."""
    if isinstance(source, Sheet):
        views = list(source.views)
        if not views:
            return []
        s = scale_value(parse_scale(source.scale))
        p = views[_plan([v.key for v in views])]
        return [(v.key, v.origin, v.scale, (float(round((v.origin[0] - p.origin[0]) / s)),
                                            float(round((v.origin[1] - p.origin[1]) / s)))) for v in views]
    views = _view2ds(source)
    if not views:
        return []
    i = _plan([v.name for v in views])
    plan = views[i]
    out = {plan.name: (plan.name, (0.0, 0.0), 1.0, (0.0, 0.0))}
    x = (plan.box[2] if plan.box else 0.0) + GAP
    for v in views[:i] + views[i + 1:]:
        box = v.box or (0.0, 0.0, 0.0, 0.0)
        out[v.name] = (v.name, (0.0, 0.0), 1.0, (float(math.ceil(x - box[0])), 0.0))
        x = math.ceil(x - box[0]) + box[2] + GAP
    return [out[v.name] for v in views]


def _view2ds(source) -> list:
    views = list(source.values()) if isinstance(source, Mapping) else list(source)
    for v in views:
        if not isinstance(v, View2D):
            raise TypeError(  # builtin-ok: a writer's misuse
                f"write_dxf takes a Sheet or View2Ds, got {v!r}")
    return views


def _back(p, origin, k, off):
    """`p` from its own coordinates to the DXF's (see `placements`)."""
    q = moved(p, off[0] - origin[0] / k, off[1] - origin[1] / k, 1.0 / k)
    if isinstance(q, Text):
        return Text(q.at, q.text, q.height / k, q.anchor, q.angle, q.layer)
    return q


def _layers(source, keys, frame: bool) -> dict:
    """`{layer: [primitive]}` in DXF coordinates, `keys` the views to write (None for all)."""
    by = {name: [] for name in LAYERS}
    place = placements(source)
    prims_of = {v.key: v.prims for v in source.views} if isinstance(source, Sheet) else \
        {v.name: v.prims for v in _view2ds(source)}
    for key, origin, k, off in place:
        if keys is not None and key not in keys:
            continue
        for p in prims_of[key]:
            by[layer_of(p)].append(_back(p, origin, k, off))
    if frame and isinstance(source, Sheet) and place:
        _, origin, _, off = place[_plan([v.key for v in source.views])]
        k = scale_value(parse_scale(source.scale))
        by["frame"] += [_back(p, origin, k, off) for p in source.frame]
    return {name: canonical(prims) for name, prims in by.items() if prims}


class _Out:
    """The group-code lines, and the extents of what was drawn."""

    def __init__(self):
        self.lines = []
        self.xs, self.ys = [], []

    def g(self, code: int, value) -> None:
        if isinstance(value, float):
            value = num(value)
        self.lines.append(f"{code:>3}\n{value}")

    def pt(self, q, base: int = 10) -> None:
        self.g(base, float(q[0]))
        self.g(base + 10, float(q[1]))
        self.g(base + 20, 0.0)

    def seen(self, *pts) -> None:
        for q in pts:
            self.xs.append(q[0])
            self.ys.append(q[1])


def _line(o: _Out, layer: str, path) -> None:
    if isinstance(path, Seg):
        o.g(0, "LINE")
        o.g(8, layer)
        o.pt(path.a)
        o.pt(path.b, 11)
        o.seen(path.a, path.b)
    elif isinstance(path, Arc):
        if path.full:
            o.g(0, "CIRCLE")
            o.g(8, layer)
            o.pt(path.c)
            o.g(40, float(path.r))
        else:
            a1 = path.a1 - 360.0 if path.a1 >= 360.0 else path.a1
            o.g(0, "ARC")
            o.g(8, layer)
            o.pt(path.c)
            o.g(40, float(path.r))
            o.g(50, float(path.a0))
            o.g(51, float(a1))
        b = box_of([path])
        o.seen(b[:2], b[2:])
    else:
        _poly(o, layer, path.points)


def _poly(o: _Out, layer: str, points) -> None:
    pts = list(points)
    closed = len(pts) > 2 and pts[0] == pts[-1]
    if closed:
        pts = pts[:-1]
    o.g(0, "POLYLINE")
    o.g(8, layer)
    o.g(66, 1)
    o.pt((0.0, 0.0))
    o.g(70, 1 if closed else 0)
    for q in pts:
        o.g(0, "VERTEX")
        o.g(8, layer)
        o.pt(q)
    o.g(0, "SEQEND")
    o.g(8, layer)
    o.seen(*pts)


def _text(o: _Out, layer: str, t: Text) -> None:
    o.g(0, "TEXT")
    o.g(8, layer)
    o.pt(t.at)
    o.g(40, float(t.height))
    o.g(1, dxf_text(t.text))
    if num(t.angle) != "0":
        o.g(50, float(t.angle))
    o.g(7, "STANDARD")
    align = ALIGN.get(t.anchor, 0)
    if align:
        o.g(72, align)
        o.pt(t.at, 11)
    o.seen(t.at)


def _entity(o: _Out, layer: str, p) -> None:
    if isinstance(p, (Seg, Arc, Poly)):
        _line(o, layer, p)
    elif isinstance(p, Hatch):
        for s in hatch.lines(p):
            _line(o, layer, s)
    elif isinstance(p, Symbol):
        for it in symbol_items(symbols.symbol(p.name, p.size, *p.at)):
            if isinstance(it, Stroke):
                _line(o, layer, it.path)
            elif isinstance(it, Fill):
                _poly(o, layer, tuple(it.points) + (it.points[0],))
    elif isinstance(p, Text):
        _text(o, layer, p)
    else:
        raise TypeError(f"not a drawing primitive: {p!r}")  # builtin-ok: a writer's misuse


def _table(name: str, rows: list) -> list:
    head = [(0, "TABLE"), (2, name), (70, len(rows))]
    return head + [g for row in rows for g in row] + [(0, "ENDTAB")]


def _tables() -> list:
    ltypes = []
    for name, desc, pattern in LTYPES:
        row = [(0, "LTYPE"), (2, name), (70, 0), (3, desc), (72, 65), (73, len(pattern)),
               (40, float(sum(abs(v) for v in pattern)))]
        row += [(49, float(v)) for v in pattern]
        ltypes.append(row)
    layers = [[(0, "LAYER"), (2, "0"), (70, 0), (62, 7), (6, "CONTINUOUS")]]
    layers += [[(0, "LAYER"), (2, n), (70, 0), (62, c), (6, lt)] for n, c, lt in (LAYER_TABLE[k] for k in LAYERS)]
    style = [[(0, "STYLE"), (2, "STANDARD"), (70, 0), (40, 0.0), (41, 1.0), (50, 0.0), (71, 0), (42, 2.5),
              (3, "txt"), (4, "")]]
    appid = [[(0, "APPID"), (2, "ACAD"), (70, 0)]]
    return (_table("LTYPE", ltypes) + _table("LAYER", layers) + _table("STYLE", style)
            + _table("APPID", appid))


def write_dxf(source, *, views=None, frame: bool = False) -> str:
    """The views of `source` (a `Sheet`, or a list or mapping of `View2D`s) as an ASCII DXF R12 document at 1:1 in
    model mm (the module docstring); `views` the keys to write (default all), `frame` the sheet's border and title
    block on `FRAME` too."""
    keys = None if views is None else set(views)
    body = _Out()
    for layer, prims in _layers(source, keys, frame).items():
        name = LAYER_TABLE[layer][0]
        for p in prims:
            _entity(body, name, p)
    if body.xs:
        lo, hi = (min(body.xs), min(body.ys)), (max(body.xs), max(body.ys))
    else:
        lo = hi = (0.0, 0.0)
    out = _Out()
    out.g(0, "SECTION")
    out.g(2, "HEADER")
    for var, groups in (("$ACADVER", [(1, "AC1009")]), ("$DWGCODEPAGE", [(3, "ANSI_1252")]),
                        ("$INSBASE", [(10, 0.0), (20, 0.0), (30, 0.0)]),
                        ("$EXTMIN", [(10, float(lo[0])), (20, float(lo[1])), (30, 0.0)]),
                        ("$EXTMAX", [(10, float(hi[0])), (20, float(hi[1])), (30, 0.0)]),
                        ("$LIMMIN", [(10, float(lo[0])), (20, float(lo[1]))]),
                        ("$LIMMAX", [(10, float(hi[0])), (20, float(hi[1]))]),
                        ("$LTSCALE", [(40, 1.0)]), ("$LUNITS", [(70, 2)]), ("$LUPREC", [(70, 4)]),
                        ("$MEASUREMENT", [(70, 1)]), ("$INSUNITS", [(70, 4)])):
        out.g(9, var)
        for code, value in groups:
            out.g(code, value)
    out.g(0, "ENDSEC")
    out.g(0, "SECTION")
    out.g(2, "TABLES")
    for code, value in _tables():
        out.g(code, value)
    out.g(0, "ENDSEC")
    out.g(0, "SECTION")
    out.g(2, "ENTITIES")
    out.lines += body.lines
    out.g(0, "ENDSEC")
    out.g(0, "EOF")
    return "\n".join(out.lines) + "\n"
