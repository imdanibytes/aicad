"""The solid-wood cut list's layout (`aicad.processes.wood.kernel.fab_wood`): every wood part's rough blank laid out on the boards a
yard sells, the fewest boards it can, per species and quarter, with a saw kerf between blanks.

**Blanks.** A part glued up from `boards` boards gives one blank per board (its rough width, `board_widths` or an
equal share, plus the width allowance, by its rough length), a part of one board one blank; each blank's grain runs
along its length, and so along the board's: a blank is never turned.

**Packing** (`lay_out`): first fit decreasing guillotine packing, `aicad.processes.board.board_rules.nest`'s (the sheet goods'), with
`turns` off. Blanks go largest first; each takes the first free rectangle of the first board it fits, and the rest of
the rectangle is split by one straight cut (a rip or a crosscut), the kerf between. A blank no open board holds opens a
new board of the largest size sold. Boards already bought (`offcuts`: a thicker quarter's of the same species, the
cut list's choice) take what one-board blanks fit their free rectangles first, planed down. Each board is then bought as the smallest size sold that holds its blanks, laid
out again on that size alone where its own layout does not fit it. Every blank lies inside its board, at least `kerf`
from every other (along the board or across it); one longer or wider than every board sold is left out, unplaced.

**Glue-ups.** A glued-up panel's blanks are taken in sequence from one board where they fit, so the grain and colour
run on across the panel: its blanks are grouped, in order, into blocks of consecutive blanks laid end to end along a
board (and, when the board is wide enough, in rows across it), each block as large as one board sold holds, and each
block is packed as one piece. A panel whose blanks are all in one block is `matched`; else the layout names the board
each came from.

Pure Python: never imports OCP or `aicad.kernel`."""
from dataclasses import dataclass, field

from aicad.processes.board import board_rules
from aicad.processes.board.board_rules import Piece, nest, sizes_of


@dataclass(frozen=True)
class Blank:
    """A rough blank to cut: `key` names it (its BOM id and part), `label` is drawn on the layout, `length` along its
    grain by `width` (mm); `panel` is the glue-up it is a board of (None: one board) and `index` its place across it
    (0 first)."""

    key: object
    label: str
    length: float
    width: float
    panel: object = None
    index: int = 0

    @property
    def area(self) -> float:
        return self.length * self.width


@dataclass(frozen=True)
class BlankCut:
    """A blank on a board: its corner, `x` along the board from its end and `y` across it from its edge (mm)."""

    blank: Blank
    x: float
    y: float


@dataclass
class BoughtBoard:
    """One board bought: its `length` and `width` (mm) and the blanks `cut` from it; `free`, the rectangles left
    (`(x, y, dx, dy)`)."""

    length: float
    width: float
    cuts: list = field(default_factory=list)
    free: list = field(default_factory=list)

    @property
    def area(self) -> float:
        return self.length * self.width

    @property
    def used(self) -> float:
        return sum(c.blank.area for c in self.cuts)

    @property
    def yield_(self) -> float:
        """The share of the board's face in its blanks, 0 to 1."""
        return self.used / self.area if self.area else 0.0


@dataclass
class BoardLayout:
    """The boards a set of blanks is cut from, and the blanks no board sold holds (`unplaced`)."""

    boards: list
    unplaced: list

    def board_of(self) -> dict:
        """Each placed blank's board, by its index in `boards`: `{blank: i}`."""
        return {c.blank: i for i, b in enumerate(self.boards) for c in b.cuts}

    def panels(self) -> dict:
        """Each glue-up's boards in order: `{panel: [board index, or None when unplaced, for each blank]}`."""
        where = self.board_of()
        out: dict = {}
        blanks = [c.blank for b in self.boards for c in b.cuts] + list(self.unplaced)
        for blank in sorted((b for b in blanks if b.panel is not None), key=lambda b: b.index):
            out.setdefault(blank.panel, []).append(where.get(blank))
        return out

    def matched(self, panel) -> bool:
        """Whether every blank of `panel` is cut from one board."""
        boards = self.panels().get(panel, [])
        return bool(boards) and None not in boards and len(set(boards)) == 1


@dataclass(frozen=True)
class _Block:
    """Consecutive blanks of one glue-up packed as one piece: `blanks` in order, `along` of them end to end in each
    row, the rows across the board."""

    blanks: tuple
    along: int

    def rows(self) -> list:
        return [self.blanks[i:i + self.along] for i in range(0, len(self.blanks), self.along)]

    def size(self, kerf: float) -> tuple:
        rows = self.rows()
        length = max(sum(b.length for b in r) + kerf * (len(r) - 1) for r in rows)
        width = sum(max(b.width for b in r) for r in rows) + kerf * (len(rows) - 1)
        return length, width

    def cuts(self, x: float, y: float, kerf: float) -> list:
        out = []
        for r in self.rows():
            cx = x
            for b in r:
                out.append(BlankCut(b, cx, y))
                cx += b.length + kerf
            y += max(b.width for b in r) + kerf
        return out


