"""A pencil box with a sliding lid, 150 x 100 x 70mm outside, in birch plywood.

Intake:
- purpose: a little box for pencils and pens, on a desk (given);
- what it holds: pencils and pens lying flat, a few hundred grams (given, weight assumed);
- size: about 150mm long, 100mm wide, 70mm tall, outside (given); the inside is
  132 x 82mm, so it takes pencils up to about 130mm: a full-length pencil
  (175 to 190mm) does not fit, only stubs and short pens (a consequence of the
  given size, to tell the user);
- material: 9mm birch plywood for the box, 4mm birch plywood for the thinner
  pieces, the lid and the bottom (given);
- tools: a table saw and a router table (given): rebates and grooves are
  table-saw or router-table cuts;
- plain or fancy: plain, on a desk (given); no finish modelled (assumed);
- a lid that slides out (given): it slides along the long side, out of one
  short end (assumed: the conventional direction).

Options considered:
1. finger-jointed corners and a 9mm lid in rebated tongue-and-groove: strong,
   but a finger jig tears plywood veneer (making-joints) and a 9mm lid is heavy
   for a 100mm span;
2. butt-glued corners: rejected, end grain to face, the beginner's default;
3. rebated corners (`wood.rebate`), the bottom floating in grooves in all four
   walls, and a flat 4mm lid in grooves in three walls, the fourth lowered.
   CHOSEN: the convention for a plywood box (rebate, not a finger joint), all
   cuts on the table saw (rebates, grooves) or router table, and it uses the
   4mm sheet the user has for the lid and bottom.

Construction (the long walls run the full 150mm; the short walls are 91mm,
each reaching 4.5mm into a rebate in the long walls' ends):
- front and back (long walls, 150 x 70mm): rebated at both ends, grooved for
  the bottom and for the lid;
- left (short end wall, 70mm tall): rebate-joined to both long walls, grooved
  for the bottom and the lid; the lid stops against it;
- right (short end wall, lowered to 60mm): the lid passes over it; grooved for
  the bottom only;
- bottom: 4mm plywood floating unglued in grooves in all four walls, 5mm up
  from the walls' bottom edge;
- lid: 4mm plywood in grooves in the front, back and left walls, 3mm deep,
  with the groove's lip 4mm above it; the face grain runs the way it slides
  (along x); a shallow finger notch 1.5mm deep (under half the lid's
  thickness) across the grain near the open end. Wood movement and glue are
  not modelled: the corners are glued and pinned, the bottom and the lid are
  not glued.

Bill of materials:
- 1.5 sq m of 9mm birch plywood less offcuts: 4 walls (2 x 150 x 70, 1 x 91 x 70, 1 x 91 x 60mm);
- 4mm birch plywood: 1 bottom (138 x 88mm), 1 lid (143 x 88mm);
- PVA glue and 4 to 8 brads or pins at the corners (not modelled);
- optional: a coat of oil or wax (not modelled).

Loads: the pencils rest on the bottom (a payload, its top "down"); the box
stands on its walls' bottom edges on the desk ("up" on each wall's bottom).
The lid is a closure and takes no load.

Axes: x is the box's length (150), y its width (100), z up (70). The lid
slides out towards +x. The front wall is the -y one, the back the +y one."""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference
from aicad.kits import wood

T = 9 * mm  # the box plywood
THIN = 4 * mm  # the lid and bottom plywood
LENGTH, WIDTH, HEIGHT = 150 * mm, 100 * mm, 70 * mm  # outside
GROOVE_CLEAR = 0.15 * mm  # per face
LIP = 4 * mm  # the wall above the lid's groove
RAISED = 5 * mm  # the bottom groove's lower edge above the walls' bottom edge
NOTCH_DEPTH = 1.5 * mm
FLOATS = "the bottom floats in a groove, unglued"
RUNS = "the lid slides in a groove, unglued, with a hair of clearance so it does not jam"


class Wall(Part):
    """A wall modelled along x, 9mm thick along y, standing on z = 0, its inner face +y."""

    length: Length = 150 * mm
    height: Length = 70 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("foot", self.board.bottom, load="up")  # it stands on the desk


