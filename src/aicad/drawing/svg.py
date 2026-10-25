"""The SVG writer (M9 spec §5): a `Sheet` as SVG 1.1, in sheet mm (`viewBox` in mm, y turned down), one `<g>` per
layer of `drawing.paint.scene` (its `id` the layer's name), each layer's strokes grouped by width and dash. Pure.

- Lines are `<path>`s (`M`/`L`, an arc as `A`, two `A`s over 180deg and for a full circle), fills (a symbol's arrowhead) filled
  `<path>`s; the drawing symbols are these paths too (Decision 3), never glyphs.
- Text is `<text>` in `FONT`, one per run between symbols, placed by Helvetica's widths and held to them by
  `textLength`, so it takes the room the layout gave it whatever font the viewer has.
- Dashed lines have butt caps and each dash at least the line's width long (`paint.dashes`), as the PNG draws them.
- The elements are only `svg`, `rect` (the white sheet), `g`, `path` and `text` (`ELEMENTS`); every
  number goes through `paint.num`; nothing else varies, so the bytes are the same for the same sheet."""
from xml.sax.saxutils import escape, quoteattr

from aicad.drawing import paint
from aicad.drawing.model import Poly, Seg
from aicad.drawing.paint import Fill, Glyphs, Stroke, num, scene

FONT = "DejaVu Sans, Helvetica, Arial, sans-serif"
ELEMENTS = ("svg", "rect", "g", "path", "text")


def _d(path, y) -> str:
    """The path data of a line primitive, `y(v)` turning a sheet y down."""
    def pt(q):
        return f"{num(q[0])} {num(y(q[1]))}"
    if isinstance(path, Seg):
        return f"M{pt(path.a)}L{pt(path.b)}"
    if isinstance(path, Poly):
        return "M" + "L".join(pt(q) for q in path.points)
    # an arc, counter-clockwise with y up: clockwise on the page's y down, so the sweep flag is 0. One over 180deg
    # (a full circle too) is two `A`s split at its middle: a single `A` whose ends (nearly) meet is ambiguous, and
    # a near-full arc would vanish; the circle then starts at `a0` and runs counter-clockwise, as the PDF and PNG
    # draw it, so its dashes fall the same way.
    r = num(path.r)
    ends = [path.a0, path.a1] if path.a1 - path.a0 <= 180 else [path.a0, (path.a0 + path.a1) / 2, path.a1]
    return f"M{pt(path.point(ends[0]))}" + "".join(f"A{r} {r} 0 0 0 {pt(path.point(a))}" for a in ends[1:])


def _stroke_el(path, y) -> str:
    return f'<path d="{_d(path, y)}"/>'


def write_svg(sheet) -> str:
    """The sheet as an SVG document (text, UTF-8)."""
    W, H = sheet.width, sheet.height

    def y(v):
        return H - v

    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           (f'<svg xmlns="http://www.w3.org/2000/svg" version="1.1" width="{num(W)}mm" height="{num(H)}mm" '
            f'viewBox="0 0 {num(W)} {num(H)}">'),
           f'<rect x="0" y="0" width="{num(W)}" height="{num(H)}" fill="#ffffff"/>']
    for layer, items in scene(sheet):
        out.append(f'<g id="{layer}" fill="none" stroke="#000000" stroke-linecap="round" stroke-linejoin="round">')
        groups, order = {}, []
        for it in items:
            if isinstance(it, Stroke):
                key = ("stroke", it.width, it.dash)
                el = _stroke_el(it.path, y)
            elif isinstance(it, Fill):
                key = ("fill",)
                el = '<path d="M' + "L".join(f"{num(q[0])} {num(y(q[1]))}" for q in it.points) + 'Z"/>'
            else:
                key = ("text",)
                el = _text_el(it, y)
            if key not in groups:
                groups[key] = []
                order.append(key)
            groups[key].append(el)
        for key in sorted(order, key=_group_order):
            out.append(_group_open(key))
            out.extend(groups[key])
            out.append("</g>")
        out.append("</g>")
    out.append("</svg>")
    return "\n".join(out) + "\n"


def _group_order(key) -> tuple:
    if key[0] == "stroke":
        return (0, key[1], key[2] or ())
    return (1 if key[0] == "fill" else 2,)


def _group_open(key) -> str:
    if key[0] == "stroke":
        if not key[2]:
            return f'<g stroke-width="{num(key[1])}">'
        return (f'<g stroke-width="{num(key[1])}" stroke-linecap="butt" '
                f'stroke-dasharray="{",".join(num(v) for v in paint.dashes(key[2], key[1]))}">')
    if key[0] == "fill":
        return '<g fill="#000000" stroke="none">'
    return f'<g fill="#000000" stroke="none" font-family={quoteattr(FONT)}>'


def _text_el(g: Glyphs, y) -> str:
    x, yy = num(g.at[0]), num(y(g.at[1]))
    turn = f' transform="rotate({num(-g.angle)} {x} {yy})"' if num(g.angle) != "0" else ""
    keep = ' xml:space="preserve"' if g.text != g.text.strip() or "  " in g.text else ""
    return (f'<text x="{x}" y="{yy}" font-size="{num(g.size)}" textLength="{num(g.width)}" '
            f'lengthAdjust="spacingAndGlyphs"{turn}{keep}>{escape(_xml_chars(g.text))}</text>')


def _xml_chars(s: str) -> str:
    """`s` with what XML 1.0 cannot hold (control characters but tab, newline and return; U+FFFE, U+FFFF; lone
    surrogates) written as `?`."""
    return "".join("?" if (ord(c) < 0x20 and c not in "\t\n\r") or c in "\ufffe\uffff" or 0xD800 <= ord(c) < 0xE000
                   else c for c in s)