def _fits(size: tuple, sizes: tuple) -> bool:
    return any(size[0] <= s[0] + 1e-9 and size[1] <= s[1] + 1e-9 for s in sizes)


def _blocks(strips: list, sizes: tuple, kerf: float) -> list:
    """A glue-up's blanks (in order) as blocks of consecutive blanks, each the largest one board of `sizes` holds:
    `k` blanks end to end, or in rows of `along` (every row full) across the board."""
    out, i = [], 0
    while i < len(strips):
        for k in range(len(strips) - i, 0, -1):
            run = tuple(strips[i:i + k])
            block = next((_Block(run, along) for along in range(k, 0, -1) if k % along == 0
                          and _fits(_Block(run, along).size(kerf), sizes)), None)
            if block is not None or k == 1:
                out.append(block or _Block(run, 1))
                i += k
                break
    return out


def _nest(blocks: list, sizes: tuple, kerf: float) -> tuple:
    pieces = [Piece(b, *b.size(kerf), turns=False) for b in blocks]
    return nest(pieces, sizes, kerf)


def _onto(blocks: list, offcuts, kerf: float) -> list:
    """Each one-blank block that fits a free rectangle of a board of `offcuts`, largest first, cut from the first it
    fits (the board's `cuts` and `free` updated); the blocks left."""
    rest = []
    for block in sorted(blocks, key=lambda b: -b.blanks[0].area):
        blank = block.blanks[0]
        for board in offcuts:
            laid = board_rules.Laid((board.length, board.width), [], list(board.free))
            if board_rules._place(laid, Piece(block, blank.length, blank.width, turns=False), kerf):
                p = laid.placed[-1]
                board.cuts += block.cuts(p.x, p.y, kerf)
                board.free = laid.free
                break
        else:
            rest.append(block)
    return rest


def lay_out(blanks: list, sizes, kerf: float = board_rules.KERF, offcuts=()) -> BoardLayout:
    """`blanks` (`Blank`s, of one species and quarter) laid out on boards of `sizes` (`(length, width)` pairs, mm,
    either order) with `kerf` (mm) between blanks: first fit decreasing guillotine packing, a glue-up's blanks in
    sequence from one board where they fit, each board the smallest size sold that holds its blanks (see the module).
    `offcuts`: `BoughtBoard`s already bought, whose free rectangles take what one-board blanks fit first (each changed in
    place); `boards` lists only the new ones."""
    sizes = sizes_of(sizes)
    panels: dict = {}
    blocks = []
    for b in blanks:
        if b.panel is None:
            blocks.append(_Block((b,), 1))
        else:
            panels.setdefault(b.panel, []).append(b)
    if offcuts:
        blocks = _onto(blocks, offcuts, kerf)
    for strips in panels.values():
        blocks += _blocks(sorted(strips, key=lambda b: b.index), sizes, kerf)
    sheets, unplaced = _nest(blocks, sizes, kerf)
    boards = []
    by_area = sorted(sizes, key=lambda s: (s[0] * s[1], s[0]))
    for sheet in sheets:  # each on the smallest size that holds its blocks, laid out again where it must be
        best = sheet
        for size in by_area:
            if size[0] * size[1] >= sheet.size[0] * sheet.size[1] - 1e-9:
                break
            again, left = _nest([p.piece.key for p in sheet.placed], (size,), kerf)
            if len(again) == 1 and not left:
                best = again[0]
                break
        board = BoughtBoard(best.size[0], best.size[1], free=list(best.free))
        for p in best.placed:
            board.cuts += p.piece.key.cuts(p.x, p.y, kerf)
        boards.append(board)
    return BoardLayout(boards, [b for p in unplaced for b in p.key.blanks])


def overlaps(a: BlankCut, b: BlankCut, kerf: float) -> bool:
    """Whether two cuts on one board come closer than `kerf` both along the board and across it."""
    tol = 1e-6
    apart_x = a.x + a.blank.length + kerf <= b.x + tol or b.x + b.blank.length + kerf <= a.x + tol
    apart_y = a.y + a.blank.width + kerf <= b.y + tol or b.y + b.blank.width + kerf <= a.y + tol
    return not (apart_x or apart_y)


__all__ = ["Blank", "BoughtBoard", "BlankCut", "BoardLayout", "lay_out", "overlaps"]
