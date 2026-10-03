"""An example project, furniture: a pine bookcase, 1.6m tall. Two 18mm sides
run from the floor to the top; a bottom shelf raised 150mm off the floor,
three shelves and a top sit between them; a 6mm plywood back stops it
racking. A cord hole in the bottom shelf takes a lamp's cable.

Every board is its own part, so each has its own material, mass and cut
size, and the joints are named with the wood kit (`aicad skill
making-joints`; it was the woodwork-casework guide's, now deprecated):
- each shelf sits in a dado in each side, a third of the side deep
  (`wood.dado`, `wood.dado_depth`);
- the top sits in a rebate across each side's top end (`wood.rebate`);
- the back sits in a rebate along each side's back edge, half the side
  deep, and is glued and pinned to the back edge of every shelf.
Each board is sized to overlap the side by its joint's depth, and the kit
cuts the joint where they overlap. `height` is the one number the levels,
the sides and the back all follow. A bookcase this tall is anchored to the
wall at its top (not modelled).

    uv run aicad build parts/bookshelf.py --root examples/bookshelf"""
from itertools import product

from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, check, deg, joint, mm, no_interference
from aicad.kits import wood


class Side(Part):
    """A side, its thickness along x, its depth along y, floor to top."""

    material = "pine"
    board: Length = 18 * mm
    depth: Length = 300 * mm
    height: Length = 1600 * mm

    def build(self):
        self.panel = Box(self.board, self.depth, self.height)


class Shelf(Part):
    material = "pine"
    width: Length = 776 * mm
    depth: Length = 294 * mm
    thickness: Length = 18 * mm
    cord_hole: Length = 0 * mm  # 0: no cord hole
    cord_inset: Length = 30 * mm  # back edge to the hole's centre

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)  # the grain runs along x, the long way
        if self.cord_hole > 0 * mm:  # on top, v = +y is toward the back
            at = (0 * mm, self.depth / 2 - self.cord_inset)
            self.cord = Extrude(Sketch.circle(self.cord_hole / 2).on(self.board.top, offset=at), cut=True)


class BackPanel(Part):
    material = "plywood"
    width: Length = 762 * mm
    height: Length = 1450 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)  # modelled flat; its +y ends up vertical
        self.port("face", self.sheet.bottom)  # n -z, u -x, v +y


class Bookshelf(Assembly):
    width: Length = 780 * mm
    depth: Length = 300 * mm
    height: Length = 1600 * mm  # floor to the top of the top
    board: Length = 18 * mm
    back: Length = 6 * mm  # the back's plywood
    foot: Length = 150 * mm  # floor to the bottom shelf's underside
    SHELVES = 5  # the bottom shelf, three shelves and the top

    def undersides(self) -> list[Length]:
        gap = (self.height - self.foot - self.SHELVES * self.board) / (self.SHELVES - 1)
        return [self.foot + i * (gap + self.board) for i in range(self.SHELVES)]

    def build(self):
        x, span = self.width / 2 - self.board / 2, self.width - 2 * self.board
        dado, rebate = wood.dado_depth(self.board), wood.rebate_depth(self.board)  # 6mm and 9mm into a side
        self.left = Side(board=self.board, depth=self.depth, height=self.height).at(-x, 0 * mm)
        self.right = Side(board=self.board, depth=self.depth, height=self.height).at(x, 0 * mm, turn=180 * deg)
        self.levels = Datum.offsets(self.origin, self.undersides())
        boards = dict(depth=self.depth - self.back, thickness=self.board)  # the boards stop at the back
        in_front = (0 * mm, -self.back / 2)  # on a level, v is +y: toward the back
        housed = dict(width=span + 2 * dado, **boards)
        self.bottom = Shelf(cord_hole=35 * mm, **housed).on(self.levels[0], offset=in_front)
        self.shelves = Shelf(**housed).on(self.levels[1:4], offset=in_front)
        self.top = Shelf(width=span + 2 * rebate, **boards).on(self.levels[4], offset=in_front)
        self.back_plane = Datum.frame(at=(0 * mm, self.depth / 2 - self.back, 0 * mm), normal="+y")  # u -x, v +z
        self.back_panel = BackPanel(width=span + 2 * rebate, height=self.height - self.foot, thickness=self.back)
        joint(self.back_plane, self.back_panel.face, offset=(0 * mm, self.foot + (self.height - self.foot) / 2,
                                                           0 * mm))
        housing = "a fixed shelf is housed in a dado, so the side carries it and it braces the case"
        for (i, shelf), (hand, side) in product(enumerate([self.bottom, *self.shelves.instances]),
                                                [("l", self.left), ("r", self.right)]):
            setattr(self, f"dado_{i}{hand}", wood.dado(side, shelf, reason=housing))
        self.top_l = wood.rebate(self.left, self.top, reason="the top sits in a rebate across the side's end")
        self.top_r = wood.rebate(self.right, self.top, reason="the top sits in a rebate across the side's end")
        self.back_l = wood.rebate(self.left, self.back_panel, reason="the back sits in a rebate: it stops racking")
        self.back_r = wood.rebate(self.right, self.back_panel, reason="the back sits in a rebate: it stops racking")

    def checks(self):
        boards = [self.bottom, *self.shelves.instances, self.top, self.back_panel]
        for side in (self.left, self.right):
            for board in boards:
                yield no_interference(board, side)
        gap = self.undersides()[1] - self.undersides()[0] - self.board
        yield check("a shelf gap takes a 300mm book", gap >= 300 * mm)
        yield check("shelf span for books: 18mm pine up to about 750mm (typical)",
                    self.width - 2 * self.board <= 750 * mm)


__main_part__ = Bookshelf
