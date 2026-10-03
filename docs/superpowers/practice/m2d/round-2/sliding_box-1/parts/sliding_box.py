"""A pencil box with a sliding lid, 150 x 100 x 70mm outside, in birch plywood.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a small box for pencils and pens, lying flat, on a desk (given);
- outside size: about 150 long (x), 100 wide (y), 70 tall (z) (given);
- material: 9mm birch plywood for the walls; 4mm birch plywood for the thin
  pieces, the lid and the bottom (given: they have both);
- tools: a table saw and a router table (given): rebates, grooves and
  dados are all cut on those;
- looks: plain (given): no decoration, no hardware;
- what it carries: pencils and pens, a few hundred grams on the bottom
  (assumed); the lid carries nothing but its own weight (assumed);
- finish and glue: PVA glue at the corners, brads or pins optional; the
  bottom and the lid are never glued (assumed); grain, glue and finish are
  not modelled.

Options considered:
1. Finger-jointed corners: the strongest easy corner in solid wood, but a
   finger jig tears the face veneer of plywood (making-joints: plywood).
2. Mitred corners with splines: hides the end grain, but a mitre slightly
   off shows the plywood's core, and it needs a jig and splines.
3. Rebated corners (chosen): the convention for a plywood box, cut on the
   table saw or router table the user has; long grain glues to the face of
   the plywood, and the step hides one end's plies.
And for the lid: a hinged lid (needs hinges, and a stay, which the user did
not ask for; plain) or a lid that slides out in grooves (asked for, given).
A bevelled lid and a lid rebated to a tongue were also considered; a flat
4mm panel in narrow grooves is the plainest. Chosen: the flat panel.

Pieces (one Part per board, all birch plywood, `process = "none"`):
- front, back: the long walls, 150 x 9 x 70mm, full outside length (these
  are the boards cut by the rebates);
- left: a short end wall, 91 x 9 x 70mm, its ends in the rebates;
- right: the lowered end wall, 91 x 9 x 62.7mm: its top is at the bottom
  of the lid's grooves so the lid slides out over it;
- bottom: 4mm plywood floating, unglued, in a groove in all four walls;
- lid: 4mm plywood, unglued, sliding in grooves in front, back and left.
The lid slides out toward +x, the right end, along its length: the grain
(face grain) runs along the box for the lid and the long walls.

Joints (all from the wood kit, `aicad skill making-joints`):
- corners: four `wood.rebate` (the long walls get the step; the end walls
  reach in half a wall's thickness: `wood.rebate_depth(9mm)` = 4.5mm);
- the bottom: `wood.groove` in all four walls, 3mm deep (a third of the
  wall), its lower edge 5mm above the walls' bottom edge (4mm or more);
- the lid: `wood.groove` in front, back and left with 0.15mm clearance a
  face, so the tongue is 0.3mm thinner than its groove (0.2 to 0.5mm), the
  groove 3mm deep with a 3mm lip of wall above it.
Departures from a skill's convention: none that matter. The skill's
"sliding-lid" item is followed, and the lid's finger notch is half its
thickness deep. The bottom and lid depths are the kit's 3mm typical. The
box has no hinge, so the hinged-lid item is not applicable.

Bill of materials:
- 2 x 150 x 70mm and 2 x 91 x 70mm (one 62.7mm tall) of 9mm birch plywood,
  and 4mm birch plywood for the lid and the bottom;
- PVA wood glue at the four corners; no screws, no hinges.

    uv run aicad build parts/sliding_box.py --root docs/superpowers/practice/m2d/round-2/sliding_box-1"""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference
from aicad.kits import wood

T = 9 * mm  # the walls' plywood
THIN = 4 * mm  # the lid's and the bottom's plywood
CLEAR = 0.15 * mm  # the groove's clearance on each face (the lid's tongue is 0.3mm thinner)
UNGLUED = "the bottom and the lid float in their grooves, unglued"


class Wall(Part):
    """A wall along x, 9mm thick along y, standing on z = 0; its inside face is +y."""

    material = "birch_plywood"
    length: Length = 150 * mm
    height: Length = 70 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("inside", self.board.back)  # +y, the face toward the contents
        self.port("foot", self.board.bottom, load="up")  # the desk carries the wall up


class LoweredWall(Wall):
    """The end wall the lid slides out over: it has no groove, so no `inside` port is measured."""

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("top", self.board.top)  # the lid's underside clears this
        self.port("foot", self.board.bottom, load="up")


