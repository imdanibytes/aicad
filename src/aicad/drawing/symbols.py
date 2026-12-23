"""The drawing symbols as path data (M9 spec §5, Decision 3): ⌴, ⌵ and ↧ are in no base-14 PDF font nor in Pillow's
bundled one, so every writer draws them, and ⌀ and □ with them, from these paths, the same way.

A symbol is drawn in units of the text height h (the capital height, ISO 3098-0's h), its box `[0, width] x [0,
height]` with the text's baseline at y = 0: the text symbols are one h tall, the projection symbols two. `SymbolPaths`
holds `lines` (open or closed polylines of `(x, y)`), `circles` (`(cx, cy, r)`), `fills` (closed polygons drawn
filled, the depth arrow's head) and `centre` (chain lines); `scaled(h, x, y)` maps it onto the sheet.

- ⌀ diameter (ISO 129-1 §6.2's ⌀): a circle with a stroke at 75° through it.
- ⌴ counterbore, ⌵ countersink (90°) and ↧ depth: ISO 129-1's indication of holes, ASME Y14.5's shapes; the depth
  symbol is ASME's arrow down onto a bar (the Unicode glyph draws its bar on top).
- □ square (ISO 129-1 §6.2).
- ISO 1101's characteristics, in the proportions its Annex F draws: ⌖ position, ⌓ profile of a surface, ⊥
  perpendicularity, ∥ parallelism, ∠ angularity, ⏥ flatness, ⌭ cylindricity, ⌰ total run-out; Ⓜ (maximum material)
  and Ⓐ (the axis, not the surface the leader meets).
- │ a tolerance frame's or a datum's upright: a text from one to another stands in a ruled frame (`drawing.paint`).
- → arrow: the wiring diagram's destination (W5), in no base-14 font's WinAnsi either.
- `dot`: a leader's end on a part (ISO 128-22, the assembly drawing's balloons, spec §12), a filled disc.
- The first- and third-angle projection symbols (ISO 5456-2 §5): a truncated cone's front view (a trapezoid, its
  large end H = 2h, its small end h, its length 2h) and its end view (circles of H and h), h apart, on one centre
  line. First angle: the end view on the right; third angle: on the left. The trapezoid's length and the gap are
  the common rendering of the standard's figure (its proportions h and H as the standard gives them).

Pure Python."""
import math
from dataclasses import dataclass

Point = tuple[float, float]


@dataclass(frozen=True)
class SymbolPaths:
    """One symbol's paths in its box `[0, width] x [0, height]` (see the module docstring)."""

    name: str
    width: float
    height: float
    lines: tuple[tuple[Point, ...], ...] = ()
    circles: tuple[tuple[float, float, float], ...] = ()
    fills: tuple[tuple[Point, ...], ...] = ()
    centre: tuple[tuple[Point, ...], ...] = ()

    def scaled(self, h: float, x: float = 0.0, y: float = 0.0) -> "SymbolPaths":
        """This symbol at text height `h`, its box's lower left at `(x, y)` (the baseline's start)."""
        def pts(path):
            return tuple((round(x + px * h, 9), round(y + py * h, 9)) for px, py in path)
        return SymbolPaths(self.name, self.width * h, self.height * h, tuple(pts(p) for p in self.lines),
                      tuple((round(x + cx * h, 9), round(y + cy * h, 9), round(r * h, 9)) for cx, cy, r in self.circles),
                      tuple(pts(p) for p in self.fills), tuple(pts(p) for p in self.centre))

    def points(self):
        """Every point the symbol reaches: its paths' vertices and its circles' extreme points."""
        for path in (*self.lines, *self.fills, *self.centre):
            yield from path
        for cx, cy, r in self.circles:
            yield from ((cx - r, cy), (cx + r, cy), (cx, cy - r), (cx, cy + r))


def _stroke(angle_deg: float, cx: float, cy: float, half: float) -> tuple[Point, Point]:
    a = math.radians(angle_deg)
    dx, dy = half * math.cos(a), half * math.sin(a)
    return (cx - dx, cy - dy), (cx + dx, cy + dy)


