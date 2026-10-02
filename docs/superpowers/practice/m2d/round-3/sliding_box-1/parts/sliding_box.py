"""A pencil box with a lid that slides out: 150 x 100 x 70mm outside, in 9mm
birch plywood walls with 4mm birch plywood for the bottom and the lid.

Intake (given = from the user, assumed = the designer's):
- purpose: hold pencils and pens lying flat, on a desk (given);
- what it carries: pencils and pens, a few hundred grams on the bottom (assumed);
- size: about 150mm long, 100mm wide, 70mm tall, outside (given);
- material: 9mm birch plywood for the box, 4mm birch plywood if a thinner piece
  is needed (given); modelled with the built-in `plywood` material, since aicad
  has no birch plywood entry and the density only moves mass (assumed);
- tools: a table saw and a router table (given): every groove and rebate below
  is a saw or router-table cut;
- plain or fancy: plain, on a desk (given); no handles, no finish modelled
  (assumed);
- must it come apart: no, the box is glued; the lid slides out, the bottom floats
  in its grooves unglued (assumed, the convention).

Options considered:
1. a hinged lid on butt hinges: needs hardware the user did not mention, and
   hinges in 9mm plywood edges are weak (the plies are end-on);
2. a lid lifting off, resting on a rebate: easy, but it comes off and is lost, and
   it is not "slides out";
3. a lid sliding in grooves in three walls, the fourth lowered (the Woodsmith
   sliding-lid box): the user's own words, made with a table saw and a router
   table, and nothing to buy.
Chosen: 3.

Pieces (one part each, a cutting list):
- 2 long walls, 150 x 70 x 9mm: they run the full length and carry the lid's
  grooves and the corners' rebates (the `a` of each `wood.rebate`);
- 2 end walls, 91 x 9mm (100 less two rebate steps of 4.5mm): the back 70mm tall,
  the front lowered to 60mm so the lid slides over it;
- 1 bottom, 4mm plywood, floating in a groove in all four walls, unglued;
- 1 lid, 4mm plywood, running in grooves in the two long walls and the back.
Corners are rebates (plywood: a finger-joint jig tears the veneer), glued and
pinned. The grain of the lid runs along its slide; grain and glue are not
modelled.

Bill of materials:
- 2 x 150 x 70 x 9mm birch plywood (long walls);
- 1 x 91 x 70 x 9mm and 1 x 91 x 60 x 9mm birch plywood (end walls);
- 2 x 4mm birch plywood: the bottom, 138 x 88mm, and the lid, 144 x 88mm;
- PVA glue and 4 to 8 brad pins per corner.
No hinges, screws or stay: a sliding lid has none.

Loads: the box stands on its walls' bottom edges (`foot` ports, load "up": the
desk holds the box up); the bottom floats raised in its grooves, so it states
none. The lid rests in its grooves: a closure, no load.

Where the sliding grooves go: 5mm below the walls' top (the lid's top is flush
with the groove's top edge less its clearance), 3mm deep (a third of the wall,
`wood.groove_depth`), 0.15mm of clearance on each face, so the tongue is 0.3mm
thinner than the groove. The groove for the bottom lies 6mm above the walls'
bottom edge, the usual."""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference
from aicad.kits import wood

T = 9 * mm  # the walls' plywood
PANEL_T = 4 * mm  # the bottom and the lid
GROOVE_CLEARANCE = 0.15 * mm  # per face
GROOVE_D = wood.groove_depth(T)  # 3mm: how far a panel reaches into a wall
REBATE_D = wood.rebate_depth(T)  # 4.5mm
LIP = 5 * mm  # the lid's top below the walls' top: material left above the groove
BOTTOM_UP = 6 * mm  # the bottom's lower face above the walls' bottom edge
LID_REACH = 18 * mm  # the finger slot's centre, in from the lid's front end
LID_NOTCH = 2 * mm  # the finger slot's depth: half the lid's thickness
FLOATS = "the bottom floats in a groove, unglued: plywood does not move"
SLIDES = "the lid slides in this groove, 0.15mm clear on each face"


class Wall(Part):
    """A wall along x, T thick along y, standing on z = 0, its inside face +y."""

    material = "plywood"
    length: Length = 150 * mm
    height: Length = 70 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("inside", self.board.back)  # n +y
        self.port("foot", self.board.bottom, load="up")  # the desk holds the box up through its walls' edges


class Bottom(Part):
    material = "plywood"
    length: Length = 138 * mm
    width: Length = 88 * mm

    def build(self):
        self.board = Box(self.length, self.width, PANEL_T)  # the grain runs along x


