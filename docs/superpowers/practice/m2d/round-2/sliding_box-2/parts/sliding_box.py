"""A pencil box with a lid that slides out, 150 x 100 x 70mm outside, in 9mm
birch plywood with a 4mm birch plywood lid and bottom.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: keep pencils and pens, lying flat, on a desk (given);
- what it holds: pencils and pens, a few hundred grams at most (assumed);
- size: about 150 long (x), 100 wide (y) and 70 tall (z), outside (given);
- material: 9mm birch plywood for the walls; 4mm birch plywood for the lid and
  the bottom, since a thinner piece is allowed (given);
- tools: a table saw and a router table (given): every groove and rebate here
  is cut on the router table or the saw;
- plain or fancy: plain, on a desk (given); no finish modelled (assumed);
- fixings: none; the box is glued at its corners, its bottom and its lid float
  in their grooves unglued (assumed, the convention).

Options considered:
1. a hinged lid: needs hinges and a stay and is not "slides out" (the user
   asked for a sliding lid), so no;
2. a lid sliding along the short way (across the box's 100mm): a short, wide
   lid that pencils 150mm long would have to be lifted out over;
3. a lid sliding along the box's length (x), in grooves in the two long walls
   and the left end wall, the right end wall lowered to the grooves' bottom so
   the lid passes over it (the sliding-lid convention, `making-joints`).
Chosen: 3, so the open end shows the whole length of the pencils and the lid
runs along the grain-friendly long edges. Corners: plywood takes rebates, not
finger joints (a jig tears the veneer), so each end wall sits in a rebate in a
long wall (`wood.rebate`); the long walls run the full 150mm. The bottom
floats in a groove in all four walls, 5mm up from the walls' bottom edge
(`wood.groove`), unglued. The lid is a 4mm panel in a groove in each long wall
and in the left end wall, the right end wall lowered to the grooves' bottom;
a finger notch in the lid's top near the open end gives a fingertip hold, 2mm
deep (half the lid's thickness). The lid's grain runs the way it slides; the
walls' grain runs along their length (not modelled).

Pieces (each its own Part, birch plywood): front and back (the long walls),
left (the end wall the lid butts against), right (the lowered end wall), the
bottom and the lid. The lid slides out toward +x.

Bill of materials:
- 2 x 150 x 70 x 9mm birch ply (front, back);
- 1 x 91 x 70 x 9mm and 1 x 91 x 61 x 9mm birch ply (left, right);
- 1 x 138 x 88 x 4mm birch ply (bottom);
- 1 x 144 x 88 x 4mm birch ply (lid);
- wood glue on the corners only; the bottom and the lid are not glued.

Departures from a skill's convention, and why: `making-joints` suggests the
groove about 6mm up from the bottom for a bottom; here it is 5mm, to keep the
pencils' room, still above the 4mm minimum. A bottom and lid 4mm in 9mm walls
leave a groove 3mm deep, the typical third of the wall."""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference
from aicad.kits import wood

T = 9 * mm  # the walls' birch plywood
PANEL = 4 * mm  # the bottom's and the lid's birch plywood
CLEAR = 0.15 * mm  # a panel's clearance on each face of its groove
FLOATS = "the panel floats in its groove, unglued"


class Wall(Part):
    """A wall modelled along x, 9mm thick along y, standing on z = 0, its inner face +y."""

    length: Length = 150 * mm
    height: Length = 70 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("foot", self.board.bottom, load="up")  # the desk holds the box up through the walls' bottom edges


class GroovedWall(Wall):
    """A wall the lid runs in: its inside face is the port the lid's clearance is measured to."""

    def build(self):
        super().build()
        self.port("inside", self.board.back)


class LowWall(Wall):
    """The end wall the lid passes over: its top edge is the port the lid's clearance is measured to."""

    def build(self):
        super().build()
        self.port("rim", self.board.top)


class Bottom(Part):
    length: Length = 138 * mm
    width: Length = 88 * mm

    def build(self):
        self.board = Box(self.length, self.width, PANEL)
        self.port("floor", self.board.top, load="down")  # the pencils lie on it


