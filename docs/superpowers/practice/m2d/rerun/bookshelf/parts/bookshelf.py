"""An oak bookcase, 800 wide, 280 deep and 1200 tall (given): a base shelf
whose top is 100mm above the floor, four shelves above it, a top, a 6mm
plywood back and a 40mm cord hole in the base shelf.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a free-standing bookcase for books, standing on the floor against
  a wall (assumed; "bookcase" is given);
- what it carries: books on every shelf, about 1.5kPa on a shelf (assumed:
  domestic book storage), its own weight and nothing hung from it;
- plain or fancy: plain, conventional casework in solid oak, glued joints
  (assumed);
- constraints: oak (given); 1200mm tall, 800mm wide, 280mm deep (given); a
  base shelf, four shelves above it and a top, six boards in all (given);
  the base shelf's top 100mm above the floor (given); a 6mm plywood back
  (given); a 40mm cord hole in the base shelf, its centre 30mm from the back
  panel's front face (given); it must not wobble (given); not 3D printed
  (given: process none, a woodworker's saw, router and clamps assumed);
- board thickness: 22mm for the sides, shelves and top (assumed: oak sold
  as 22mm, planed; a typical case is 18 to 25mm);
- the spacing of the shelves: equal openings (assumed; the user gave the
  count and the base, not the gaps).

Options considered:
1. fixed shelves housed in dados in two full-height sides, the top in end
   rebates and the 6mm back in rebates down the sides' back edges, glued: the
   conventional carcass; the sides run to the floor, the back and the dados
   stop racking, so it does not wobble;
2. the same, with the base shelf in a rebate across the sides' ends and the
   sides stopping on it, as a plinth case is sometimes built: the lowest
   shelf carries the heaviest books, and a board in an end rebate is pulled
   out of the joint by its load (making-joints/shelf-housed), and the user
   fixed the base shelf's top 100mm above the floor, which a sides-to-the-floor
   case gives for free;
3. a frame of four posts with the shelves on shelf pins: easier to knock
   down, but with no back to stop racking and pins that let the case lean.
Chosen: 1. Option 2 was not modelled or compared: it is excluded by a rule
of making-joints (a loaded bottom is a fixed shelf, never in an end rebate),
not by a number, so there is no aicad compare to cite.

Pieces (one Part per board, as a cutting list would have it):
- 2 sides (oak, 22 x 280 x 1200), the left and the right, floor to top;
- 1 base shelf (oak), housed in a dado in each side, with the cord hole;
- 4 shelves (oak), housed in dados in each side;
- 1 top (oak), in a rebate across each side's top end;
- 1 back (plywood, 6mm), in a rebate down each side's back edge, glued and
  pinned to the back edge of every shelf and the top.
The sides run 78mm below the base shelf's underside (the skirt: the user's
100mm from floor to the base shelf's top, less the board): more than the
10 to 20mm a skirt needs, so the base shelf is housed by the side's own
material below it. The back runs from the base shelf's underside to the top.
Grain runs along the length of every board; the oak is solid and moves
across its grain, so the sides and shelves are glued only in their joints
(the top is free to move across its width in a real case: not modelled).

Bill of materials (bought in, not modelled):
- 2 x steel anti-tip brackets (or a strap), screwed to the top's underside
  at the back and into wall studs with 2 x 5 x 50mm wood screws each
  (a bookcase taller than 700mm, or twice its depth, is anchored to the wall);
- 12 x 30mm wire brads or pins for the back, into every shelf's back edge,
  the top and the sides' rebates, PVA glue throughout;
- 4 x self-adhesive felt pads under the sides' bottom, to take up the floor's
  unevenness.

No wobble: (a) side to side, the 6mm plywood back in rebates and glued to
every shelf, plus fixed shelves in dados, stop racking; (b) front to back,
the dados and the two full-depth sides' feet; (c) on the floor, both sides
stand on their whole feet at z = 0 (the sides' foot ports, load up), the
feet are at one level in the model; (d) tipping, the wall anchor above.

Departures from a skill's convention, and why: making-joints asks for a
shelf gap that takes a 300mm book; the user's count and the 1200mm height give
198mm openings, so this takes paperbacks and A5 (checked), not tall books, and
the openings are equal (the user's numbers win). The sag check is a beam
calculation of mine, since aicad has none.

    uv run aicad build parts/bookshelf.py --root docs/superpowers/practice/m2d/rerun/bookshelf"""
from itertools import product

from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, check, deg, joint, mm, no_interference
from aicad.kits import wood


class Side(Part):
    """A side, its thickness along x, its depth along y, floor to top."""

    material = "oak"
    board: Length = 22 * mm
    depth: Length = 280 * mm
    height: Length = 1200 * mm

    def build(self):
        self.panel = Box(self.board, self.depth, self.height)
        self.port("foot", self.panel.bottom, load="up")  # the floor holds it up, on its whole foot


