"""The sheet-goods rules the board lints, the framing kit's sheets and the fab pack's `boards.md` read
(`aicad.processes.board.kernel.board_lints`, `aicad.kits.framing.sheet`, `aicad.processes.timber.kernel.framing_measured`, `aicad.processes.board.kernel.fab_boards`), each on
its source: the sheets a merchant sells, the saw's kerf, how the pieces are nested on the sheets (a guillotine first
fit decreasing layout), and where a nail may go through a sheet into the member under it (Eurocode 5's panel-to-timber
spacings and the diaphragm rules' most). The products (plywood, OSB) and their thicknesses are the `timber` card's
(`aicad.cards.timber`).

EN 1995-1-1 is sold, not read (as `aicad.processes.timber.framing_rules` says): its sheathing rules here are the ones the design
guides summarise, each labelled `typical`. A project's engineer replaces them.

**Nesting** (`nest`). Each piece is a rectangle, `length` along its grain (a kit `Board`'s own length) by `width`; a
piece that `turns` may be cut with its length across the sheet. Pieces go largest first; each takes the first free
rectangle of the first sheet it fits, at that rectangle's corner, and the rest of the rectangle is split in two by
one straight cut through it (a guillotine cut: what a panel saw or a track saw makes), the kerf between the piece and
each part. A piece no open sheet holds opens a new sheet of the largest size that holds it; at the end each sheet is
bought as the smallest size sold that holds its layout. Every placed piece lies inside its sheet, at least `kerf`
from every other (along x or along y), and a piece too big for every size is left out, unplaced.

Pure Python: never imports OCP or `aicad.kernel`."""
import math
from dataclasses import dataclass, field

from aicad.cards._core import Source
from aicad.processes.timber.framing_rules import ALONG, EDGE, END, clip, inset

SHEETS_SOLD = Source("the sheet sizes UK and European merchants sell", "2440 x 1220mm (8 x 4ft, the imperial "
                     "module) and 2400 x 1200mm (the metric one) for plywood, OSB and MDF", "typical",
                     note="merchants' listings (Jewson's, Travis Perkins' and Wickes' sheet materials), remembered: "
                          "the cloud environment could not open them; a T&G flooring board (2397 x 597mm) and a "
                          "cladding product's own sizes go in [board] sheets")
KERF_SOURCE = Source("a panel saw's or a track saw's kerf", "about 3mm (a 2.2 to 3.2mm blade)", "typical",
                     note="the common saw blades' widths; a CNC router's cutter is wider: set [board] kerf")
EC5_SHEATHING = Source("EN 1995-1-1:2004 (Eurocode 5) 8.3.1.3 and 10.8, nailed panel-to-timber connections and "
                       "diaphragms", "8.3.1.3: the spacings of a nail through a panel into timber are table 8.2's times "
                       "0.85; in plywood a nail at least 3d from an unloaded edge ((3 + 4 sin a)d from a loaded one); "
                       "the pointside penetration at least 8d (8.3.1.2); 10.8 (execution): nails along a sheet's edges "
                       "at most 150mm apart, on the intermediate supports at most 300mm", "typical",
                       note="the standard is sold, not read: as the design guides (TRADA's and the Structural Timber "
                            "Association's sheathing notes) summarise it, remembered: the cloud environment could not "
                            "open them. aicad reads each edge as unloaded (3d), takes plywood's 3d for OSB and MDF too, "
                            "and in the member the timber's own unloaded edge and end (5d, 10d: framing_rules)")
NEST = Source("aicad's sheet cut list", "pieces nested largest first on the sheets sold, each in the first free "
              "rectangle it fits, the rest split by one guillotine cut with a saw kerf between; each sheet bought as "
              "the smallest size that holds its layout", "typical",
              note="a design choice: first fit decreasing, as the timber cut list lays out lengths "
                   "(framing_rules.lay_out), in two dimensions; a guillotine layout is what a panel saw can cut")

SHEETS = ((2440.0, 1220.0), (2400.0, 1200.0))  # mm, (length, width): the sizes sold (`SHEETS_SOLD`)
KERF = 3.0  # mm between pieces on a sheet (`KERF_SOURCE`)

PANEL_EDGE = 3.0  # d: a nail from a sheet's unloaded edge (`EC5_SHEATHING`)
PANEL_FACTOR = 0.85  # of table 8.2's spacings, for a nail through a panel into timber
EDGE_MOST = 150.0  # mm: the most between nails along a sheet's edge (`EC5_SHEATHING`, 10.8)
FIELD_MOST = 300.0  # mm: on an intermediate support
PARALLEL = math.cos(math.radians(10))  # an outline edge within 10deg of a contact's strip runs along it


# --- the sheets sold ----------------------------------------------------------------------------------------------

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


def _place(sheet: Laid, p: Piece, kerf: float) -> bool:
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