class Lid(Part):
    length: Length = 144 * mm
    width: Length = 88 * mm
    notch_depth: Length = 2 * mm  # no deeper than half the lid's thickness
    notch_in: Length = 10 * mm  # the notch's centre from the lid's open end

    def build(self):
        self.board = Box(self.length, self.width, PANEL)  # the grain runs along x, the way it slides
        # a finger notch: a slot across the lid's top near its +x end
        self.notch = Extrude(
            Sketch.slot(14 * mm, 8 * mm).on(self.board.top, offset=(self.length / 2 - self.notch_in, 0 * mm)),
            self.notch_depth, cut=True)
        self.port("upper", self.board.top)
        self.port("underside", self.board.bottom)


class SlidingBox(Assembly):
    length: Length = 150 * mm  # outside, along x
    width: Length = 100 * mm  # outside, along y
    height: Length = 70 * mm
    raised: Length = 5 * mm  # the bottom's groove: its lower edge above the walls' bottom edge
    lid_top_below: Length = 5 * mm  # the lid's top below the walls' top: a lip of wall holds it down

    def build(self):
        l, w, h = self.length, self.width, self.height
        groove = wood.groove_depth(T)  # 3mm: how far a panel reaches into a wall
        rebate = wood.rebate_depth(T)  # 4.5mm: how far an end wall reaches into a long wall
        end = w - 2 * (T - rebate)  # an end wall's length: 91mm
        inside_x, inside_y = l - 2 * T, w - 2 * T
        # the lid's underside sits on the grooves' floor plus its clearance; the right wall stops at the groove's bottom
        groove_floor = h - self.lid_top_below - PANEL - CLEAR
        self.front = GroovedWall(length=l, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = GroovedWall(length=l, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = GroovedWall(length=end, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = LowWall(length=end, height=groove_floor).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = Bottom(length=inside_x + 2 * groove, width=inside_y + 2 * groove).at(
            0 * mm, 0 * mm, self.raised)
        lid_len = inside_x + groove + T  # from the left groove's floor to the outside of the right wall
        self.lid = Lid(length=lid_len, width=inside_y + 2 * groove).at(
            l / 2 - lid_len / 2, 0 * mm, groove_floor + CLEAR)
        # corners: the end walls sit in rebates in the long walls (plywood takes a rebate, not a finger joint)
        why = "plywood corner: a rebate, glued; a finger jig tears the veneer"
        self.rfl = wood.rebate(self.front, self.left, reason=why)
        self.rfr = wood.rebate(self.front, self.right, reason=why)
        self.rbl = wood.rebate(self.back, self.left, reason=why)
        self.rbr = wood.rebate(self.back, self.right, reason=why)
        # the bottom floats in a groove in all four walls
        self.gbf = wood.groove(self.front, self.bottom, clearance=CLEAR, reason=FLOATS)
        self.gbb = wood.groove(self.back, self.bottom, clearance=CLEAR, reason=FLOATS)
        self.gbl = wood.groove(self.left, self.bottom, clearance=CLEAR, reason=FLOATS)
        self.gbr = wood.groove(self.right, self.bottom, clearance=CLEAR, reason=FLOATS)
        # the lid slides in grooves in exactly three walls: the two long walls and the left end wall
        slide = "the lid slides in this groove; the right end wall is lowered so the lid passes over it"
        self.glf = wood.groove(self.front, self.lid, clearance=CLEAR, reason=slide)
        self.glb = wood.groove(self.back, self.lid, clearance=CLEAR, reason=slide)
        self.gll = wood.groove(self.left, self.lid, clearance=CLEAR, reason=slide)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        # the tongue's clearance, measured: each lid face to the grooved wall's inside face
        for wall in (self.front, self.back, self.left):
            for face in (self.lid.upper, self.lid.underside):
                yield gap(face, wall.inside, at_least=0.1 * mm, at_most=0.25 * mm)
        # the lowered wall: its top is at or below the grooves' bottom, so the lid passes over it
        yield gap(self.lid.underside, self.right.rim, at_least=0.1 * mm, at_most=0.25 * mm)
        yield check("the bottom's groove is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("a groove or rebate is no deeper than the kit allows (groove a half, rebate two thirds)",
                    wood.groove_depth(T) <= T / 2 and wood.rebate_depth(T) <= 2 * T / 3)
        yield check("the lid's finger notch is no deeper than half the lid's thickness (typical)",
                    self.lid.notch_depth <= PANEL / 2)


__main_part__ = SlidingBox
