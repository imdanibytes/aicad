"""A toy box for children, 600 x 400 x 400mm outside, in 12mm plywood, with a
lid on two butt hinges along the back.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a toy box for the children's room (given);
- what it holds: toys; the children open and close it themselves (given). Up
  to about 15kg of toys on the bottom, and a child may sit or lean on the
  lid (assumed: a generous everyday load);
- size: about 600mm long, 400mm deep, 400mm tall, outside, the lid included
  (given; the lid is the top 12mm of the 400);
- material: 12mm plywood throughout (given), painted (given);
- tools: a table saw and a router (given), so rebates, grooves and the hinge
  mortises are all cut with what the user has;
- the lid: lifts up on two hinges along the back (given);
- plain or fancy: plain, painted (given); no feet or handles (assumed), a
  finger notch in the front wall's top edge lets a small hand under the lid
  (assumed);
- must it come apart: no, it is glued and pinned (assumed, furniture).

Options considered:
1. glued butt corners with screws: the least work, but plywood edge screws
   split the plies, and end grain does not glue (a beginner's corner);
2. finger joints: the strongest corner, but a finger jig tears plywood's
   face veneer (making-joints);
3. rebated corners (`wood.rebate`), glued and pinned: the plywood convention,
   cut on the table saw; the bottom floats in a groove in all four walls;
4. a piano hinge along the back instead of two butt hinges: better for a
   lid that must not twist, and the lid is borderline for it (600mm), but
   the user asked for two hinges (given).
Chosen: 3 with two butt hinges, as asked, and a soft-close lid stay, the
safety measure for a children's box (it also stops the lid slamming on
fingers). A 12mm back edge only takes a small butt hinge, so the hinges are
small ones, 40mm long and 12mm a leaf, one leaf in each mortise.

Pieces (a cutting list): front and back, 600 x 388 (rebated at each end);
left and right, 388 x 388; a bottom, 584 x 384; a lid, 600 x 400; all 12mm
plywood; two brass butt hinges (bought in, modelled for the mortises).

How it joins:
- the front and back are the rebated boards `a` (they keep the full 600mm
  length), the sides sit in the rebates `b` (`wood.rebate`), 6mm deep, glued
  and pinned (not modelled);
- the bottom floats in a groove in all four walls (`wood.groove`), a third of
  the wall deep, 10mm up from the walls' bottom edge, unglued, plywood so it
  does not move;
- the lid sits on the walls' top edges. One hinge leaf sits in a mortise in
  the back wall's top edge, the other in a mortise in the lid's underside,
  both cut with the router, each 1.5mm deep, the leaf's thickness; the
  knuckle's centre is on the joint line, 2mm behind the back face. Each hinge
  is set in from its end by one hinge length (40mm).

Bill of materials (bought in):
- 2 x 40mm brass butt hinges, 25mm open (12mm a leaf), 1.5mm leaves, mortised;
- 12 x No. 4 x 10mm brass countersunk screws for the hinges, into the faces
  of the mortises (never into the lid's plywood edge);
- 1 x soft-close lid stay (a gas or friction stay) rated for the lid's
  weight, 12mm plywood 600 x 400, about 1.7kg (measured), mounted inside the left wall
  where it does not foul the toys;
- glue and 18mm brads for the corners, paint.

Departures from a skill's convention, and why:
- making-joints puts a butt hinge's leaf in a mortise "one hinge length in"
  from the end and sizes nothing else; here the hinges are small ones, 40mm
  long with 12mm leaves, because a 12mm back edge cannot take a wider leaf
  (the user said 12mm throughout, so the back and the lid cannot be
  thicker);
- making-joints names a piano hinge for a lid of 600mm or more, or one that
  must not twist; the user asked for two hinges (given), so a piano hinge is
  the alternative to offer, not the design;
- the soft-close lid stay is named in the bill of materials, not modelled
  (aicad has no stay part), and the finger notch's size is a typical guess;
- the hinges' knuckles stand 4mm behind the back face, so the model's
  bounding box is 404mm deep; the wood is 400mm.

    uv run aicad build parts/storage_box.py --root docs/superpowers/practice/m2d/round-2/storage_box-2
"""
from itertools import combinations