def nest(pieces: list, sizes=SHEETS, kerf: float = KERF) -> tuple[list, list]:
    """`pieces` (`Piece`s) nested on sheets of `sizes` (`(length, width)` pairs, mm, any order) with `kerf` (mm)
    between pieces (`NEST`): `(sheets, unplaced)`, each sheet a `Laid` bought as the smallest size that holds its
    layout, `unplaced` the pieces no size holds. A piece's place is its corner and its size on the sheet."""
    sizes = sizes_of(sizes)
    sheets: list = []
    unplaced = []
    for p in sorted(pieces, key=lambda q: (-q.area, -max(q.length, q.width))):
        if any(_place(s, p, kerf) for s in sheets):
            continue
        size = next((s for s in sizes if fits_sheet(p.length, p.width, p.turns, s)), None)
        if size is None:
            unplaced.append(p)
            continue
        sheet = Laid(size, [], [(0.0, 0.0, size[0], size[1])])
        _place(sheet, p, kerf)
        sheets.append(sheet)
    for sheet in sheets:  # bought as the smallest size that holds what it carries
        ex, ey = _extent(sheet)
        least = min((s for s in sizes if ex <= s[0] + 1e-9 and ey <= s[1] + 1e-9), key=lambda s: (s[0] * s[1], s[0]))
        if least != sheet.size:
            sheet.size, sheet.free = least, _clipped(sheet.free, least)
    return sheets, unplaced


# --- a sheet nailed to the member under it ---------------------------------------------------------------------------

def on_outline(p: tuple, q: tuple, outline: list, tol: float = 0.05) -> bool:
    """Whether the segment p-q (2D) lies on an edge of the convex `outline`."""
    for i, a in enumerate(outline):
        b = outline[(i + 1) % len(outline)]
        ex, ey = b[0] - a[0], b[1] - a[1]
        n = math.hypot(ex, ey)
        if n < 1e-9:
            continue
        if all(abs((c[0] - a[0]) * ey - (c[1] - a[1]) * ex) / n <= tol for c in (p, q)):
            return True
    return False


def clip_to(poly: list, outline: list) -> list:
    """Convex `poly` clipped to convex counter-clockwise `outline`."""
    out = list(poly)
    for i, a in enumerate(outline):
        b = outline[(i + 1) % len(outline)]
        inward = (-(b[1] - a[1]), b[0] - a[0])
        out = clip(out, inward, inward[0] * a[0] + inward[1] * a[1])
        if not out:
            break
    return out


@dataclass(frozen=True)
class NailRow:
    """A row of nails along a sheet's contact with the member under it: `usable` (mm, along the member, inside the
    distances), `edge` (the sheet's edge lies on the member: `EDGE_MOST` apart, else `FIELD_MOST`), `most` and
    `least` the spacings allowed (mm), `fewest` and `room` the fewest nails that keep within `most` and the most
    that keep `least` apart; `fewest` 0 when no nail fits at all."""

    usable: float
    edge: bool
    most: float
    least: float
    fewest: int
    room: int


def nail_row(poly: list, along: tuple, outline: list, d: float) -> NailRow:
    """The row of `d` mm nails a sheet's contact `poly` (convex, counter-clockwise, in the sheet's face: its own
    `(z, x)`) holds along the member's grain `along` (a unit 2D direction in the same axes); `outline` the sheet's
    (convex, counter-clockwise). Each nail lies `PANEL_EDGE` d from the sheet's edges, and in the member `EDGE` d
    from its sides and `END` d from its ends (`framing_rules`, unloaded), `PANEL_FACTOR` x table 8.2's along-grain
    spacing apart at least (`EC5_SHEATHING`)."""
    edge = False

    def distance(p, q) -> float:
        nonlocal edge
        if on_outline(p, q, outline):
            n = math.hypot(q[0] - p[0], q[1] - p[1])
            if n > 1e-9 and abs((q[0] - p[0]) * along[0] + (q[1] - p[1]) * along[1]) / n >= PARALLEL:
                edge = True  # the sheet's edge runs along the member: it lands on it
            return PANEL_EDGE * d
        n = math.hypot(q[0] - p[0], q[1] - p[1])
        lengthwise = n > 1e-9 and abs((q[0] - p[0]) * along[0] + (q[1] - p[1]) * along[1]) / n >= PARALLEL
        return (EDGE if lengthwise else END) * d

    inner = inset(poly, distance)
    most = EDGE_MOST if edge else FIELD_MOST
    least = PANEL_FACTOR * ALONG * d
    if not inner:
        return NailRow(0.0, edge, most, least, 0, 0)
    reach = [p[0] * along[0] + p[1] * along[1] for p in inner]
    usable = max(reach) - min(reach)
    room = int(math.floor(usable / least + 1e-9)) + 1
    fewest = 1 if room == 1 else math.ceil(usable / most - 1e-9) + 1  # one nail where two can't be spaced
    return NailRow(usable, edge, most, least, fewest, room)
