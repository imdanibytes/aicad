"""Text metrics and encoding for the sheet writers (M9 spec §5): Helvetica's standard AFM widths, so layout fits a
text the same in the SVG, the PDF (base-14 Helvetica, WinAnsiEncoding) and the PNG; and the PDF's WinAnsi bytes.

- `WIDTHS`: Adobe's Helvetica AFM (Core 14, 1997, version 002.000) advance widths in 1/1000 em for each WinAnsi
  character 32 to 255 (PDF 1.7 Annex D.2's WinAnsiEncoding; Ø ± ° × µ included), keyed by the Unicode character.
- `width(text, size)`: a text's advance in mm at font size `size` mm (the em; Helvetica's capital height is
  `CAP_HEIGHT` of it). A drawing symbol (`⌀ ⌴ ⌵ ↧ □`, drawn as a path by `drawing.symbols`) advances its own width
  at the text's capital height; any other character outside WinAnsi advances as the `?` it encodes to.
- `winansi(text)`: the PDF string bytes; a character outside WinAnsi raises `TextError` (`not-winansi`), or becomes
  `replace` where one is given. Symbols are split off first (`runs`).

Pure Python."""
from aicad.drawing import symbols
from aicad.errors import AicadError

CAP_HEIGHT = 0.718  # Helvetica's CapHeight, in em
# WinAnsi codes 32..255 in order; None at the codes WinAnsi leaves undefined (127, 129, 141, 143, 144, 157)
_ROWS = (
    278, 278, 355, 556, 556, 889, 667, 191, 333, 333, 389, 584, 278, 333, 278, 278,  # 32 space ! " # ...
    556, 556, 556, 556, 556, 556, 556, 556, 556, 556, 278, 278, 584, 584, 584, 556,  # 48 0-9 : ; < = > ?
    1015, 667, 667, 722, 722, 667, 611, 778, 722, 278, 500, 667, 556, 833, 722, 778,  # 64 @ A-O
    667, 778, 722, 667, 611, 722, 667, 944, 667, 667, 611, 278, 278, 278, 469, 556,  # 80 P-Z [ \ ] ^ _
    333, 556, 556, 500, 556, 556, 278, 556, 556, 222, 222, 500, 222, 833, 556, 556,  # 96 ` a-o
    556, 556, 333, 500, 278, 556, 500, 722, 500, 500, 500, 334, 260, 334, 584, None,  # 112 p-z { | } ~
    556, None, 222, 556, 333, 1000, 556, 556, 333, 1000, 667, 333, 1000, None, 611, None,  # 128 € ‚ ƒ „ … † ‡ ˆ ‰ Š ‹ Œ Ž
    None, 222, 222, 333, 333, 350, 556, 1000, 333, 1000, 500, 333, 944, None, 500, 667,  # 144 ‘ ’ “ ” • – — ˜ ™ š › œ ž Ÿ
    278, 333, 556, 556, 556, 556, 260, 556, 333, 737, 370, 556, 584, 333, 737, 333,  # 160 nbsp ¡ ¢ £ ¤ ¥ ¦ § ¨ © ª « ¬ shy ® ¯
    400, 584, 333, 333, 333, 556, 537, 278, 333, 333, 365, 556, 834, 834, 834, 611,  # 176 ° ± ² ³ ´ µ ¶ · ¸ ¹ º » ¼ ½ ¾ ¿
    667, 667, 667, 667, 667, 667, 1000, 722, 667, 667, 667, 667, 278, 278, 278, 278,  # 192 À-Ï
    722, 722, 778, 778, 778, 778, 778, 584, 778, 722, 722, 722, 722, 667, 667, 611,  # 208 Ð-ß (× 215, Ø 216)
    556, 556, 556, 556, 556, 556, 889, 500, 556, 556, 556, 556, 278, 278, 278, 278,  # 224 à-ï
    556, 556, 556, 556, 556, 556, 556, 584, 611, 556, 556, 556, 556, 500, 556, 500,  # 240 ð-ÿ
)
# Unicode character -> (WinAnsi code, width); cp1252 is WinAnsi at every code WinAnsi defines
WINANSI = {bytes([code]).decode("cp1252"): (code, w) for code, w in enumerate(_ROWS, start=32) if w is not None}
WIDTHS = {ch: w for ch, (_, w) in WINANSI.items()}
_FALLBACK = WIDTHS["?"]


class TextError(AicadError):
    """A character a base-14 PDF font cannot show (`not-winansi`)."""

    code = "not-winansi"


def char_width(char: str) -> float:
    """`char`'s advance in em: its AFM width, a symbol's own (`drawing.symbols.advance`, in capital heights), or
    `?`'s."""
    w = WIDTHS.get(char)
    if w is not None:
        return w / 1000
    sym = symbols.advance(char)
    return sym * CAP_HEIGHT if sym is not None else _FALLBACK / 1000


def width(text: str, height_mm: float) -> float:
    """The advance in mm of `text` at font size `height_mm` (no kerning: the PDF writer's `Tj` does not kern)."""
    return sum(char_width(c) for c in text) * height_mm


def runs(text: str) -> list[tuple[str, str]]:
    """`text` split into `("text", run)` and `("symbol", name)` pieces, in order: `⌀8 H7` is
    `[("symbol", "diameter"), ("text", "8 H7")]`."""
    out, buf = [], []
    for c in text:
        name = symbols.SYMBOL_CHARS.get(c)
        if name is None:
            buf.append(c)
            continue
        if buf:
            out.append(("text", "".join(buf)))
            buf = []
        out.append(("symbol", name))
    if buf:
        out.append(("text", "".join(buf)))
    return out


def winansi(text: str, replace: str | None = None) -> bytes:
    """`text` as WinAnsi bytes for a PDF string (not yet escaped). A character outside WinAnsi (a drawing symbol
    too: split those off with `runs`) raises `TextError`, or is written as `replace` (itself WinAnsi) where given."""
    out = bytearray()
    for c in text:
        hit = WINANSI.get(c)
        if hit is None:
            if replace is None:
                raise TextError(f"character {c!r} (U+{ord(c):04X}) is not in WinAnsiEncoding: Helvetica in the PDF "
                                f"cannot show it in {text!r}")
            out += winansi(replace)
            continue
        out.append(hit[0])
    return bytes(out)