from aicad import Assembly, Box, Datum, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference
from aicad.kits import wood

T = 12 * mm  # all the plywood
LEAF = 12 * mm  # a hinge leaf's width, from the knuckle's centre
LEAF_T = 1.5 * mm  # the leaf's thickness, and its mortise's depth
HINGE_L = 40 * mm  # a hinge's length
BEHIND = 2 * mm  # the knuckle's centre behind the back's outside face: its radius, so it just clears
KNUCKLE_R = 2 * mm
MORTISE_W = LEAF - BEHIND  # the leaf's width inside the back face, in the mortise
FLOATS = "the bottom floats in a groove, unglued"


class Wall(Part):
    """A wall, its length along x, 12mm thick along y, standing on z = 0, its inside face +y."""

    process = "none"
    material = "plywood"
    length: Length = 600 * mm
    height: Length = 388 * mm
    notch_w: Length = 0 * mm  # a finger notch in the top edge, centred; 0 for none
    notch_h: Length = 20 * mm
    hinge_x: Length = 0 * mm  # the hinges' centres, +- this from the middle; 0 for no mortises

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("outside", self.board.front)  # n -y: the face that is outside the box
        self.port("foot", self.board.bottom, load="up")  # the floor holds the box up through the walls' bottom edges
        if self.notch_w > 0 * mm:
            # the notch goes right through the wall's thickness, notch_h down from the top edge
            self.notch = Extrude(Sketch.rect(self.notch_w, T + 2 * mm).on(self.board.top), self.notch_h, cut=True)
        if self.hinge_x > 0 * mm:
            # on the top edge, u +x and v +y (the inside face): the mortise is the outer 10mm of the edge
            at_v = -T / 2 + MORTISE_W / 2
            self.mortises = Extrude(
                Sketch.rect(HINGE_L, MORTISE_W).on(self.board.top, offset=(0 * mm, at_v)).at_each(
                    [(-self.hinge_x, 0 * mm), (self.hinge_x, 0 * mm)]),
                LEAF_T, cut=True)
            # the mortise floors, where the leaves lie: this wall is turned 180deg, so [0] is at world +x
            self.port("mortise_0", self.mortises[0].end)
            self.port("mortise_1", self.mortises[1].end)


class Bottom(Part):
    process = "none"
    material = "plywood"
    length: Length = 584 * mm
    width: Length = 384 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)
        self.port("floor", self.board.top, load="down")  # the toys stand on it


class Lid(Part):
    process = "none"
    material = "plywood"
    length: Length = 600 * mm
    depth: Length = 400 * mm
    hinge_x: Length = 240 * mm

    def build(self):
        self.board = Box(self.length, self.depth, T)
        # the underside: n -z, u -x, v +y. The back edge is +y: the mortises are the outer 10mm of it.
        at_v = self.depth / 2 - MORTISE_W / 2
        self.mortises = Extrude(
            Sketch.rect(HINGE_L, MORTISE_W).on(self.board.bottom, offset=(0 * mm, at_v)).at_each(
                [(-self.hinge_x, 0 * mm), (self.hinge_x, 0 * mm)]),
            LEAF_T, cut=True)
        # the mortise ceilings, where the leaves lie: on the underside u is -x, so [0] is at world +x
        self.port("mortise_0", self.mortises[0].end)
        self.port("mortise_1", self.mortises[1].end)
        self.port("top", self.board.top, load="down")  # a child sits on it; the walls' top edges carry it


class Hinge(Part):
    """A brass butt hinge, closed, its knuckle's axis along x through the origin, the leaves
    extending toward -y, one above the joint line (z > 0) and one below."""

    process = "none"
    material = "brass"

    def build(self):
        self.leaf_lower = Box(HINGE_L, LEAF, LEAF_T).on(self.origin, offset=(0 * mm, -LEAF / 2), lift=-LEAF_T)
        self.leaf_upper = Box(HINGE_L, LEAF, LEAF_T).on(self.origin, offset=(0 * mm, -LEAF / 2))
        self.axis = Datum.frame(at=(-HINGE_L / 2, 0 * mm, 0 * mm), normal="+x")
        self.knuckle = Extrude(Sketch.circle(KNUCKLE_R).on(self.axis), HINGE_L)
        self.port("leaf_under", self.leaf_lower.bottom)  # lies on the back's mortise floor
        self.port("leaf_over", self.leaf_upper.top)  # lies on the lid's mortise ceiling


