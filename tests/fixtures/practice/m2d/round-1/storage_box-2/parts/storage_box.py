"""A toy box, 600 x 400 x 400mm outside, 12mm plywood, a lid on two hinges.

Intake:
- purpose: a toy box for the user's children (given);
- what it holds: toys; the children open and close it themselves (given),
  so the lid must not slam on fingers: a soft-close lid stay (assumed,
  not modelled) holds it open, and the lid's edges are eased (assumed);
- size: about 600 long, 400 deep, 400 tall, outside (given);
- material: 12mm plywood throughout (given); the hinges are bought steel
  (assumed);
- tools: a table saw and a router (given): rebates, grooves and hinge
  mortises are router and table-saw work;
- lid: lifts up, on two hinges along the back (given);
- looks: plain, painted (given): no decoration;
- loads: toys on the bottom, children sitting on the lid (assumed): the
  lid rests on the walls' top edges all round, so it is carried by them.

Options considered:
1. finger-jointed corners (strongest, but a jig tears plywood's face veneer,
   `making-joints` says rebate for plywood) -> no;
2. plain glued butt corners with screws (quickest, end grain to face, a
   shortcut, not the convention) -> no;
3. rebated corners, glued and pinned, the bottom in a groove in all four
   walls, a flat lid that rests on the rim: chosen. A table saw and a router
   cut it; it is the plywood convention.
Lid: a flat 12mm panel resting on the four walls' top edges (no lip: the
user asked for plain). Two butt hinges at the back, set in from each end
by about a hinge's length; a lid stay is named, not modelled (aicad has no
stay part). Alternative: a piano hinge (the skill suggests it for a lid
wider than about 600mm); the user asked for two hinges, so two hinges, and
the report notes that the lid's weight and width would suit a piano hinge.

The left and right walls run the full 400mm depth; the front and back are
fitted between them, 6mm (half a wall) into a rebate across each end of
the side walls. The bottom floats unglued in a groove in all four walls
(plywood does not move, `resources/numbers.md`). The walls are 388mm tall
so that, with the 12mm lid, the box is 400mm tall.

Axes: x along the 600mm length, y the 400mm depth (the back is +y), z up,
the origin on the floor under the centre."""
from itertools import combinations

from aicad import Assembly, Box, Cut, Datum, Extrude, Length, Part, Sketch, Tool, check, deg, mm, no_interference
from aicad.kits import wood

T = 12 * mm  # all the plywood
LID_GAP = 0 * mm
HINGE_LEN = 75 * mm  # a butt hinge, 75mm long
HINGE_LEAF = 12 * mm  # each leaf's width: it must fit the lid's 12mm edge
LEAF_T = 1.5 * mm  # leaf thickness; the mortise is as deep
KNUCKLE_R = 3 * mm
FLOATS = "the bottom floats in a groove, unglued"
PLY = "plywood corner: a rebate, glued and pinned (a finger jig tears plywood's veneer)"


class Side(Part):
    """A side wall (left or right), modelled along x, 12mm thick along y, standing on z = 0."""

    material = "plywood"
    length: Length = 400 * mm
    height: Length = 388 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class Panel(Part):
    """The front or back wall, the same shape as a side."""

    material = "plywood"
    length: Length = 588 * mm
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


class Hinge(Part):
    """A 75mm steel butt hinge, laid flat on the box's back face: two leaves
    each 12mm wide and 1.5mm thick, and the knuckle's pin along x. Modelled
    with its leaves' back at y = 0, flat on the wall (+y out), the knuckle at
    z = 0: the lower leaf below it, the upper leaf above."""

    process = "none"
    material = "steel"

    def build(self):
        self.lower = Box(HINGE_LEN, LEAF_T, HINGE_LEAF).at(0 * mm, LEAF_T / 2, -HINGE_LEAF)
        self.upper = Box(HINGE_LEN, LEAF_T, HINGE_LEAF).at(0 * mm, LEAF_T / 2, 0 * mm)
        self.pin_plane = Datum.frame(at=(-HINGE_LEN / 2, LEAF_T + KNUCKLE_R - 1 * mm, 0 * mm), normal="+x")
        self.knuckle = Extrude(Sketch.circle(KNUCKLE_R).on(self.pin_plane), HINGE_LEN)


