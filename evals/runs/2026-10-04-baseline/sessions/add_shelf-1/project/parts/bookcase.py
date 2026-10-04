"""A pine bookcase, 900mm tall, 600mm wide and 250mm deep, for paperbacks and hardbacks in a hallway, with three
fixed shelves: the two it had, and one added because there are more paperbacks than expected.

Intake:
- purpose: a small bookcase for books, standing on the floor against a wall (given);
- what it carries: books on its shelves, up to about 20kg a shelf (assumed);
- plain or fancy: plain, painted (assumed);
- the change: add one shelf, made the same way as the others, so three fixed shelves (given); the case still fits
  the same spot in the hall, so 900mm tall, 600mm wide and 250mm deep as before (given);
- not cut yet, so the sides are re-cut with the extra dado and the existing shelf moves (given: "I haven't cut the
  wood yet"); the spacing of the shelves is not the user's, so the shelves are evenly spaced (assumed);
- constraints: 900mm tall, 600mm wide, 250mm deep (given); pine (given); 18mm boards for the sides, shelves and
  top, 6mm plywood for the back (assumed: the usual stock); made with a router or a table saw (assumed).

Options considered:
- where the new shelf goes: in the middle of the biggest opening, leaving the old shelf where it was (the two
  openings of 393mm would become 393mm and two of 187mm, too low for a 240mm hardback: rejected), or all three
  evenly spaced, moving the old middle shelf, which the uncut wood allows (chosen: three openings of 256mm each,
  all of them taking a 240mm hardback); a taller case or a fourth, half-height shelf row would not fit the
  same spot or the books, so the case's outside size does not change;
- the new shelf's joint: a dado across each side like the others (chosen, "made the same way"), or adjustable
  pins (a different method from the others, so rejected);- shelves on pins in drilled holes (adjustable) or fixed in dados: fixed, in a dado across each side, which
  carries the shelf on the side's own material and braces the case (the making-joints rule for a fixed shelf);
- the back nailed on flush, or set in rebates: in a rebate along each side's back edge, so it sits flush, braces
  the case against racking and does not show its edge from the side;
- the top on dowels between the sides, or in rebates: in a rebate across each side's top end, flush with them.

The casework convention:
- two sides run from the floor to the top; everything else sits between them;
- three fixed shelves, each housed in a dado in both sides, a third of the side deep (6mm in 18mm,
  `wood.dado_depth`): the bottom shelf, its underside 60mm off the floor, so the sides run 60mm past it (a
  skirt: a loaded bottom is a fixed shelf, never in an end rebate), and two more, evenly dividing the space above
  it into three equal openings (256mm each);
- the top in a rebate across each side's top end, half the side deep (9mm, `wood.rebate_depth`);
- the back, 6mm plywood, in a rebate along each side's back edge, 9mm deep and 6mm wide, from the bottom shelf's
  underside to the top, glued and pinned to the back edge of each shelf and the top;
- each board is sized to overlap the side by its joint's depth, and the wood kit cuts the joint where they
  overlap; the shelves and the top stop at the back's front face;
- the books' weight on each shelf's top, `load="down"`; the sides stand on the floor, `load="up"` on their ends.
- spans: 564mm between the sides, inside the 750mm an 18mm pine shelf spans under books (typical);
- a case 900mm tall is more than twice its 250mm depth: it is strapped to the wall at the top (an anti-tip strap
  into a stud, in the bill of materials; aicad has no tip-over check).

Bill of materials: 2 sides 900 x 250 x 18mm, 3 shelves 576 x 244 x 18mm, a top 582 x 244 x 18mm (pine); a back
582 x 840 x 6mm (plywood); wood glue, 25mm panel pins for the back, an anti-tip wall strap.

    aicad build parts/bookcase.py"""
from itertools import product

from aicad import Assembly, Box, Length, Part, check, mm, no_interference
from aicad.kits import wood


class Side(Part):
    """A side: its thickness along x, its depth along y, the floor to the top."""

    material = "pine"
    board: Length = 18 * mm
    depth: Length = 250 * mm
    height: Length = 900 * mm

    def build(self):
        self.panel = Box(self.board, self.depth, self.height)
        self.port("foot", self.panel.bottom, load="up")  # it stands on the floor