def _projection(first: bool) -> SymbolPaths:
    """ISO 5456-2's symbol: the trapezoid (large end 2, small end 1, length 2) and the circles (diameters 2 and 1),
    1 apart, in units of h; the end view sits beside the front view's small end (third angle) or its large end
    (first angle), so it shows both circles."""
    gap, length = 1.0, 2.0
    width, cy = 2 + gap + length + 0.5, 1.0  # 0.5: the centre line runs h/4 past each view
    if first:   # front view on the left, its small end facing left; end view on the right
        tx, ex = 0.25, 0.25 + length + gap + 1.0
        trap = ((tx, cy - 0.5), (tx + length, cy - 1.0), (tx + length, cy + 1.0), (tx, cy + 0.5), (tx, cy - 0.5))
    else:       # end view on the left; front view on the right, its small end facing the end view
        ex, tx = 0.25 + 1.0, 0.25 + 2.0 + gap
        trap = ((tx, cy - 0.5), (tx + length, cy - 1.0), (tx + length, cy + 1.0), (tx, cy + 0.5), (tx, cy - 0.5))
    return SymbolPaths("first-angle" if first else "third-angle", width, 2.0, lines=(trap,),
                  circles=((ex, cy, 1.0), (ex, cy, 0.5)), centre=(((0.0, cy), (width, cy)), ((ex, 0.0), (ex, 2.0))))


def _round(cx: float, cy: float, r: float, start: float, end: float, n: int = 24) -> tuple:
    """An arc from `start` to `end` degrees as a polyline."""
    return tuple((cx + r * math.cos(math.radians(start + (end - start) * k / n)),
                  cy + r * math.sin(math.radians(start + (end - start) * k / n))) for k in range(n + 1))


def _barbed(x0: float, y0: float, x1: float, y1: float) -> tuple:
    """A filled arrowhead at `(x1, y1)`, coming from `(x0, y0)`."""
    n = math.hypot(x1 - x0, y1 - y0)
    u, v = (x1 - x0) / n * 0.3, (y1 - y0) / n * 0.3
    return ((x1, y1), (x1 - u - v * 0.3, y1 - v + u * 0.3), (x1 - u + v * 0.3, y1 - v - u * 0.3), (x1, y1))


