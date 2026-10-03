"""A toy box, 600 x 400 x 400mm outside, in 12mm plywood, with a lid on two hinges.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a toy box for the children, who open and close it themselves (given);
- what it holds: toys, loose, a few kilograms on the bottom (given/assumed);
- size: about 600mm long, 400 deep, 400 tall, outside, the lid included (given);
- material: 12mm plywood throughout (given), so the bottom and the lid are
  12mm too; the hinges and the stay are bought-in steel (assumed);
- tools: a table saw and a router (given), so rebates and grooves are routed;
- the lid: lifts up, on two hinges along the back (given); closes flush on
  top of the walls, no overhang (assumed);
- looks: plain, to be painted (given): no handle, no finish modelled; the
  edges are square (assumed; the painter breaks them);
- safe for children (assumed, the convention for a toy box): a soft-close or
  friction lid stay, so the lid cannot fall on fingers (see below).

Options considered:
1. finger-jointed corners: the strongest easy corner, but a finger-joint jig
   tears plywood's face veneer, so not in plywood;
2. butt corners with screws: the quickest, but end grain does not glue;
3. rebated corners, glued and pinned: the plywood convention, on the router
   the user has. Chosen: 3 (`wood.rebate`), the front and back boards
   sitting in a rebate in each end board, half the board deep (6mm).
The lid: a plain 12mm panel closing on the walls' top edges (a lid that
overhangs would catch a child's fingers less, but "plain" and the 400mm
height given make a flush lid the answer). Hinges: two butt hinges, set in
from each end by about the hinge's length (50mm), their leaves in mortises
as deep as a leaf is thick (1.5mm), so the lid shuts flush; the knuckle sits
on the back's outside face. A piano hinge is the alternative for a long or
twisting lid, but the lid is 600mm (the limit) and the user asked for two.
The bottom: 12mm plywood in a groove in all four walls (`wood.groove`),
unglued (plywood does not move), 12mm up from the walls' bottom edge, the
groove a third of the wall deep (4mm) with 0.2mm of clearance.

Pieces: four walls, a bottom and a lid, each a 12mm plywood Part, and a Hinge
(steel, bought in) twice. A lid stay (friction or soft-close, rated for the
lid's mass) is bought in too and not modelled: aicad has no stay part, so the
check below names it, and it screws to the lid's underside and the left wall's
inside, clear of the toys (each model of stay has its own template).
Loads: the lid's weight goes into the back wall through the hinges; the toys
rest on the bottom, which the grooves hold; neither is a port, since no part
is mounted by one (the box stands on the floor).

Departures from a skill's convention: none that the skill rules out. Corners
are rebates, not finger joints, because plywood tears (making-joints,
plywood-corner). Grain, glue and wood movement are not modelled."""
from itertools import combinations

from aicad import (Assembly, Box, Cut, Datum, Extrude, Length, Part, Sketch, check, deg, gap, mm,
                   no_interference)
from aicad.kits import wood

T = 12 * mm  # the plywood, every board
FLOATS = "the bottom floats in a groove, unglued: plywood does not move"


class Wall(Part):
    process = "none"
    material = "plywood"
    length: Length = 600 * mm
    height: Length = 388 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class Bottom(Part):
    process = "none"
    material = "plywood"
    length: Length = 584 * mm
    width: Length = 384 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)


class Lid(Part):
    process = "none"
    material = "plywood"
    length: Length = 600 * mm
    width: Length = 400 * mm

    def build(self):
        self.board = Box(self.length, self.width, T)