class ToyBox(Assembly):
    length: Length = 600 * mm  # outside, along x
    width: Length = 400 * mm  # outside, along y
    height: Length = 400 * mm  # outside, with the lid
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge
    hinge_x: Length = 240 * mm  # each hinge's centre from the middle: one hinge length in from its end

    def build(self):
        l, w = self.length, self.width
        h = self.height - T  # the walls, below the lid
        rebate = wood.rebate_depth(T)  # 6mm: how far a side reaches into the front and back
        side_len = w - 2 * (T - rebate)  # 388mm
        self.front = Wall(length=l, height=h, notch_w=60 * mm).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Wall(length=l, height=h, hinge_x=self.hinge_x).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=side_len, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=side_len, height=h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        depth = wood.groove_depth(T)  # 4mm: how far the bottom reaches into each wall
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=w - 2 * T + 2 * depth).at(0 * mm, 0 * mm, self.raised)
        self.lid = Lid(length=l, depth=w, hinge_x=self.hinge_x).at(0 * mm, 0 * mm, h)
        # the hinges: the knuckle's axis 2mm behind the back face (y = w/2 + 2mm), on the joint line (z = h)
        self.hinge_l = Hinge().at(-self.hinge_x, w / 2 + BEHIND, h)
        self.hinge_r = Hinge().at(self.hinge_x, w / 2 + BEHIND, h)

        why = "plywood corner: a rebate, glued and pinned (a finger jig tears the veneer)"
        self.rfl = wood.rebate(self.front, self.left, reason=why)
        self.rfr = wood.rebate(self.front, self.right, reason=why)
        self.rbl = wood.rebate(self.back, self.left, reason=why)
        self.rbr = wood.rebate(self.back, self.right, reason=why)
        for name, wall in (("front", self.front), ("back", self.back), ("left", self.left), ("right", self.right)):
            setattr(self, f"g_{name}", wood.groove(wall, self.bottom, clearance=0.2 * mm, reason=FLOATS))

    def checks(self):
        walls = [self.front, self.back, self.left, self.right]
        parts = [*walls, self.bottom, self.lid, self.hinge_l, self.hinge_r]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        # each hinge's leaves lie on the back's mortise floor and the lid's mortise ceiling (measured)
        for hinge, i in ((self.hinge_r, 0), (self.hinge_l, 1)):
            yield gap(hinge.leaf_under, getattr(self.back, f"mortise_{i}"), at_most=0.01 * mm)
            yield gap(hinge.leaf_over, getattr(self.lid, f"mortise_{i}"), at_most=0.01 * mm)
        yield check("the finger notch lets a fingertip under the lid: 15mm or more high, 40mm or more wide (typical)",
                    self.front.notch_h >= 15 * mm and self.front.notch_w >= 40 * mm)
        yield check("the groove's lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        # the given size, measured between the built boards' faces, not from the parameters
        yield gap(self.left.outside, self.right.outside, at_least=599.9 * mm, at_most=600.1 * mm)
        yield gap(self.front.outside, self.back.outside, at_least=399.9 * mm, at_most=400.1 * mm)
        yield gap(self.front.foot, self.lid.top, at_least=399.9 * mm, at_most=400.1 * mm)
        # hinges: each set in from the end of its board by about one hinge length (typical)
        end = self.length / 2 - (self.hinge_x + HINGE_L / 2)
        yield check("each hinge is set in from the box's end by about one hinge length (typical)",
                    0.75 * HINGE_L <= end <= 1.25 * HINGE_L)
        yield check("each hinge's leaf fits the back wall's 12mm top edge", LEAF - BEHIND <= T)


__main_part__ = ToyBox
