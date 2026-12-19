"""A pencil box, 150 x 100 x 70mm outside, in 9mm birch plywood with a 4mm
birch plywood lid that slides out along y, and a 4mm bottom.

Intake:
- purpose: a box for pencils and pens, lying flat, on a desk (given);
- size: about 150 long (x), 100 wide (y), 70 tall (z), outside (given);
- material: 9mm birch plywood for the walls; 4mm birch plywood for the lid and
  the bottom, the thinner piece the user offered (given);
- tools: a table saw and a router table, so rebates, grooves and a notch are
  all cut (given);
- plain or fancy: plain (given);
- wood movement and glue: not modelled; plywood does not move, so the lid
  and bottom float in their grooves unglued, only the corners are glued
  (assumed);
- load: pencils only, a few hundred grams (assumed); no port carries a load.

Options: (1) 9mm walls with finger joints (the jig tears plywood veneer);
(2) rebated corners (the plywood convention, a table saw does them);
(3) mitred corners (a lock mitre needs a bit the user did not name); chosen:
rebates. The lid: a flat 4mm panel in grooves in three walls (left, right,
back), the front wall lowered so the lid slides over it; or a lid rebated to
a tongue (needs thicker stock); chosen: the flat panel, 4mm.

Corners: the left and right walls run the full 100mm, the front and back
walls are 141mm, each ending in a rebate 4.5mm deep (`wood.rebate_depth`) cut
into the side's inner half, so the side's outer half covers the end grain.
Bottom: 4mm plywood in a groove in all four walls, 6mm up, unglued.
Lid: 4mm, in 3mm deep grooves (`wood.groove_depth`) 0.15mm clearance per
face, so the groove is 0.3mm wider than the tongue; the front wall is 60mm
tall, below the grooves' lower edge, and the lid has a 2mm deep finger notch
(half its thickness) near its front edge. Inside, the box is 132 x 82mm; pencils
longer than 132mm will not lie flat (the user's size is kept)."""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, mm, no_interference
from aicad.kits import wood

T = 9 * mm  # wall plywood
THIN = 4 * mm  # lid and bottom plywood
LENGTH, WIDTH, HEIGHT = 150 * mm, 100 * mm, 70 * mm  # outside
RAISED = 6 * mm  # the bottom groove's lower edge above the walls' bottom edge
LID_Z = 61 * mm  # the lid's underside
CLEARANCE = 0.15 * mm  # per face, groove over tongue
FRONT_H = 60 * mm  # below the lid grooves' lower edge (LID_Z - CLEARANCE)
NOTCH_DEPTH = 2 * mm
FLOATS = "the panel floats in its groove, unglued; plywood does not move"
REBATE = wood.rebate_depth(T)  # 4.5mm
GROOVE = wood.groove_depth(T)  # 3mm


class Wall(Part):
    length: Length = 100 * mm
    height: Length = 70 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class Panel(Part):
    """The bottom and the lid: a flat 4mm sheet."""
    length: Length = 100 * mm
    width: Length = 100 * mm

    def build(self):
        self.board = Box(self.length, self.width, THIN)


class Lid(Panel):
    notch_at: Length = -43 * mm  # from the lid's centre along y; the lid's front edge is at -47

    def build(self):
        super().build()
        slot = Sketch.slot(24 * mm, 8 * mm).on(self.board.top, offset=(0 * mm, self.notch_at))
        self.notch = Extrude(slot, NOTCH_DEPTH, cut=True)


class SlidingBox(Assembly):
    def build(self):
        l, w, h = LENGTH, WIDTH, HEIGHT
        end_len = l - 2 * REBATE  # 141mm: the front and back walls
        inside_x, inside_y = l - 2 * T, w - 2 * T
        # the sides, full depth, outer half covering the ends' grain
        self.left = Wall(length=w, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=w, height=h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        # the lowered front, and the back (full height: it holds the lid's end groove)
        self.front = Wall(length=end_len, height=FRONT_H).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Wall(length=end_len, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.bottom = Panel(length=inside_x + 2 * GROOVE, width=inside_y + 2 * GROOVE).at(0 * mm, 0 * mm, RAISED)
        lid_front, lid_back = -w / 2, w / 2 - T + GROOVE  # flush with the front; into the back groove
        self.lid = Lid(length=inside_x + 2 * GROOVE, width=lid_back - lid_front).at(
            0 * mm, (lid_front + lid_back) / 2, LID_Z
        )
        for name, side in (("l", self.left), ("r", self.right)):
            setattr(self, f"rf_{name}", wood.rebate(side, self.front))
            setattr(self, f"rb_{name}", wood.rebate(side, self.back))
        for name, wall in (("f", self.front), ("b", self.back), ("l", self.left), ("r", self.right)):
            setattr(self, f"gb_{name}", wood.groove(wall, self.bottom, clearance=CLEARANCE, reason=FLOATS))
        for name, wall in (("b", self.back), ("l", self.left), ("r", self.right)):
            setattr(self, f"gl_{name}", wood.groove(wall, self.lid, clearance=CLEARANCE, reason=FLOATS))

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        groove_w = THIN + 2 * CLEARANCE
        yield check("the lid's tongue is 0.2 to 0.5mm thinner than its groove (typical)",
                    0.2 * mm <= groove_w - THIN <= 0.5 * mm)
        yield check("the front wall's top is at or below the lid grooves' bottom (typical)",
                    FRONT_H <= LID_Z - CLEARANCE)
        yield check("the bottom's groove lower edge is 4mm or more above the walls' bottom edge (typical)",
                    RAISED >= 4 * mm)
        yield check("the lid's finger notch is no deeper than half the lid (typical)",
                    NOTCH_DEPTH <= THIN / 2)


__main_part__ = SlidingBox