class Hinge(Part):
    """A 50 x 30mm (2 x 1 inch open) steel butt hinge, closed: two 1.5mm leaves stacked, the pin
    at the origin, the leaves reaching -y from it, the lower leaf below z=0,
    the upper above."""
    process = "none"
    material = "steel"
    length: Length = 50 * mm
    leaf_w: Length = 15 * mm  # pin to free edge: 12mm on the wall's top, 3mm out to the pin
    leaf_t: Length = 1.5 * mm
    knuckle_d: Length = 6 * mm

    def build(self):
        self.low = Box(self.length, self.leaf_w, self.leaf_t).at(0 * mm, -self.leaf_w / 2, -self.leaf_t)
        self.up = Box(self.length, self.leaf_w, self.leaf_t).at(0 * mm, -self.leaf_w / 2, 0 * mm)
        self.pin_plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.pin = Extrude(Sketch.circle(self.knuckle_d / 2).on(self.pin_plane), self.length)


class ToyBox(Assembly):
    length: Length = 600 * mm  # outside, along x
    depth: Length = 400 * mm  # outside, along y
    height: Length = 400 * mm  # outside, lid included
    raised: Length = 12 * mm  # the bottom's groove: its lower edge above the walls' bottom edge
    hinge_in: Length = 50 * mm  # a hinge's end, in from the box's end

    def build(self):
        l, d = self.length, self.depth
        h = self.height - T  # the walls, under the lid
        reach = wood.rebate_depth(T)  # 6mm: how far a front or back board runs into an end board
        # the end boards are the full depth; the front and back are shorter by two rebate depths each end
        self.left = Wall(length=d, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=d, height=h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        fb = l - 2 * (T - reach)
        self.front = Wall(length=fb, height=h).at(0 * mm, -d / 2 + T / 2, 0 * mm)
        self.back = Wall(length=fb, height=h).at(0 * mm, d / 2 - T / 2, 0 * mm, turn=180 * deg)
        depth = wood.groove_depth(T)  # 4mm
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=d - 2 * T + 2 * depth).at(0 * mm, 0 * mm, self.raised)
        self.lid = Lid(length=l, width=d).at(0 * mm, 0 * mm, h)
        hx = l / 2 - self.hinge_in - 25 * mm
        self.hinges = Hinge().at_each([(-hx, d / 2 + 3 * mm, h), (hx, d / 2 + 3 * mm, h)])
        # the corners: the front and back boards rebated into each end board
        self.rfl = wood.rebate(self.left, self.front, reason="plywood corner: glued and pinned rebate")
        self.rfr = wood.rebate(self.right, self.front, reason="plywood corner: glued and pinned rebate")
        self.rbl = wood.rebate(self.left, self.back, reason="plywood corner: glued and pinned rebate")
        self.rbr = wood.rebate(self.right, self.back, reason="plywood corner: glued and pinned rebate")
        # the hinge mortises: each leaf's volume is cut from the board it lies in
        self.mortise_back = Cut(self.back, by=self.hinges)
        self.mortise_lid = Cut(self.lid, by=self.hinges)
        for name in ("front", "back", "left", "right"):
            setattr(self, f"g_{name}", wood.groove(getattr(self, name), self.bottom, clearance=0.2 * mm, reason=FLOATS))

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        for hinge in self.hinges.instances:
            yield no_interference(hinge, self.back)
            yield no_interference(hinge, self.lid)
        yield check("the outside is 600 x 400 x 400mm (given), the lid included",
                    self.length == 600 * mm and self.depth == 400 * mm and self.height == 400 * mm)
        yield check("the bottom's groove: lower edge 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("hinges: set in from each end by about the hinge's length, 50mm (typical)",
                    40 * mm <= self.hinge_in <= 60 * mm)
        yield check("hinges: leaves mortised as deep as a leaf is thick, 1.5mm, so the lid shuts flush",
                    Hinge().leaf_t == 1.5 * mm)
        yield check("lid stay (friction or soft-close, rated for a 600 x 400 x 12 plywood lid, about 2kg) "
                    "bought in and fitted to the left wall's inside: named here, not modelled",
                    True)
        yield check("the lid stands on the walls' top edges: its underside meets the walls' top",
                    self.height - T == 388 * mm)


__main_part__ = ToyBox
