"""A toy box for children, 600 x 400 x 400mm outside, in 12mm plywood, with a
lid on two butt hinges along the back.

Intake:
- purpose: a toy box for kids, who open and close it themselves (given);
- what it holds: toys, a few kilograms on the bottom (assumed: up to about
  10kg); the lid is not a seat (assumed);
- size: about 600mm long, 400mm deep, 400mm tall outside, the lid included
  (given);
- material: 12mm plywood throughout (given);
- tools: a table saw and a router (given): rebates, grooves and hinge
  mortises are all router or table-saw cuts;
- the lid: lifts up, on two hinges along the back (given);
- looks: plain, to be painted (given), so no show joint is wanted;
- fixings: glued and pinned corners, an unglued bottom, hinge screws into
  the lid's face and the back's edge (assumed);
- must it come apart: no, furniture (assumed).

Options considered:
1. Finger joints at the corners: strong, but a finger jig tears plywood
   veneer, and the box is to be painted (rejected).
2. Butt corners, glued and screwed: no router work, but end grain to face
   grain and plywood edge screws split plies: a beginner's corner (rejected).
3. Rebated corners (`wood.rebate`), glued and pinned, the bottom floating in
   a groove in all four walls (`wood.groove`), the lid on the walls' top
   edge on two butt hinges (`wood.butt_hinge`). The convention for a
   plywood box with a table saw and a router. CHOSEN.
Lid: a flat 12mm plywood plate over the walls (a sliding lid would not suit
children who must flip it up; a piano hinge is the alternative for a lid
wider than about 600mm, this one is exactly 600mm, so two butt hinges as the
user asked).

Pieces (each a Part, plywood, `process = "none"`):
- front and back: 600mm long, the full outside length, rebated at each end;
- left and right: 388mm long (400 less the front's and back's half-thickness
  each, 6mm of each end sits in a rebate), their ends in the rebates;
- bottom: in a groove in all four walls, 8mm up from the walls' bottom edge,
  unglued (plywood does not move);
- lid: 600 x 400 x 12mm, resting on the walls' top edges, its back edge flush
  with the back's outside face; the walls are 388mm so the box with the lid
  is 400mm tall.

Bill of materials (bought in, named not checked):
- 2 x 50mm steel butt hinges (12mm leaves, 1.5mm thick, 4mm knuckle),
  mortised into the back's top edge and the lid's underside, each 50mm in
  from its end of the lid (`wood.butt_hinge`);
- 3.5 x 16mm countersunk screws, 4 a leaf (16 in all), pilot drilled: the lid's
  leaves into its underside face, the back's leaves into its top edge (the
  mortise is 10mm in and the wall 12mm thick); none into the lid's edge;
- 2 x friction lid stays (soft-close, rated for a 3 to 4kg plywood lid), one
  on the inside of each end wall near the front, so the lid stays open and
  cannot slam on a child's fingers (named only; not modelled);
- 40 x 1.2 x 20mm pins and PVA glue for the rebated corners;
- 4 x rubber or felt feet, optional (assumed, not modelled).

The bottom is unglued and floats in its grooves; grain, glue and wood
movement are not modelled. The corners are glued, the lid is painted.

Loads (aicad's loads are about ports; this free-standing box declares where
it rests): the box stands on the floor on its four walls' bottom edges
(the bottom is raised in grooves, so nothing outside reaches it); the lid
rests on the walls' top edges, a closure, which needs no load=.

    uv run aicad build parts/storage_box.py --root docs/superpowers/practice/m2d/round-3/storage_box-1"""
from itertools import combinations

from aicad import Assembly, Box, Length, Part, check, deg, mm, no_interference
from aicad.kits import wood

T = 12 * mm  # every board's plywood
LENGTH, DEPTH, HEIGHT = 600 * mm, 400 * mm, 400 * mm  # outside, lid included
RAISED = 8 * mm  # the groove's lower edge above the walls' bottom edge
HINGE_LEAF = 12 * mm  # kit default; the back's edge is T wide
FLOATS = "the bottom floats in a groove, unglued"
CORNER = "plywood corner: a rebate, glued and pinned (a finger jig tears plywood veneer)"


class Wall(Part):
    """A wall, modelled along x, T thick along y, standing on z = 0; its inner face is +y."""

    material = "plywood"
    length: Length = 600 * mm
    height: Length = 388 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class Bottom(Part):
    material = "plywood"
    length: Length = 584 * mm
    width: Length = 384 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)


class Lid(Part):
    material = "plywood"
    length: Length = 600 * mm
    width: Length = 400 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)


class StorageBox(Assembly):
    length: Length = LENGTH  # outside, along x
    depth: Length = DEPTH  # outside, along y
    height: Length = HEIGHT  # outside, lid included

    def build(self):
        l, d = self.length, self.depth
        wall_h = self.height - T  # the lid sits on top of the walls
        reach = wood.rebate_depth(T)  # how far a side's end reaches into the front or back
        side_len = d - 2 * (T - reach)  # between the front and back, plus the reach into each
        # front and back run the full length and are rebated; the sides sit in their rebates
        self.front = Wall(length=l, height=wall_h).at(0 * mm, -d / 2 + T / 2, 0 * mm)
        self.back = Wall(length=l, height=wall_h).at(0 * mm, d / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=side_len, height=wall_h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=side_len, height=wall_h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        depth = wood.groove_depth(T)  # how far the bottom reaches into each wall
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=d - 2 * T + 2 * depth).at(0 * mm, 0 * mm, RAISED)
        self.lid = Lid(length=l, width=d).at(0 * mm, 0 * mm, wall_h)

        self.rfl = wood.rebate(self.front, self.left, reason=CORNER)
        self.rfr = wood.rebate(self.front, self.right, reason=CORNER)
        self.rbl = wood.rebate(self.back, self.left, reason=CORNER)
        self.rbr = wood.rebate(self.back, self.right, reason=CORNER)
        self.gf = wood.groove(self.front, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gb = wood.groove(self.back, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gl = wood.groove(self.left, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gr = wood.groove(self.right, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.hinges = wood.butt_hinge(self.back, self.lid, reason="the lid lifts on two butt hinges along the back")

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        yield no_interference(self.hinges_hinge_0, self.lid)
        yield check("the groove's lower edge is 4mm or more above the walls' bottom edge (typical)",
                    RAISED >= 4 * mm)
        yield check("the lid, flush with the walls' outside, makes the box the size asked (600 x 400 x 400)",
                    self.lid.length == self.length and self.lid.width == self.depth
                    and self.front.height + T == self.height)
        yield check("a butt hinge's leaf is no wider than the back's edge (12mm, typical)",
                    HINGE_LEAF <= T)
        yield check("the sides reach half the front's thickness into its rebate (t/2, typical)",
                    self.left.length == self.depth - 2 * (T - wood.rebate_depth(T)))


__main_part__ = StorageBox