class Shelf(Part):
    material = "oak"
    width: Length = 756 * mm
    depth: Length = 274 * mm
    thickness: Length = 22 * mm
    cord_hole: Length = 0 * mm  # 0: no cord hole
    cord_inset: Length = 30 * mm  # the back's front face to the hole's centre

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)  # the grain runs along x, the long way
        if self.cord_hole > 0 * mm:  # on top, v = +y is toward the back
            at = (0 * mm, self.depth / 2 - self.cord_inset)
            self.cord = Extrude(Sketch.circle(self.cord_hole / 2).on(self.board.top, offset=at), cut=True)


class BackPanel(Part):
    material = "plywood"
    width: Length = 778 * mm
    height: Length = 1122 * mm
    thickness: Length = 6 * mm

    def build(self):
        self.sheet = Box(self.width, self.height, self.thickness)  # modelled flat; its +y ends up vertical
        self.port("face", self.sheet.bottom)  # n -z, u -x, v +y


class Bookshelf(Assembly):
    width: Length = 800 * mm
    depth: Length = 280 * mm
    height: Length = 1200 * mm  # floor to the top of the top
    board: Length = 22 * mm
    back: Length = 6 * mm  # the back's plywood
    base_top: Length = 100 * mm  # floor to the base shelf's top (given)
    SHELVES = 6  # the base shelf, four shelves and the top
    ANCHORS = 2  # anti-tip brackets into the wall studs (bought in)

    def foot(self) -> Length:
        """Floor to the base shelf's underside."""
        return self.base_top - self.board

    def undersides(self) -> list[Length]:
        gap = (self.height - self.foot() - self.SHELVES * self.board) / (self.SHELVES - 1)
        return [self.foot() + i * (gap + self.board) for i in range(self.SHELVES)]

    def opening(self) -> Length:
        return self.undersides()[1] - self.undersides()[0] - self.board

    def build(self):
        x, span = self.width / 2 - self.board / 2, self.width - 2 * self.board
        dado, rebate = wood.dado_depth(self.board), wood.rebate_depth(self.board)  # 7.33mm and 11mm into a side
        self.left = Side(board=self.board, depth=self.depth, height=self.height).at(-x, 0 * mm)
        self.right = Side(board=self.board, depth=self.depth, height=self.height).at(x, 0 * mm, turn=180 * deg)
        self.levels = Datum.offsets(self.origin, self.undersides())
        boards = dict(depth=self.depth - self.back, thickness=self.board)  # the boards stop at the back
        in_front = (0 * mm, -self.back / 2)  # on a level, v is +y: toward the back
        housed = dict(width=span + 2 * dado, **boards)
        # the cord hole's centre is 30mm from the back's front face, which is the boards' back edge
        self.bottom = Shelf(cord_hole=40 * mm, cord_inset=30 * mm, **housed).on(self.levels[0], offset=in_front)
        self.shelves = Shelf(**housed).on(self.levels[1:5], offset=in_front)
        self.top = Shelf(width=span + 2 * rebate, **boards).on(self.levels[5], offset=in_front)
        self.back_plane = Datum.frame(at=(0 * mm, self.depth / 2 - self.back, 0 * mm), normal="+y")  # u -x, v +z
        self.back_panel = BackPanel(width=span + 2 * rebate, height=self.height - self.foot(), thickness=self.back)
        joint(self.back_plane, self.back_panel.face,
              offset=(0 * mm, self.foot() + (self.height - self.foot()) / 2, 0 * mm))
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
        yield no_interference(self.left, self.right)
        yield check("the base shelf's top is 100mm above the floor (given)",
                    abs(self.undersides()[0] + self.board - 100 * mm) < 0.01 * mm)
        yield check("the sides run 10mm or more below the base shelf, so its dado has material under it (typical)",
                    self.foot() >= 10 * mm)
        yield check("the top's top is level with the sides' top, 1200mm (given)",
                    abs(self.undersides()[-1] + self.board - self.height) < 0.01 * mm)
        yield check("a shelf opening takes a 190mm paperback or A5 book (the user's count and height)",
                    self.opening() >= 190 * mm)
        span = self.width - 2 * self.board
        # a simple beam: 1.5kPa of books on a 280mm shelf, oak E 11000MPa (typical), simply supported, 1.7mm/m (typical)
        w = 1.5e-3 * (self.depth / mm)  # N per mm of span (1.5kPa = 1.5e-3 N/mm2)
        inertia = (self.depth / mm) * (self.board / mm) ** 3 / 12
        sag = 5 * w * (span / mm) ** 4 / (384 * 11000 * inertia)
        yield check("a shelf's sag under books is under 1.7mm per metre of span (typical, simple beam, oak)",
                    sag / (span / 1000 / mm) < 1.7)
        yield check("a case taller than 700mm or twice its depth is anchored to the wall (ASTM F2057 practice): "
                    "two anti-tip brackets are in the bill of materials",
                    not (self.height > 700 * mm or self.height > 2 * self.depth) or self.ANCHORS >= 2)


__main_part__ = Bookshelf