class Bottom(Part):
    material = "birch_plywood"
    length: Length = 138 * mm
    width: Length = 88 * mm

    def build(self):
        self.board = Box(self.length, self.width, THIN)
        self.port("seat", self.board.top, load="down")  # the pencils lie on this face


class Lid(Part):
    material = "birch_plywood"
    length: Length = 144 * mm  # along x, the way it slides
    width: Length = 88 * mm  # along y, into the grooves of front and back
    notch: Length = 2 * mm  # the finger notch's depth: half the lid's thickness

    def build(self):
        self.board = Box(self.length, self.width, THIN)
        # a finger notch near the pulled end (+x), across the grain, to hook a fingertip in
        end = self.length / 2 - 12 * mm
        self.finger = Extrude(Sketch.slot(16 * mm, 6 * mm).on(self.board.top, offset=(end, 0 * mm)), self.notch, cut=True)
        self.port("top", self.board.top)
        self.port("underside", self.board.bottom)


class SlidingBox(Assembly):
    length: Length = 150 * mm  # outside, along x
    width: Length = 100 * mm  # outside, along y
    height: Length = 70 * mm  # outside, along z
    raised: Length = 5 * mm  # the bottom's groove: its lower edge above the walls' bottom edge
    lip: Length = 3 * mm  # the wall above the lid's groove

    def build(self):
        l, w, h = self.length, self.width, self.height
        rebate = wood.rebate_depth(T)  # 4.5mm: how far an end wall reaches into a long wall
        groove = wood.groove_depth(T)  # 3mm: how far the bottom and the lid reach into a wall
        lid_top = h - self.lip  # the lid's groove: top edge below the lip
        groove_bottom = lid_top - THIN - 2 * CLEAR  # and bottom edge, one tongue and its clearance lower
        self.front = Wall(length=l, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Wall(length=l, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        end = w - 2 * (T - rebate)  # the end walls' length: shorter by two steps' remaining wall
        self.left = Wall(length=end, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = LoweredWall(length=end, height=groove_bottom).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = Bottom(length=l - 2 * T + 2 * groove, width=w - 2 * T + 2 * groove).at(
            0 * mm, 0 * mm, self.raised)
        # the lid runs from the groove in the left wall out to the right end, flush with it
        x0, x1 = -l / 2 + T - groove, l / 2
        self.lid = Lid(length=x1 - x0, width=w - 2 * T + 2 * groove).at(
            (x0 + x1) / 2, 0 * mm, groove_bottom + CLEAR)
        # the corners: the long walls take the rebates
        self.rfl = wood.rebate(self.front, self.left, reason="a plywood corner")
        self.rfr = wood.rebate(self.front, self.right, reason="a plywood corner")
        self.rbl = wood.rebate(self.back, self.left, reason="a plywood corner")
        self.rbr = wood.rebate(self.back, self.right, reason="a plywood corner")
        # the bottom floats in a groove in all four walls
        self.gf = wood.groove(self.front, self.bottom, clearance=CLEAR, reason=UNGLUED)
        self.gb = wood.groove(self.back, self.bottom, clearance=CLEAR, reason=UNGLUED)
        self.gl = wood.groove(self.left, self.bottom, clearance=CLEAR, reason=UNGLUED)
        self.gr = wood.groove(self.right, self.bottom, clearance=CLEAR, reason=UNGLUED)
        # the lid slides in grooves in exactly three walls: front, back and left
        self.lf = wood.groove(self.front, self.lid, clearance=CLEAR, reason=UNGLUED)
        self.lb = wood.groove(self.back, self.lid, clearance=CLEAR, reason=UNGLUED)
        self.ll = wood.groove(self.left, self.lid, clearance=CLEAR, reason=UNGLUED)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        # the tongue's clearance, measured from each of the lid's faces to each grooved wall (0.1 to 0.25mm)
        for wall in (self.front, self.back, self.left):
            for face in (self.lid.top, self.lid.underside):
                yield gap(face, wall.inside, at_least=0.1 * mm, at_most=0.25 * mm)
        # the lowered end wall's top is at the grooves' bottom, so the lid slides out over it
        yield gap(self.lid.underside, self.right.top, at_least=0.1 * mm, at_most=0.25 * mm)
        yield check("the bottom's groove lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("the lid's finger notch is no deeper than half the lid's thickness (typical)",
                    self.lid.notch <= THIN / 2)


__main_part__ = SlidingBox