SYMBOLS = {
    "position": SymbolPaths("position", 1.0, 1.0, lines=(((0.0, 0.5), (1.0, 0.5)), ((0.5, 0.0), (0.5, 1.0))),
                            circles=((0.5, 0.5, 0.32),)),
    "profile": SymbolPaths("profile", 1.1, 1.0, lines=((*_round(0.55, 0.25, 0.5, 0, 180), (1.05, 0.25)),)),
    "perpendicular": SymbolPaths("perpendicular", 1.0, 1.0, lines=(((0.05, 0.05), (0.95, 0.05)), ((0.5, 0.05), (0.5, 0.95)))),
    "parallel": SymbolPaths("parallel", 0.9, 1.0, lines=(((0.05, 0.05), (0.5, 0.95)), ((0.4, 0.05), (0.85, 0.95)))),
    "angular": SymbolPaths("angular", 1.0, 1.0, lines=(((0.95, 0.8), (0.05, 0.1), (0.95, 0.1)),)),
    "flat": SymbolPaths("flat", 1.2, 1.0, lines=(((0.05, 0.2), (0.8, 0.2), (1.15, 0.8), (0.4, 0.8), (0.05, 0.2)),)),
    "round": SymbolPaths("round", 1.2, 1.0, lines=(((0.05, 0.05), (0.45, 0.95)), ((0.75, 0.05), (1.15, 0.95))),
                         circles=((0.6, 0.5, 0.3),)),
    "runout": SymbolPaths("runout", 1.3, 1.0, lines=(((0.05, 0.05), (0.55, 0.95)), ((0.6, 0.05), (1.1, 0.95)),
                                                     ((0.05, 0.05), (0.6, 0.05))),
                          fills=(_barbed(0.05, 0.05, 0.55, 0.95), _barbed(0.6, 0.05, 1.1, 0.95))),
    "maximum": SymbolPaths("maximum", 1.1, 1.0, lines=(((0.32, 0.25), (0.32, 0.75), (0.55, 0.4), (0.78, 0.75), (0.78, 0.25)),),
                           circles=((0.55, 0.5, 0.5),)),
    "axis": SymbolPaths("axis", 1.1, 1.0, lines=(((0.33, 0.25), (0.55, 0.78), (0.77, 0.25)), ((0.41, 0.43), (0.69, 0.43))),
                        circles=((0.55, 0.5, 0.5),)),
    "upright": SymbolPaths("upright", 0.2, 1.0, lines=(((0.1, 0.0), (0.1, 1.0)),)),
    "diameter": SymbolPaths("diameter", 1.0, 1.0, lines=(_stroke(75, 0.5, 0.5, 0.5 / math.sin(math.radians(75))),),
                       circles=((0.5, 0.5, 0.4),)),
    "counterbore": SymbolPaths("counterbore", 1.0, 1.0, lines=(((0.1, 0.8), (0.1, 0.1), (0.9, 0.1), (0.9, 0.8)),)),
    "countersink": SymbolPaths("countersink", 1.0, 1.0, lines=(((0.1, 0.8), (0.5, 0.4), (0.9, 0.8)),)),
    "depth": SymbolPaths("depth", 0.8, 1.0, lines=(((0.4, 1.0), (0.4, 0.3)), ((0.1, 0.0), (0.7, 0.0))),
                    fills=(((0.4, 0.0), (0.4 - 0.3 * math.tan(math.radians(15)), 0.3),
                            (0.4 + 0.3 * math.tan(math.radians(15)), 0.3), (0.4, 0.0)),)),
    "square": SymbolPaths("square", 1.0, 1.0, lines=(((0.1, 0.1), (0.9, 0.1), (0.9, 0.9), (0.1, 0.9), (0.1, 0.1)),)),
    "first-angle": _projection(True),
    "third-angle": _projection(False),
    # W5's wiring diagram: a destination's arrow (→), its shaft at the text's middle and its head filled
    "arrow": SymbolPaths("arrow", 1.2, 1.0, lines=(((0.05, 0.5), (0.85, 0.5)),),
                    fills=(((1.15, 0.5), (0.75, 0.72), (0.75, 0.28), (1.15, 0.5)),)),
    # a leader's end on a part (ISO 6433, ISO 128-22's dot): a filled disc one h across (a 16-gon in its circle)
    "dot": SymbolPaths("dot", 1.0, 1.0, circles=((0.5, 0.5, 0.5),), fills=(tuple((round(0.5 + 0.5 * math.cos(math.pi * k / 8), 9),
                                                  round(0.5 + 0.5 * math.sin(math.pi * k / 8), 9))
                                                 for k in range(17)),)),
}
# The characters a text may carry for a symbol; writers split texts on them and draw the paths
SYMBOL_CHARS = {"⌀": "diameter", "⌴": "counterbore", "⌵": "countersink", "↧": "depth", "□": "square", "→": "arrow",
                "⌖": "position", "⌓": "profile", "⊥": "perpendicular", "∥": "parallel", "∠": "angular", "⏥": "flat",
                "⌭": "round", "⌰": "runout", "Ⓜ": "maximum", "Ⓐ": "axis", "│": "upright"}
FRAMED = (-0.4, 1.4)  # how far a framed text's rules lie below and above its baseline, in h
GAP = 0.15  # h of space a writer leaves after a symbol in a text, so `⌀8` does not touch


def symbol(name: str, h: float = 1.0, x: float = 0.0, y: float = 0.0) -> SymbolPaths:
    """The symbol `name` (a `SYMBOLS` key, or a `SYMBOL_CHARS` character) at text height `h`, placed at `(x, y)`."""
    return SYMBOLS[SYMBOL_CHARS.get(name, name)].scaled(h, x, y)


def advance(char: str) -> float | None:
    """The advance of a symbol character in h (its width plus `GAP`), or None for any other character."""
    name = SYMBOL_CHARS.get(char)
    return None if name is None else SYMBOLS[name].width + GAP
