"""A toy box, 600 x 400 x 400mm outside, in 12mm plywood, with a lid on two
butt hinges along the back. For the user's children, painted.

Intake:
- purpose: a toy box for the user's children (given);
- what it holds: toys, tipped in and pulled out; the children open and close
  it themselves, so the lid must not slam on fingers (given);
- what it carries: a few kilograms of toys on the bottom, a child may sit on
  or lean on the lid (assumed);
- size: about 600 long, 400 deep and 400 tall outside, the 400 including the
  lid (given: 600 x 400 x 400; the lid inside the 400 assumed);
- material: 12mm plywood throughout (given);
- tools: a table saw and a router (given), so: rebates and grooves, no
  finger-joint jig, no dovetails;
- lid: lifts up, two hinges along the back (given);
- plain or fancy: plain, painted (given); the corners need not show (assumed);
- process: furniture, `process = "none"` (assumed).

Options considered:
1. Butt corners, glued and screwed: simplest, but end grain to plywood face,
   a beginner's corner (rejected: `making-joints` never a plain butt).
2. Finger joints: strong in solid wood, but a jig tears plywood's face veneer
   (rejected for plywood).
3. Rebated corners (`wood.rebate`), the bottom floating in grooves
   (`wood.groove`), the lid on two butt hinges (`wood.butt_hinge`), a lid stay.
   Chosen: the plywood convention, all cut with a table saw and a router.
4. A continuous (piano) hinge: for a lid wider than about 600mm; this lid is
   600mm, the user asked for two hinges, and a stay controls it: butt hinges
   (given) chosen, a piano hinge is the alternative.

Pieces (one Part per board; every one 12mm plywood):
- front and back: the full 600mm long, rebated at each end;
- left and right: 388mm long (400 less the two rebate overlaps' remainders),
  their ends sit in the front's and back's rebates;
- bottom: floats unglued in a 4mm groove in all four walls, 10mm above the
  walls' bottom edges, 0.2mm clearance a face;
- lid: 600 x 400, resting on the four walls' top edges, its back edge flush
  with the back's outside face; the box is 388mm of walls plus the 12mm lid,
  400mm tall.
Hinges: `wood.butt_hinge(back, lid)` mortises one leaf into the back's top edge
and one into the lid's underside, open through the back's outside face, each
50mm hinge set in 50mm from its end.

Bill of materials (bought-in; named, not checked):
- 2 x 50mm steel butt hinges (12mm leaves, 1.5mm thick, 4mm knuckle),
  mortised, screwed with short screws (never into the lid's edge: into the
  back's top face and the lid's underside);
- 1 x soft-close lid stay (a friction or soft-close stay for a 3 to 5kg
  lid), fitted inside, clear of the toys (so the lid cannot slam on fingers);
- PVA glue and brads or pins at each rebate; the bottom unglued; paint.
Grain and glue are not modelled.

Departures from `making-joints`: none intended. The lid is not rebated or
framed (a plain 12mm plywood lid); a 600mm lid is at the limit where a piano
hinge would be chosen, so the stay carries the control (stated, not modelled).
"""
from itertools import combinations

from aicad import Assembly, Box, Length, Part, check, deg, gap, mm, no_interference
from aicad.kits import wood

T = 12 * mm  # every board's plywood
FLOATS = "the bottom floats in a groove, unglued"
HINGE = 50 * mm  # a narrow butt hinge: its length
INSET = 50 * mm  # each hinge set in from its end of the lid
LEAF = 12 * mm  # each leaf, from the knuckle's centre
RABBET = "plywood corner: a rebate (a finger jig tears the veneer); glued and pinned"


class Wall(Part):
    """A wall along x, T thick along y, standing on z = 0, its inner face +y."""

    material = "plywood"
    length: Length = 600 * mm
    height: Length = 388 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("foot", self.board.bottom, load="up")  # the floor holds the box up through it


class Bottom(Part):
    material = "plywood"
    length: Length = 584 * mm
    width: Length = 384 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)
        self.port("floor", self.board.top, load="down")  # the toys


class Lid(Part):
    material = "plywood"
    length: Length = 600 * mm
    width: Length = 400 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)


class ToyBox(Assembly):
    length: Length = 600 * mm  # outside, along x
    width: Length = 400 * mm  # outside, along y
    height: Length = 400 * mm  # outside, the lid included
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge

    @property
    def wall_h(self) -> Length:
        return self.height - T  # the lid sits on top

    def build(self):
        l, w, h = self.length, self.width, self.wall_h
        r = wood.rebate_depth(T)  # how far a side reaches into the front's and back's end
        side_len = w - 2 * (T - r)
        self.front = Wall(length=l, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Wall(length=l, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=side_len, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=side_len, height=h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        depth = wood.groove_depth(T)  # 4mm: how far the bottom reaches into each wall
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=w - 2 * T + 2 * depth).at(0 * mm, 0 * mm, self.raised)
        self.lid = Lid(length=l, width=w).at(0 * mm, 0 * mm, h)
        self.cfl = wood.rebate(self.front, self.left, reason=RABBET)
        self.cfr = wood.rebate(self.front, self.right, reason=RABBET)
        self.cbl = wood.rebate(self.back, self.left, reason=RABBET)
        self.cbr = wood.rebate(self.back, self.right, reason=RABBET)
        self.gf = wood.groove(self.front, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gb = wood.groove(self.back, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gl = wood.groove(self.left, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gr = wood.groove(self.right, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.hinges = wood.butt_hinge(self.back, self.lid, length=HINGE, leaf=LEAF, inset=INSET, reason="the lid lifts on two butt hinges, one leaf in the back's top edge and one in the lid's underside")

    def checks(self):
        boards = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(boards, 2):
            yield no_interference(a, b)
        yield check("the groove's lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("each butt hinge is set in about one hinge length from the lid's end (typical)",
                    0.75 * HINGE <= INSET <= 1.5 * HINGE)
        yield check("a hinge leaf is no wider than the back's 12mm edge, from the knuckle's centre", LEAF <= T)
        yield check("12mm plywood throughout (given)", T == 12 * mm)
        yield check("the walls and the lid make the 400mm outside height (given)", self.wall_h + T == self.height)


__main_part__ = ToyBox
