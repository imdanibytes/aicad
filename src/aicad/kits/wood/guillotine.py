"""Guillotine nesting: rectangular pieces laid out on the stock sheets or boards sold, the fewest it can, each cut
from its sheet by straight cuts (a panel saw's or a track saw's), a saw kerf between them. The framing kit's sheet
goods (`boards.md`) and the wood kit's cut list (`aicad.kits.wood.wood_layout`) nest on it.

**Nesting** (`nest`). Each piece is a rectangle, `length` along its grain (a kit `Board`'s own length) by `width`; a
piece that `turns` may be cut with its length across the sheet. Pieces go largest first; each takes the first free
rectangle of the first sheet it fits, at that rectangle's corner, and the rest of the rectangle is split in two by
one straight cut through it (a guillotine cut: what a panel saw or a track saw makes), the kerf between the piece and
each part. A piece no open sheet holds opens a new sheet of the largest size that holds it; at the end each sheet is
bought as the smallest size sold that holds its layout. Every placed piece lies inside its sheet, at least `kerf`
from every other (along x or along y), and a piece too big for every size is left out, unplaced.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.cards._core import Source

NEST = Source("aicad's sheet cut list", "pieces nested largest first on the sheets sold, each in the first free "
              "rectangle it fits, the rest split by one guillotine cut with a saw kerf between; each sheet bought as "
              "the smallest size that holds its layout", "typical",
              note="a design choice: first fit decreasing, as the timber cut list lays out lengths "
                   "(framing_rules.lay_out), in two dimensions; a guillotine layout is what a panel saw can cut")


def sizes_of(sizes) -> tuple:
    """`sizes` (pairs of mm, either order) as `(length, width)` pairs, the longer first, largest area first, each
    once."""
    out = []
    for a, b in sizes:
        s = (float(max(a, b)), float(min(a, b)))
        if s not in out:
            out.append(s)
    return tuple(sorted(out, key=lambda s: (-s[0] * s[1], -s[0])))


def fits_sheet(length: float, width: float, turns: bool, size: tuple) -> bool:
    """Whether a `length` x `width` piece fits a sheet of `size` (`(length, width)`), turned across it if `turns`."""
    L, W = size
    return (length <= L + 1e-9 and width <= W + 1e-9) or (turns and length <= W + 1e-9 and width <= L + 1e-9)


# --- nesting --------------------------------------------------------------------------------------------------------

@dataclass(frozen=True)
class Piece:
    """A piece to cut: `key` names it (a BOM id and part), `length` along its grain by `width` (mm); `turns`: it may be
    cut with its length across the sheet."""

    key: object
    length: float
    width: float
    turns: bool = True

    @property
    def area(self) -> float:
        return self.length * self.width


@dataclass(frozen=True)
class PlacedPiece:
    """A piece on a sheet: its corner (`x` along the sheet's length, `y` across it, mm) and its size on the sheet
    (`dx`, `dy`); `turned`: its length runs across the sheet."""

    piece: Piece
    x: float
    y: float
    dx: float
    dy: float
    turned: bool


@dataclass
class Laid:
    """One sheet bought: its `size` (`(length, width)`), the pieces `placed` on it and the `free` rectangles left
    (`(x, y, dx, dy)` each, inside the sheet)."""

    size: tuple
    placed: list = field(default_factory=list)
    free: list = field(default_factory=list)

    @property
    def used(self) -> float:
        return sum(p.piece.area for p in self.placed)

    @property
    def offcut(self) -> float:
        """The sheet's area (mm²) not in a piece: kerf and offcut."""
        return self.size[0] * self.size[1] - self.used

    @property
    def yield_(self) -> float:
        """The share of the sheet in its pieces, 0 to 1."""
        return self.used / (self.size[0] * self.size[1])

    @property
    def largest_offcut(self) -> tuple:
        """`(dx, dy)` of the largest free rectangle left (mm), `(0, 0)` with none."""
        best = max(self.free, key=lambda r: (r[2] * r[3], r[2]), default=None)
        return (best[2], best[3]) if best is not None else (0.0, 0.0)


def _split(free: tuple, dx: float, dy: float, kerf: float) -> list:
    """The free rectangle `free` less a `dx` x `dy` piece at its corner, cut in two by one guillotine cut: along the
    side that leaves the larger offcut whole (`x` right of the piece the full height when more is left there)."""
    fx, fy, fw, fh = free
    rw, rh = fw - dx - kerf, fh - dy - kerf  # what is left beyond the piece and its kerf
    if fw - dx >= fh - dy:  # cut across first: the strip right of the piece is the free rectangle's full height
        parts = [(fx + dx + kerf, fy, rw, fh), (fx, fy + dy + kerf, dx, rh)]
    else:  # cut along first: the strip above the piece is its full width
        parts = [(fx + dx + kerf, fy, rw, dy), (fx, fy + dy + kerf, fw, rh)]
    return [r for r in parts if r[2] > 1e-9 and r[3] > 1e-9]


def _orients(p: Piece) -> list:
    """`(dx, dy, turned)`: the piece along the sheet, then across it if it turns (and is not square)."""
    out = [(p.length, p.width, False)]
    if p.turns and abs(p.length - p.width) > 1e-9:
        out.append((p.width, p.length, True))
    return out


def place(sheet: Laid, p: Piece, kerf: float) -> bool:
    """Put `p` in the first free rectangle of `sheet` it fits (along the sheet, else turned when it turns), the rest
    of the rectangle split by one guillotine cut with `kerf`; False when none holds it."""
    for i, free in enumerate(sheet.free):
        for dx, dy, turned in _orients(p):
            if dx <= free[2] + 1e-9 and dy <= free[3] + 1e-9:
                sheet.placed.append(PlacedPiece(p, free[0], free[1], dx, dy, turned))
                sheet.free[i:i + 1] = _split(free, dx, dy, kerf)
                sheet.free.sort(key=lambda r: (r[1], r[0]))  # lowest, then leftmost first
                return True
    return False


def _extent(sheet: Laid) -> tuple:
    return (max(p.x + p.dx for p in sheet.placed), max(p.y + p.dy for p in sheet.placed))


def _clipped(free: list, size: tuple) -> list:
    out = []
    for x, y, dx, dy in free:
        dx, dy = min(x + dx, size[0]) - x, min(y + dy, size[1]) - y
        if dx > 1e-9 and dy > 1e-9:
            out.append((x, y, dx, dy))
    return out


def nest(pieces: list, sizes, kerf: float) -> tuple[list, list]:
    """`pieces` (`Piece`s) nested on sheets of `sizes` (`(length, width)` pairs, mm, any order) with `kerf` (mm)
    between pieces (`NEST`): `(sheets, unplaced)`, each sheet a `Laid` bought as the smallest size that holds its
    layout, `unplaced` the pieces no size holds. A piece's place is its corner and its size on the sheet."""
    sizes = sizes_of(sizes)
    sheets: list = []
    unplaced = []
    for p in sorted(pieces, key=lambda q: (-q.area, -max(q.length, q.width))):
        if any(place(s, p, kerf) for s in sheets):
            continue
        size = next((s for s in sizes if fits_sheet(p.length, p.width, p.turns, s)), None)
        if size is None:
            unplaced.append(p)
            continue
        sheet = Laid(size, [], [(0.0, 0.0, size[0], size[1])])
        place(sheet, p, kerf)
        sheets.append(sheet)
    for sheet in sheets:  # bought as the smallest size that holds what it carries
        ex, ey = _extent(sheet)
        least = min((s for s in sizes if ex <= s[0] + 1e-9 and ey <= s[1] + 1e-9), key=lambda s: (s[0] * s[1], s[0]))
        if least != sheet.size:
            sheet.size, sheet.free = least, _clipped(sheet.free, least)
    return sheets, unplaced