class Shelf(Part):
    """A shelf or the top: the grain along x, the long way."""

    material = "pine"
    width: Length = 576 * mm
    depth: Length = 244 * mm
    thickness: Length = 18 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.port("books", self.board.top, load="down")  # the books press down on it


class Back(Part):
    """The back, standing up: its thickness along y."""

    material = "plywood"
    width: Length = 582 * mm
    height: Length = 840 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.thickness, self.height)


class Bookcase(Assembly):
    width: Length = 600 * mm
    depth: Length = 250 * mm
    height: Length = 900 * mm
    board: Length = 18 * mm  # the sides', shelves' and top's pine
    back_t: Length = 6 * mm  # the back's plywood
    skirt: Length = 60 * mm  # the floor to the bottom shelf's underside
    book: Length = 240 * mm  # a tall hardback (typical), the opening each shelf must clear
    housed = 3  # the fixed shelves, the bottom one included

    def undersides(self) -> list[Length]:
        """The housed shelves' undersides: the bottom shelf on the skirt, the others dividing the space above it
        into equal openings."""
        space = self.height - self.board - (self.skirt + self.board)  # the bottom shelf's top to the top's underside
        opening = (space - (self.housed - 1) * self.board) / self.housed
        return [self.skirt + i * (self.board + opening) for i in range(self.housed)]

    def openings(self) -> list[Length]:
        """The clear height above each housed shelf, to the next shelf or the top."""
        tops = [z + self.board for z in self.undersides()]
        return [b - a for a, b in zip(tops, [*self.undersides()[1:], self.height - self.board])]

    def build(self):
        span = self.width - 2 * self.board
        dado, rebate = wood.dado_depth(self.board), wood.rebate_depth(self.board)  # 6mm and 9mm into a side
        x = self.width / 2 - self.board / 2
        self.left = Side(board=self.board, depth=self.depth, height=self.height).at(-x, 0 * mm)
        self.right = Side(board=self.board, depth=self.depth, height=self.height).at(x, 0 * mm)
        inside = self.depth - self.back_t  # the shelves and the top stop at the back's front face
        y = -self.back_t / 2
        self.shelves = Shelf(width=span + 2 * dado, depth=inside, thickness=self.board).at_each(
            [(0 * mm, y, z) for z in self.undersides()])
        self.top = Shelf(width=span + 2 * rebate, depth=inside, thickness=self.board).at(
            0 * mm, y, self.height - self.board)
        self.back = Back(width=span + 2 * rebate, height=self.height - self.skirt, thickness=self.back_t).at(
            0 * mm, self.depth / 2 - self.back_t / 2, self.skirt)
        housed = "a fixed shelf in a dado: the side carries it, and it braces the case"
        for (i, shelf), (hand, side) in product(enumerate(self.shelves.instances),
                                                [("l", self.left), ("r", self.right)]):
            setattr(self, f"housing_{i}_{hand}", wood.dado(side, shelf, reason=housed))
        self.top_l = wood.rebate(self.left, self.top, reason="the top in a rebate across the side's top end")
        self.top_r = wood.rebate(self.right, self.top, reason="the top in a rebate across the side's top end")
        self.back_l = wood.rebate(self.left, self.back, reason="the back in a rebate on the side's back edge")
        self.back_r = wood.rebate(self.right, self.back, reason="the back in a rebate on the side's back edge")

    def checks(self):
        for side in (self.left, self.right):
            for board in (*self.shelves.instances, self.top, self.back):
                yield no_interference(board, side)
        yield check("every opening takes a 240mm book (a tall hardback, typical)", min(self.openings()) >= self.book)
        yield check("every housed shelf is cut into both sides, as the first two were (a dado each side)",
                    all(hasattr(self, f"housing_{i}_{h}") for i in range(self.housed) for h in "lr"))
        yield check("the openings are equal (to 1mm), so the new shelf sits like the others",
                    max(self.openings()) - min(self.openings()) <= 1 * mm)
        yield check("the shelf span: 18mm pine under books up to about 750mm (typical)",
                    self.width - 2 * self.board <= 750 * mm)
        yield check("the sides run 10mm or more past the bottom shelf (a skirt, typical)", self.skirt >= 10 * mm)
        yield check("taller than both 700mm and twice its depth, so strapped to the wall (typical; the strap is in the "
                    "bill of materials)", self.height > max(700 * mm, 2 * self.depth))


__main_part__ = Bookcase