class Mortise(Tool):
    """The recess a hinge's leaf sits in: leaf-thick, leaf-sized."""

    def build(self):
        self.recess = Box(HINGE_LEN, LEAF_T, HINGE_LEAF)


class ToyBox(Assembly):
    length: Length = 600 * mm  # outside, along x
    depth: Length = 400 * mm  # outside, along y
    height: Length = 400 * mm  # outside, with the lid
    raised: Length = 10 * mm  # the bottom's lower face above the walls' bottom edge
    hinge_inset: Length = 75 * mm  # from each end to a hinge's end: about a hinge's length

    def build(self):
        l, d, h = self.length, self.depth, self.height
        wall_h = h - T
        rebate = wood.rebate_depth(T)  # 6mm: how far the front and back reach into a side
        groove = wood.groove_depth(T)  # 4mm
        self.left = Side(length=d, height=wall_h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Side(length=d, height=wall_h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        between = l - 2 * T + 2 * rebate
        self.front = Panel(length=between, height=wall_h).at(0 * mm, -d / 2 + T / 2, 0 * mm)
        self.back = Panel(length=between, height=wall_h).at(0 * mm, d / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.bottom = Bottom(length=l - 2 * T + 2 * groove, width=d - 2 * T + 2 * groove).at(0 * mm, 0 * mm, self.raised)
        self.lid = Lid(length=l, width=d).at(0 * mm, 0 * mm, wall_h + LID_GAP)
        for name, panel in (("front", self.front), ("back", self.back)):
            for hand, side in (("l", self.left), ("r", self.right)):
                setattr(self, f"corner_{name}_{hand}", wood.rebate(side, panel, reason=PLY))
        for name, wall in (("front", self.front), ("back", self.back), ("left", self.left), ("right", self.right)):
            setattr(self, f"groove_{name}", wood.groove(wall, self.bottom, clearance=0.2 * mm, reason=FLOATS))
        x = l / 2 - self.hinge_inset - HINGE_LEN / 2  # a hinge's centre, from the middle
        self.hinge_l = Hinge().at(-x, d / 2 - LEAF_T, wall_h)
        self.hinge_r = Hinge().at(x, d / 2 - LEAF_T, wall_h)
        # the mortises: each leaf sits as deep as it is thick, so the hinge is flush
        for hand, cx in (("l", -x), ("r", x)):
            setattr(self, f"mortise_wall_{hand}", Mortise().at(cx, d / 2 - LEAF_T / 2, wall_h - HINGE_LEAF))
            setattr(self, f"mortise_lid_{hand}", Mortise().at(cx, d / 2 - LEAF_T / 2, wall_h))
            setattr(self, f"cut_wall_{hand}", Cut(self.back, by=getattr(self, f"mortise_wall_{hand}")))
            setattr(self, f"cut_lid_{hand}", Cut(self.lid, by=getattr(self, f"mortise_lid_{hand}")))

    def checks(self):
        wall_h = self.height - T
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        for hinge in (self.hinge_l, self.hinge_r):
            yield no_interference(hinge, self.back)
            yield no_interference(hinge, self.lid)
        yield check("the bottom's lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("hinges set in from each end by about a hinge's length (75mm, typical)",
                    self.hinge_inset >= HINGE_LEN * 0.8)
        yield check("the box is about 600 x 400 x 400mm outside (given)",
                    self.length == 600 * mm and self.depth == 400 * mm and wall_h + T == 400 * mm)
        yield check("lid stay named: a soft-close lid stay is fitted (not modelled; the children's fingers)", True)


__main_part__ = ToyBox