class Lid(Part):
    material = "plywood"
    length: Length = 144 * mm
    width: Length = 88 * mm

    def build(self):
        self.board = Box(self.length, self.width, PANEL_T)  # the grain runs along x, the way it slides
        # a finger slot across the grain near the front end (+x), half the lid deep; on the top, u is +x, v +y
        slot = Sketch.slot(30 * mm, 8 * mm).on(self.board.top, offset=(self.length / 2 - LID_REACH, 0 * mm),
                                                  turn=90 * deg)
        self.notch = Extrude(slot, LID_NOTCH, cut=True)
        self.port("top", self.board.top)  # n +z
        self.port("underside", self.board.bottom)  # n -z


class SlidingBox(Assembly):
    length: Length = 150 * mm  # outside, along x; the lid slides out of the +x end
    width: Length = 100 * mm  # outside, along y
    height: Length = 70 * mm
    front_height: Length = 60 * mm  # the lowered end wall: at or below the lid grooves' bottom

    def build(self):
        l, w, h = self.length, self.width, self.height
        # the long walls run the full length: the `a` of each rebate; the end walls sit in their steps
        self.side_a = Wall(length=l, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.side_b = Wall(length=l, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        end = w - 2 * (T - REBATE_D)  # 91mm: reaches 4.5mm into each long wall
        self.back = Wall(length=end, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.front = Wall(length=end, height=self.front_height).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        inside_l, inside_w = l - 2 * T, w - 2 * T
        self.bottom = Bottom(length=inside_l + 2 * GROOVE_D, width=inside_w + 2 * GROOVE_D).at(0 * mm, 0 * mm,
                                                                                               BOTTOM_UP)
        lid_z = h - LIP - PANEL_T  # the lid's underside
        lid_x0 = -inside_l / 2 - GROOVE_D  # the back groove's floor
        lid_len = l / 2 - lid_x0  # to the long walls' ends: flush when closed
        self.lid = Lid(length=lid_len, width=inside_w + 2 * GROOVE_D).at(lid_x0 + lid_len / 2, 0 * mm, lid_z)
        corner = "a plywood corner is a rebate: a finger jig tears the veneer"
        self.rebate_ab = wood.rebate(self.side_a, self.back, reason=corner)
        self.rebate_af = wood.rebate(self.side_a, self.front, reason=corner)
        self.rebate_bb = wood.rebate(self.side_b, self.back, reason=corner)
        self.rebate_bf = wood.rebate(self.side_b, self.front, reason=corner)
        for name, wall in (("a", self.side_a), ("b", self.side_b), ("back", self.back), ("front", self.front)):
            setattr(self, f"floor_{name}", wood.groove(wall, self.bottom, clearance=GROOVE_CLEARANCE, reason=FLOATS))
        for name, wall in (("a", self.side_a), ("b", self.side_b), ("back", self.back)):
            setattr(self, f"slide_{name}", wood.groove(wall, self.lid, clearance=GROOVE_CLEARANCE, reason=SLIDES))

    def checks(self):
        walls = [self.side_a, self.side_b, self.back, self.front]
        for a, b in combinations([*walls, self.bottom, self.lid], 2):
            yield no_interference(a, b)
        # the tongue's clearance, measured: each lid face to a grooved wall's inside face (0.1 to 0.25mm)
        for wall in (self.side_a, self.side_b):
            for face in (self.lid.top, self.lid.underside):
                yield gap(face, wall.inside, at_least=0.1 * mm, at_most=0.25 * mm)
        for face in (self.lid.top, self.lid.underside):
            yield gap(face, self.back.inside, at_least=0.1 * mm, at_most=0.25 * mm)
        # the lid passes over the lowered front wall: its underside clears the wall's top by about 1mm
        yield gap(self.lid.underside, self.front.inside, at_least=0.5 * mm, at_most=2 * mm)
        groove_bottom = self.height - LIP - PANEL_T - GROOVE_CLEARANCE
        yield check("the front wall's top is at or below the lid grooves' bottom, so the lid slides over it",
                    self.front_height <= groove_bottom)
        yield check("the lid's finger slot is no deeper than half the lid (typical)", LID_NOTCH <= PANEL_T / 2)
        yield check("the bottom's groove has its lower edge 4mm or more above the walls' bottom edge (typical)",
                    BOTTOM_UP - GROOVE_CLEARANCE >= 4 * mm)
        yield check("a groove is at most half the wall (typical)", GROOVE_D <= T / 2)


__main_part__ = SlidingBox
