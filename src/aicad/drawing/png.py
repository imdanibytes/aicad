"""The PNG writer (M9 spec §5): a `Sheet` rasterised with Pillow, the picture the agent reads back. Pure (Pillow).

- **Size:** `PX_PER_MM` is 1600px across an A3 (420mm), the same for every sheet (an A4 is 1131px across, an A2
  2263); `width=` sets the pixels across instead. White background, black lines, greyscale.
- **Drawing:** at `SUPERSAMPLE` times the size, then averaged down, so the narrow lines (0.25mm, about 1px) and the
  text stay legible; the wide lines come out 2px at the default size. The strokes, fills and text runs are
  `drawing.paint.scene`'s, dashed by `paint.dash` with the same patterns as the SVG and the PDF (a dot at least as
  long as the line is wide), arcs in chords of a supersampled pixel or two, round caps on wide lines.
- **Text:** Pillow's bundled font (`ImageFont.load_default(size=...)`, as `render` uses), each run drawn at its
  natural spacing and stretched to its Helvetica width (`drawing.text`), so a text takes the room the layout gave it. The bundled font has no glyph for some WinAnsi characters: those are written as a near one
  (`–` and `—` as `-`, `×` as `x`), drawn (`Ø` and `ø` as `O` and `o` struck through) or written as their base letter
  (`é` as `e`, `µ` as `u`), else as `?`, never as a box."""
import io
import math
import unicodedata
from functools import cache

from PIL import Image, ImageDraw, ImageFont

from aicad.drawing.paint import Fill, Glyphs, Stroke, dash, polyline, scene

PX_PER_MM = 1600 / 420
SUPERSAMPLE = 2
_DRAWN = {"–": "-", "—": "-", "−": "-", "×": "x", "Ø": "O", "ø": "o"}  # what the bundled font lacks: Ø and ø struck
_BASE = {"µ": "u", "ß": "ss"}


@cache
def _font(px: int):
    return ImageFont.load_default(size=px)


@cache
def _has(ch: str) -> bool:
    """Whether the bundled font has a glyph for `ch` (its mask is not the missing glyph's)."""
    f = _font(40)
    return bytes(f.getmask(ch)) != bytes(f.getmask("\U0010fffd")) or ch == " "


def _shown(ch: str) -> str:
    """The characters the PNG writes for `ch`: itself when the font has it, its base letters, else `?`."""
    if _has(ch):
        return ch
    if ch in _BASE:
        return _BASE[ch]
    base = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c))
    return base if base and all(_has(c) for c in base) else "?"


class _Canvas:
    def __init__(self, sheet, width):
        across = width if width else round(PX_PER_MM * sheet.width)
        self.size = (int(across), max(1, round(across * sheet.height / sheet.width)))
        self.k = self.size[0] * SUPERSAMPLE / sheet.width  # supersampled px per mm
        self.h = sheet.height
        self.im = Image.new("L", (self.size[0] * SUPERSAMPLE, self.size[1] * SUPERSAMPLE), 255)
        self.draw = ImageDraw.Draw(self.im)

    def px(self, q) -> tuple:
        return (q[0] * self.k, (self.h - q[1]) * self.k)

    def stroke(self, s: Stroke) -> None:
        w = max(1, round(s.width * self.k))
        pts = polyline(s.path, 1.5 / self.k)
        pieces = [pts]
        if s.dash:
            pieces = dash(pts, tuple(max(v, s.width) if i % 2 == 0 else v for i, v in enumerate(s.dash)))
        for piece in pieces:
            p = [self.px(q) for q in piece]
            self.draw.line(p, fill=0, width=w, joint="curve" if len(p) > 2 else None)
            if w >= 3:
                r = w / 2
                for x, y in (p[0], p[-1]):
                    self.draw.ellipse((x - r, y - r, x + r, y + r), fill=0)

    def fill(self, f: Fill) -> None:
        self.draw.polygon([self.px(q) for q in f.points], fill=0)

    def text(self, g: Glyphs) -> None:
        """The run drawn at its natural spacing in a mask, then stretched to its Helvetica width (so it takes the
        room the layout gave it), turned about its baseline's start and inked."""
        em = g.size * self.k
        font = _font(max(1, round(em)))
        shown, strikes = [], []
        for ch in g.text:
            sub = _DRAWN.get(ch) if not _has(ch) else None
            if sub in ("O", "o"):
                strikes.append((font.getlength("".join(shown)), sub))
            shown.append(sub if sub else _shown(ch))
        line = "".join(shown)
        natural = max(1.0, font.getlength(line))
        pad = math.ceil(0.2 * em) + 2
        ox, oy = pad, math.ceil(1.2 * em) + pad
        mask = Image.new("L", (math.ceil(natural) + 2 * pad, oy + math.ceil(0.4 * em) + pad), 0)
        draw = ImageDraw.Draw(mask)
        draw.text((ox, oy), line, fill=255, font=font, anchor="ls")
        for x, sub in strikes:  # Ø and ø: the letter struck through
            w, top = font.getlength(sub), (0.74 if sub == "O" else 0.54)
            draw.line((ox + x - 0.02 * em, oy + 0.03 * em, ox + x + w + 0.02 * em, oy - (top + 0.03) * em),
                      fill=255, width=max(1, round(0.07 * em)))
        sx = g.width * self.k / natural
        mask = mask.resize((max(1, round(mask.size[0] * sx)), mask.size[1]), Image.BICUBIC)
        ox *= sx
        x, y = self.px(g.at)
        if abs(g.angle) >= 1e-9:
            r = math.ceil(math.hypot(max(ox, mask.size[0] - ox), max(oy, mask.size[1] - oy))) + 1
            square = Image.new("L", (2 * r, 2 * r), 0)
            square.paste(mask, (round(r - ox), r - oy))
            mask, ox, oy = square.rotate(g.angle, resample=Image.BICUBIC, center=(r, r)), r, r
        self.im.paste(0, (round(x - ox), round(y - oy)), mask)

    def png(self) -> bytes:
        out = self.im.resize(self.size, Image.BOX)
        buf = io.BytesIO()
        out.save(buf, "PNG", optimize=False, compress_level=6)
        return buf.getvalue()


def write_png(sheet, width: int | None = None) -> bytes:
    """The sheet as PNG bytes, `width` px across (default `PX_PER_MM` of the sheet's width)."""
    c = _Canvas(sheet, width)
    for _, items in scene(sheet):
        for it in items:
            if isinstance(it, Stroke):
                c.stroke(it)
            elif isinstance(it, Fill):
                c.fill(it)
            else:
                c.text(it)
    return c.png()
