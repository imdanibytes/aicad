"""An oak bookcase, 1200 tall, 800 wide, 280 deep: two sides floor to top, four
shelves (the top one is the top) housed in the sides, a 6mm plywood back in a
rebate along each side's back edge, and a 40mm cord hole in the bottom shelf.

The sides stand square on the floor, the shelves are glued in dados and the
back keeps the case from racking, so it does not wobble."""
from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, check, deg, gap, joint, mm, no_interference

SHELVES = 4
BOARD = 22 * mm


def shelf_levels(height, kick, board):
    """The undersides of the shelves: the first at `kick`, the last (the top) at height - board."""
    pitch = (height - board - kick) / (SHELVES - 1)
    return [kick + i * pitch for i in range(SHELVES)]


class Side(Part):
    """The left side, inner face +x, back edge +y; `RightSide` is its mirror image."""

    HAND = 1
    height: Length = 1200 * mm
    depth: Length = 280 * mm
    board: Length = BOARD
    kick: Length = 100 * mm  # floor to the lowest shelf's underside
    dado: Length = 7 * mm  # about a third of the side's thickness
    back: Length = 6 * mm  # the back's thickness: the rebate runs this far in from the back edge
    rebate: Length = 11 * mm  # and half the side's thickness into it

    def build(self):
        self.panel = Extrude(Sketch.rect(self.board, self.depth), self.height)
        inner = self.panel.side["+u"]  # n +x, u +y (to the back), v +z
        u = self.HAND * (self.depth / 2 + 1 * mm - self.back / 2)
        strip = Sketch.rect(self.back + 2 * mm, self.height + 4 * mm).on(inner, offset=(u, 0 * mm))
        self.back_rebate = Extrude(strip, self.rebate, cut=True)
        end = (0 * mm, (self.height - self.board) / 2 + 1 * mm)
        strip = Sketch.rect(self.depth + 4 * mm, self.board + 2 * mm).on(inner, offset=end)
        self.top_rebate = Extrude(strip, self.rebate, cut=True)
        levels = shelf_levels(self.height, self.kick, self.board)[:-1]
        at = [(0 * mm, h + self.board / 2 - self.height / 2) for h in levels]
        self.dados = Extrude(Sketch.rect(self.depth + 4 * mm, self.board).on(inner).at_each(at), self.dado, cut=True)
        self.port("housings", self.dados.end)
        self.port("top_seat", self.top_rebate.end)


class RightSide(Side):
    HAND = -1


class Shelf(Part):
    length: Length = 756 * mm
    depth: Length = 274 * mm
    thickness: Length = BOARD
    cord_hole: Length = 0 * mm  # 0: no cord hole
    cord_edge: Length = 30 * mm  # the hole's edge to the shelf's back edge

    def build(self):
        self.board = Box(self.length, self.depth, self.thickness)  # grain along x
        if self.cord_hole > 0 * mm:  # on top, v = +y is toward the back
            at = (0 * mm, self.depth / 2 - self.cord_edge - self.cord_hole / 2)
            self.cord = Extrude(Sketch.circle(self.cord_hole / 2).on(self.board.top, offset=at), cut=True)
        self.port("left_end", self.board.left)
        self.port("right_end", self.board.right)


class Back(Part):
    material = "plywood"
    width: Length = 760 * mm
    height: Length = 1200 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)  # modelled flat; its +y ends up vertical
        self.port("face", self.sheet.bottom)


class Bookshelf(Assembly):
    width: Length = 800 * mm
    depth: Length = 280 * mm
    height: Length = 1200 * mm
    board: Length = BOARD
    kick: Length = 100 * mm
    cord_hole: Length = 40 * mm
    cord_edge: Length = 30 * mm  # the hole's edge to the case's back face
    play: Length = 0.25 * mm

    def build(self):
        x, span = self.width / 2 - self.board / 2, self.width - 2 * self.board
        sizes = dict(height=self.height, depth=self.depth, board=self.board, kick=self.kick)
        self.left = Side(**sizes).at(-x, 0 * mm)
        self.right = RightSide(**sizes).at(x, 0 * mm, turn=180 * deg)
        side = self.left
        self.levels = Datum.offsets(self.origin, shelf_levels(self.height, self.kick, self.board))
        depth = self.depth - side.back
        in_front = (0 * mm, -side.back / 2)
        dado_len = span + 2 * (side.dado - self.play)
        self.bottom = Shelf(length=dado_len, depth=depth, thickness=self.board, cord_hole=self.cord_hole,
                               cord_edge=self.cord_edge - side.back) \
            .on(self.levels[0], offset=in_front)
        self.middle = Shelf(length=dado_len, depth=depth, thickness=self.board).on(self.levels[1:3], offset=in_front)
        self.top = Shelf(length=span + 2 * (side.rebate - self.play), depth=depth, thickness=self.board) \
            .on(self.levels[3], offset=in_front)
        self.back_plane = Datum.frame(at=(0 * mm, self.depth / 2 - side.back, 0 * mm), normal="+y")
        self.back = Back(width=span + 2 * (side.rebate - self.play), height=self.height, thickness=side.back)
        joint(self.back_plane, self.back.face, offset=(0 * mm, self.height / 2, 0 * mm))

    def checks(self):
        for s in (self.left, self.right):
            yield no_interference(self.bottom, s)
            yield no_interference(self.middle, s)
            yield no_interference(self.top, s)
            yield no_interference(self.back, s)
        yield gap(self.bottom.left_end, self.left.housings, at_most=0.5 * mm)
        yield gap(self.bottom.right_end, self.right.housings, at_most=0.5 * mm)
        for i in range(2):
            yield gap(self.middle[i].left_end, self.left.housings, at_most=0.5 * mm)
            yield gap(self.middle[i].right_end, self.right.housings, at_most=0.5 * mm)
        yield gap(self.top.left_end, self.left.top_seat, at_most=0.5 * mm)
        yield gap(self.top.right_end, self.right.top_seat, at_most=0.5 * mm)
        span = self.width - 2 * self.board
        yield check("shelf span for books: 22mm oak, span/thickness <= 40 (typical, from 750mm on 18mm)",
                    span <= 40 * self.board)
        yield check("the lowest shelf is 100mm above the floor", self.kick == 100 * mm)
        yield check("the cord hole fits the shelf's depth", self.cord_hole + 30 * mm < self.depth - 6 * mm)
        yield check("the back is 6mm", self.left.back == 6 * mm)


__main_part__ = Bookshelf
