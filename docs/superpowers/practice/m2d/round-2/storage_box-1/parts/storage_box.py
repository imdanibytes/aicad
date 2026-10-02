"""A toy box, 600 x 400 x 400mm outside, in 12mm plywood, with a lid on two
hinges along the back.

Intake (given = from the user, assumed = by the designer):
- purpose: a toy box for children, who open and close it themselves (given);
- what it holds: toys, loose, resting on the bottom, a few kg to perhaps
  10kg (assumed); a child may sit on the lid (assumed, so the lid is
  loaded down);
- size: about 600 long, 400 deep, 400 tall, outside (given); the lid is
  part of the 400, so the walls are 388 tall;
- material: 12mm plywood throughout (given); process "none", furniture;
- tools: a table saw and a router (given): rebates and grooves are
  router/table-saw cuts, so no finger-joint jig is needed;
- the lid: lifts up, on two hinges along the back (given);
- looks: plain, painted (given): the edges are not hidden, only painted;
- fixings: glue and 30mm brads or screws in the rebates (assumed).

Options considered:
1. butt-jointed plywood walls, screwed: the quickest, but screws go into
   end-on plies, which split and pull out; refused by `making-joints`;
2. finger joints: the strongest corner in solid wood, but a jig tears
   plywood veneer (`making-joints`);
3. rebated corners, the bottom in a groove in all four walls, the lid a
   plain 12mm panel on top with two butt hinges: easy with a table saw
   and a router, long grain to long grain in every glue line.
Chosen: 3. The front and back walls run the full 600 (the two `a` boards
of each `wood.rebate`), the two end walls are 388 so each reaches 6mm into
a rebate in the front and the back.

Pieces (one Part each, all 12mm plywood, `process = "none"`):
- front, back: 600 x 12 x 388, rebated at each end, grooved for the bottom;
- left, right: 388 x 12 x 388 (reach into the rebates), grooved for the bottom;
- bottom: 584 x 384 x 12, floating unglued in a groove in all four walls;
- lid: 600 x 400 x 12, resting on the walls' top edges; two hinge mortises
  in its underside along the back edge.

Bill of materials (bought in, not modelled): two 50mm steel butt hinges
(leaf 10mm wide, 1.5mm thick: the leaf is narrower than the 12mm back
wall's edge), their screws (no. 4 x 12mm, short, so they do not break
through the 12mm plywood), and one soft-close lid stay (a friction or
gas stay) on each side or a single lid-support stay, rated for a 600 x
400 x 12mm plywood lid (about 3kg), so the lid cannot slam on a child's
fingers. Glue and brads for the rebates; paint.

Hinges: butt hinges, one leaf in a mortise in the back wall's top edge,
the other in a mortise in the lid's underside along its back edge, the
knuckle just behind the back face, its centre on the joint line. Each is
set in from the end by about its own length (50mm). A piano hinge would
also suit a 600mm lid, but the user asked for two hinges. aicad has no
hinge or stay part: the mortises are modelled, the hardware is named.

Departures from a skill's convention: none beyond what the skills say a
hinged lid needs; the stay is named, not modelled (aicad has no stay
part)."""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, mm, no_interference
from aicad.kits import wood

T = 12 * mm  # every board
HINGE_LEN = 50 * mm
LEAF_W = 10 * mm  # the leaf's width: less than the back wall's 12mm edge
LEAF_T = 1.5 * mm  # a leaf's thickness: each mortise is this deep, so the lid closes flush
HINGE_X = 225 * mm  # a hinge's centre from the middle: 50mm in from each end of the 600mm
GLUE = "the bottom floats in a groove, unglued: plywood does not move, so it is cut to the groove"


class Wall(Part):
    material = "plywood"
    length: Length = 600 * mm
    height: Length = 388 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class BackWall(Wall):
    """The back wall: its top edge takes a hinge leaf at each hinge."""

    def build(self):
        super().build()
        # on the top: u +x, v +y, centred in the 12mm
        for i, x in enumerate((-HINGE_X, HINGE_X)):
            setattr(self, f"mortise_{i}", Extrude(
                Sketch.rect(HINGE_LEN, LEAF_W).on(self.board.top, offset=(x, 0 * mm)), LEAF_T, cut=True))


class Bottom(Part):
    material = "plywood"
    length: Length = 584 * mm
    width: Length = 384 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)
        self.port("floor", self.board.top, load="down")  # the toys press down on it
        self.port("feet", self.board.bottom, load="up")  # the floor holds the box up


class Lid(Part):
    material = "plywood"
    length: Length = 600 * mm
    width: Length = 400 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)
        # underside: n -z, u -x, v +y; the hinges sit along the back edge (+y), centred in the back wall's 12mm
        for i, x in enumerate((-HINGE_X, HINGE_X)):
            setattr(self, f"mortise_{i}", Extrude(
                Sketch.rect(HINGE_LEN, LEAF_W).on(self.board.bottom, offset=(x, self.width / 2 - T / 2)),
                LEAF_T, cut=True))
        self.port("top", self.board.top, load="down")  # a child may sit on it


class ToyBox(Assembly):
    length: Length = 600 * mm  # outside, along x
    width: Length = 400 * mm  # outside, along y
    height: Length = 400 * mm  # outside, with the lid
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge

    def build(self):
        l, w = self.length, self.width
        h = self.height - T  # the walls, under the lid
        self.front = Wall(length=l, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = BackWall(length=l, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        side = w - 2 * (T - wood.rebate_depth(T))  # between the front's and back's outside faces, less 2 x 6mm
        self.left = Wall(length=side, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=side, height=h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        groove = wood.groove_depth(T)  # 4mm: how far the bottom reaches into each wall
        self.bottom = Bottom(length=l - 2 * T + 2 * groove, width=w - 2 * T + 2 * groove).at(
            0 * mm, 0 * mm, self.raised)
        self.lid = Lid(length=l, width=w).at(0 * mm, 0 * mm, h)
        why = "plywood corner: a rebate (a finger jig tears the veneer), glued and pinned"
        self.fl = wood.rebate(self.front, self.left, reason=why)
        self.fr = wood.rebate(self.front, self.right, reason=why)
        self.bl = wood.rebate(self.back, self.left, reason=why)
        self.br = wood.rebate(self.back, self.right, reason=why)
        self.gf = wood.groove(self.front, self.bottom, clearance=0.2 * mm, reason=GLUE)
        self.gb = wood.groove(self.back, self.bottom, clearance=0.2 * mm, reason=GLUE)
        self.gl = wood.groove(self.left, self.bottom, clearance=0.2 * mm, reason=GLUE)
        self.gr = wood.groove(self.right, self.bottom, clearance=0.2 * mm, reason=GLUE)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        yield check("the groove's lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("a hinge leaf (10mm) fits the back wall's 12mm edge", LEAF_W <= T)
        yield check("each hinge is set in from its end by about its own length (50mm, typical)",
                    abs((self.length / 2 - HINGE_X - HINGE_LEN / 2) - HINGE_LEN) <= 5 * mm)
        yield check("each mortise is as deep as the leaf is thick, so the lid closes flush (typical)",
                    LEAF_T <= 2 * mm)


__main_part__ = ToyBox
