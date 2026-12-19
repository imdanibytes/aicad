"""A pencil box, 150 x 100 x 70mm outside, 9mm birch plywood, with a lid that
slides out of the front.

Intake:
- purpose: a desk box for pencils and pens (given);
- what it holds: pencils and pens lying flat, so a few hundred grams
  (given; the 132mm inside length takes short pencils, assumed);
- size: about 150 long (x), 100 wide (y), 70 tall (z), outside (given);
- material: 9mm birch plywood for the walls, 4mm birch plywood for the
  thinner pieces: the bottom and the lid (given); plywood, so grain does not
  move and is not modelled;
- tools: a table saw and a router table (given): the rebates and grooves are
  all straight cuts a table saw or a router table makes;
- looks: plain, on a desk (given); a finger notch in the lid to slide it by
  (assumed);
- process: none (hand-made furniture), glued and pinned, no fixings (assumed).

Options: (1) finger-jointed corners (strong, but a finger jig tears plywood's
face veneer, and the user's tools suit a rebate); (2) a hinged lid (needs
hardware the user did not mention); (3) rebated corners, a 4mm bottom in a
groove in all four walls, and a lid sliding in grooves in three walls (the
conventional plywood sliding-lid box). Chosen: (3), from the `making-joints`
skill: rebates for plywood, a groove bottom, grooves in the left, right and
back walls with the front wall lowered below them so the lid passes over it.

Layout (x along the length, y across, z up; the lid slides out toward -y):
- the left and right walls run the full 100mm depth and the full 70mm height;
  each is rebated on its front and back end, 4.5mm (half of 9mm), so the
  front and back walls (141mm: the box's 150 less two rebate depths) sit
  in the rebates and their end grain is covered by the sides;
- the back wall is 70mm tall; the front wall is lowered to 62mm, under the
  lid's groove, so the lid slides over it;
- the bottom (4mm) is in a groove in all four walls 6mm up, unglued;
- the lid (4mm) slides in a groove 3mm deep in the left, right and back walls.
  Its tongue is 0.3mm thinner than the groove (0.15mm clearance per face).
  The lid's front edge is flush with the front wall's outside face when closed.
"""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, mm, no_interference
from aicad.kits import wood

T = 9 * mm  # the walls' plywood
THIN = 4 * mm  # the bottom and the lid
LENGTH, WIDTH, HEIGHT = 150 * mm, 100 * mm, 70 * mm  # outside, given
RAISED = 6 * mm  # the bottom's groove: its lower edge above the walls' bottom edge
CLEAR = 0.15 * mm  # per face, a floating panel in its groove
FRONT_HEIGHT = 62 * mm  # the lowered front wall
LID_Z = 62.5 * mm  # the lid's underside: above the front wall, 3.35mm of wall above the groove
NOTCH = 1.5 * mm  # the finger notch's depth: no more than half the lid
GROOVE = wood.groove_depth(T)  # 3mm: how far a panel reaches into a wall
REBATE = wood.rebate_depth(T)  # 4.5mm
LID_DEPTH = WIDTH - T + GROOVE  # the lid, front face to the back wall's groove floor
FLOATS = "the panel floats in its groove, unglued"
RABBET = "plywood corner: the end wall's rebate covers the front/back wall's end grain"


class Wall(Part):
    """A wall of 9mm plywood, modelled along x, 9mm thick along y, standing on z = 0."""

    length: Length = LENGTH
    height: Length = HEIGHT

    def build(self):
        self.board = Box(self.length, T, self.height)


class Bottom(Part):
    """The 4mm plywood bottom, the inside size plus a groove depth each side."""

    length: Length = LENGTH - 2 * T + 2 * GROOVE
    width: Length = WIDTH - 2 * T + 2 * GROOVE

    def build(self):
        self.board = Box(self.length, self.width, THIN)


class Lid(Part):
    """The 4mm plywood lid: as wide as the bottom, from the front face to a groove depth into the back wall."""

    length: Length = LENGTH - 2 * T + 2 * GROOVE
    depth: Length = LID_DEPTH  # front face to the back wall's groove floor
    notch: Length = NOTCH

    def build(self):
        self.board = Box(self.length, self.depth, THIN)
        # a finger notch near the front edge, across the grain, shallow (the top's v is +y: toward the back)
        at = (0 * mm, -self.depth / 2 + 10 * mm)
        self.scoop = Extrude(Sketch.slot(24 * mm, 8 * mm).on(self.board.top, offset=at), self.notch, cut=True)


class SlidingBox(Assembly):
    def build(self):
        l, w = LENGTH, WIDTH
        run = l - 2 * REBATE  # the front and back walls, between the sides' rebates
        self.front = Wall(length=run, height=FRONT_HEIGHT).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Wall(length=run).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=w).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=w).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = Bottom().at(0 * mm, 0 * mm, RAISED)
        self.lid = Lid().at(0 * mm, -w / 2 + LID_DEPTH / 2, LID_Z)
        for side in (self.left, self.right):
            for end, name in ((self.front, "f"), (self.back, "b")):
                setattr(self, f"corner_{name}{'l' if side is self.left else 'r'}", wood.rebate(side, end, reason=RABBET))
        for name in ("front", "back", "left", "right"):
            setattr(self, f"floor_{name}", wood.groove(getattr(self, name), self.bottom, clearance=CLEAR, reason=FLOATS))
        for name in ("back", "left", "right"):
            setattr(self, f"slide_{name}", wood.groove(getattr(self, name), self.lid, clearance=CLEAR, reason=FLOATS))

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        groove = THIN + 2 * CLEAR
        yield check("the lid's tongue is 0.2 to 0.5mm thinner than its groove (typical)",
                    0.2 * mm <= groove - THIN <= 0.5 * mm)
        yield check("the front wall's top is at or below the lid grooves' bottom",
                    FRONT_HEIGHT <= LID_Z - CLEAR)
        yield check("the lid slides over the front wall: its underside is above the front's top",
                    LID_Z > FRONT_HEIGHT)
        yield check("the bottom's groove: lower edge 4mm or more above the walls' bottom edge (typical)",
                    RAISED - CLEAR >= 4 * mm)
        yield check("the finger notch is no deeper than half the lid's thickness (typical)", NOTCH <= THIN / 2)
        yield check("the wall above the lid's groove is at least 3mm (it would break otherwise)",
                    HEIGHT - (LID_Z + THIN + CLEAR) >= 3 * mm)


__main_part__ = SlidingBox