class GroovedWall(Wall):
    """A wall whose inner face (+y) the lid's gap is measured to."""

    def build(self):
        super().build()
        self.port("inside", self.board.back)


class LoweredWall(Wall):
    """The lowered end wall: its top is what the lid slides over."""

    def build(self):
        super().build()
        self.port("top", self.board.top)


class Bottom(Part):
    length: Length = 138 * mm
    width: Length = 88 * mm

    def build(self):
        self.board = Box(self.length, self.width, THIN)
        self.port("floor", self.board.top, load="down")  # the pencils rest here


class Lid(Part):
    length: Length = 143 * mm
    width: Length = 88 * mm

    def build(self):
        self.board = Box(self.length, self.width, THIN)
        # a finger notch across the grain, near the open (+x) end, in the top
        notch = Sketch.slot(30 * mm, 8 * mm).on(self.board.top, offset=(self.length / 2 - 12 * mm, 0 * mm), turn=90 * deg)
        self.notch = Extrude(notch, NOTCH_DEPTH, cut=True)
        self.port("top", self.board.top)
        self.port("underside", self.board.bottom)


class SlidingBox(Assembly):
    def build(self):
        l, w, h = LENGTH, WIDTH, HEIGHT
        rebate = wood.rebate_depth(T)  # 4.5mm: how far a short wall reaches into a long wall
        groove = wood.groove_depth(T)  # 3mm
        short = w - 2 * (T - rebate)  # 91mm
        self.lowered = h - 10 * mm  # the right wall: 60mm, below the lid's groove (61.7mm)
        self.front = GroovedWall(length=l, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = GroovedWall(length=l, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = GroovedWall(length=short, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = LoweredWall(length=short, height=self.lowered).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = Bottom(length=l - 2 * T + 2 * groove, width=w - 2 * T + 2 * groove).at(0 * mm, 0 * mm, RAISED)
        # the lid reaches 3mm into the front and back grooves, and 2mm into the left's, and out to the right wall's outside face
        self.lid_z = h - LIP - THIN - GROOVE_CLEAR  # the lid's underside
        lid_left = -l / 2 + T - groove + 1 * mm
        self.lid = Lid(length=l / 2 - lid_left, width=w - 2 * T + 2 * groove).at((l / 2 + lid_left) / 2, 0 * mm, self.lid_z)

        # the corners: rebates, the long walls stepped, the short walls sized to reach in
        corner = "plywood corner: a rebate, glued and pinned (a finger jig tears plywood's veneer)"
        self.fl = wood.rebate(self.front, self.left, reason=corner)
        self.fr = wood.rebate(self.front, self.right, reason=corner)
        self.bl = wood.rebate(self.back, self.left, reason=corner)
        self.br = wood.rebate(self.back, self.right, reason=corner)
        # the bottom in all four walls
        self.gbf = wood.groove(self.front, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gbb = wood.groove(self.back, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gbl = wood.groove(self.left, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gbr = wood.groove(self.right, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        # the lid in three walls: the front, back and left; the right is lowered
        self.glf = wood.groove(self.front, self.lid, clearance=GROOVE_CLEAR, reason=RUNS)
        self.glb = wood.groove(self.back, self.lid, clearance=GROOVE_CLEAR, reason=RUNS)
        self.gll = wood.groove(self.left, self.lid, clearance=GROOVE_CLEAR, reason=RUNS)

    def checks(self):
        boards = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(boards, 2):
            yield no_interference(a, b)
        for wall in (self.front, self.back, self.left):
            for face in (self.lid.top, self.lid.underside):
                yield gap(face, wall.inside, at_least=0.1 * mm, at_most=0.25 * mm)
        yield gap(self.lid.underside, self.right.top, at_least=1 * mm)
        yield check("the finger notch is no deeper than half the lid's thickness (typical)",
                    NOTCH_DEPTH <= THIN / 2)
        yield check("the right wall's top is at or below the lid grooves' bottom (so the lid passes over it)",
                    self.lowered <= self.lid_z - GROOVE_CLEAR)


__main_part__ = SlidingBox
