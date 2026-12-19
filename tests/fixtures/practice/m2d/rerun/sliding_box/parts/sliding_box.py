"""A plywood box with a sliding lid, 200 x 150 x 80mm outside: four 12mm walls rebated at the
corners, a 6mm plywood bottom floating in a groove in all four walls, and a 6mm lid sliding in
grooves in the two sides and the back, over the lowered front wall, with a finger notch to push it by.

Intake (each marked given, from the task, or assumed, by the designer):
- purpose: a small storage box for stationery, tools or keepsakes, its lid slid off to the
  front (given: "box with a sliding lid"; the contents assumed);
- what it carries: a few kilograms on its bottom, nothing on the lid (assumed);
- plain or fancy: plain and conventional, grooves in three walls, a finger notch (given);
- constraints: woodwork in plywood, or FDM (given: plywood chosen: see the options); 12mm walls and 6mm
  bottom and lid (assumed: common stock sizes), 200 x 150 x 80mm outside (assumed: the task gives no size),
  a table saw or router for the rebates and grooves (assumed).

Bill of materials (not modelled): PVA glue in the rebates; 1.2mm pins or brads through each
rebate; nothing at the bottom or lid (both float, unglued, so the plywood needs no allowance for movement).

Options considered:
1. a plywood box, rebated corners, a sliding lid in three grooved walls over a lowered front (chosen):
   plywood walls take a rebate (a finger jig tears the face veneer), a groove for the lid is the
   conventional way to close a box without hinges;
2. the same box with finger-jointed corners (`options/sliding_box_finger.py`): the strongest easy corner in solid
   wood, but in plywood the jig tears the veneer; compared in `aicad compare` (below);
3. the box printed in FDM (PETG), the walls one piece with a lid rail: the corners and lid groove
   are free, but plywood is cheaper per box and the task is a woodworker's, so not chosen;
4. a hinged lid (`wood.butt_hinge`): not a sliding lid.
Options 1 and 2 are both plausible, so both are modelled (the corner is a class attribute, `corner = "rebate"`
or `"finger"`; the second is `options/sliding_box_finger.py`, outside `parts/` because it does not build) and
compared: `aicad compare parts/sliding_box.py options/sliding_box_finger.py --root <project>`. The rebated box is 6
parts, 200 x 150 x 80mm, 527g, 28 of 28 checks; the finger-jointed one fails to build: `wood.finger_joint` refuses
the corner of the lowered front wall and the full-height side ("front runs past the overlap ... their heights or
ends differ"). A finger joint needs both boards to end level, and a sliding lid needs the front lowered, so
a finger-jointed sliding box would need the front cut down after the joint, which the kit cannot express.
That, and the veneer, decide it for the rebate.

The lid, from its grooves (the lid's size is mine to choose, `making-joints`' rules):
- the grooves are `wood.groove(wall, lid, clearance=0.15mm)`: the lid is the groove's width less 0.3mm (6mm in
  a 6.3mm groove), so each face clears by 0.15mm (0.1 to 0.25mm a face: a tongue 0.3mm thinner than its
  groove, in the 0.2 to 0.5mm range), measured with `gap()` between the lid's upper and under faces and a
  wall's inside face;
- the groove is 4mm deep (a third of the 12mm wall, `wood.groove_depth`), and its top edge is 4mm below the walls'
  top edge (the lip above it does not break out: 3 to 4mm, typical): 70mm up to the lid's underside, the lid
  at 70 to 76mm on 80mm walls;
- the lid is as wide as the inside (176mm) plus the two grooves' depth less 0.15mm at each floor (183.7mm), and as
  long as from the front wall's outside face back to the back groove's floor less 0.15mm (141.85mm);
- the front wall is lowered to 69.5mm, below the grooves' bottom (69.85mm), so the lid slides off over it;
- a finger notch, a 30 x 12mm slot 3mm deep (half the lid's thickness, no more) across the lid, 14mm
  back from its front edge, over the lowered front wall, so a finger pushes the lid out.

The corners: the two sides run the full 150mm depth and carry the rebates (`wood.rebate(side, front)`), the
front and back are 188mm long and sit 6mm into each (a rebate is half the wall's thickness, `wood.rebate_depth`),
so the sides' outside faces and the front's outside face are flush, and the groove for the lid runs open out of
the sides' front ends above the lowered front wall. The bottom is 6mm plywood in a groove in all four walls,
6mm up from the walls' bottom edge, unglued: `wood.groove(wall, bottom, clearance=0.2mm)`.

Departures from a skill's convention: none that I know of. The corners are rebates, not finger joints, for
plywood (making-joints says so); the box's lid is the sliding lid the skill describes."""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, check, deg, gap, mm, no_interference
from aicad.kits import wood

T = 12 * mm  # the walls' plywood
BOTTOM_T = 6 * mm
LID_T = 6 * mm
CLEAR_LID = 0.15 * mm  # the lid's clearance a face
CLEAR_BOTTOM = 0.2 * mm
FLOATS = "the bottom floats in a groove, unglued"


class Wall(Part):
    """A wall, modelled along x, 12mm thick along y, standing on z = 0; its inner face is +y."""

    material = "plywood"
    length: Length = 200 * mm
    height: Length = 80 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class GroovedWall(Wall):
    """A wall the lid slides in: its inside face is ported, for the clearance's gap()."""

    def build(self):
        super().build()
        self.port("inside", self.board.side["+v"])  # n +y: the face towards the box


class Bottom(Part):
    material = "plywood"
    length: Length = 183.6 * mm
    width: Length = 133.6 * mm

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)


class Lid(Part):
    material = "plywood"
    length: Length = 183.7 * mm  # across the grooves (x)
    width: Length = 141.85 * mm  # front to back (y): the way it slides
    notch_len: Length = 30 * mm
    notch_w: Length = 12 * mm
    notch_d: Length = 3 * mm  # half the lid's thickness at most
    notch_from: Length = 14 * mm  # the notch's centre back from the front edge

    def build(self):
        self.board = Box(self.length, self.width, LID_T)  # the grain runs along y, the way it slides (not modelled)
        # on the top (n +z, u +x, v +y): the front edge is at v = -width/2
        self.notch = Extrude(Sketch.slot(length=self.notch_len, width=self.notch_w, along="u").on(
            self.board.top, offset=(0 * mm, -self.width / 2 + self.notch_from)), self.notch_d, cut=True)
        self.port("upper", self.board.top)  # the lid's top face, in its own axes
        self.port("under", self.board.bottom)


class SlidingBox(Assembly):
    corner = "rebate"  # "rebate" (chosen) or "finger" (the compared option, `parts/sliding_box_finger.py`)
    length: Length = 200 * mm  # outside, along x
    depth: Length = 150 * mm  # outside, along y
    height: Length = 80 * mm
    lip: Length = 4 * mm  # the lid's groove's top edge below the walls' top edge (typical 3 to 4mm)
    raised: Length = 6 * mm  # the bottom's groove's lower edge above the walls' bottom edge

    def lid_z(self) -> Length:
        """The lid's underside: the walls' top less the lip less the lid's thickness."""
        return self.height - self.lip - LID_T

    def build(self):
        l, d, h = self.length, self.depth, self.height
        rebate = wood.rebate_depth(T)  # 6mm
        finger = self.corner == "finger"
        # the sides run the full depth; the front and back are between them (rebate) or run the full length (finger)
        span = l if finger else l - 2 * (T - rebate)  # 188mm rebated
        front_h = self.lid_z() - CLEAR_LID - 0.35 * mm  # 69.5mm: below the lid's groove's bottom edge
        self.front = Wall(length=span, height=front_h).at(0 * mm, -d / 2 + T / 2, 0 * mm)
        self.back = GroovedWall(length=span, height=h).at(0 * mm, d / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = GroovedWall(length=d, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = GroovedWall(length=d, height=h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        groove, g = wood.groove_depth(T), wood.groove_depth(T)  # 4mm: how far the lid and the bottom reach into a wall
        inside_w, inside_d = l - 2 * T, d - 2 * T
        self.bottom = Bottom(length=inside_w + 2 * (g - CLEAR_BOTTOM), width=inside_d + 2 * (g - CLEAR_BOTTOM)).at(
            0 * mm, 0 * mm, self.raised + CLEAR_BOTTOM)
        lid_len = inside_w + 2 * (groove - CLEAR_LID)
        lid_front = -d / 2  # flush with the front wall's outside face
        lid_back = d / 2 - T + groove - CLEAR_LID  # the back groove's floor, less the clearance
        self.lid = Lid(length=lid_len, width=lid_back - lid_front).at(0 * mm, (lid_front + lid_back) / 2, self.lid_z())
        if finger:
            why = "the compared option: a finger joint in plywood tears the veneer unless the jig is zero-clearance"
            self.fl = wood.finger_joint(self.front, self.left, reason=why)
            self.fr = wood.finger_joint(self.front, self.right, reason=why)
            self.bl = wood.finger_joint(self.back, self.left, reason=why)
            self.br = wood.finger_joint(self.back, self.right, reason=why)
        else:
            why = "plywood corner: the front and back sit in a rebate in each side, outside faces flush"
            self.fl = wood.rebate(self.left, self.front, reason=why)
            self.fr = wood.rebate(self.right, self.front, reason=why)
            self.bl = wood.rebate(self.left, self.back, reason=why)
            self.br = wood.rebate(self.right, self.back, reason=why)
        slide = "the lid slides in a groove in this wall, with 0.15mm of clearance a face"
        self.gl = wood.groove(self.left, self.lid, clearance=CLEAR_LID, reason=slide)
        self.gr = wood.groove(self.right, self.lid, clearance=CLEAR_LID, reason=slide)
        self.gb = wood.groove(self.back, self.lid, clearance=CLEAR_LID, reason=slide)
        for name in ("front", "back", "left", "right"):
            setattr(self, f"bg_{name}", wood.groove(getattr(self, name), self.bottom, clearance=CLEAR_BOTTOM,
                                                    reason=FLOATS))

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.lid]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        for wall in (self.left, self.right, self.back):
            yield gap(self.lid.upper, wall.inside, at_least=0.1 * mm, at_most=0.25 * mm)
            yield gap(self.lid.under, wall.inside, at_least=0.1 * mm, at_most=0.25 * mm)
        g = wood.groove_depth(T)
        yield check("the lid's groove's top edge is 3 to 4mm below the walls' top edge (typical)",
                    3 * mm <= self.height - (self.lid_z() + LID_T) <= 4 * mm)
        yield check("the front wall's top is at or below the lid's groove's bottom edge, so the lid passes over it",
                    self.front.height <= self.lid_z() - CLEAR_LID)
        yield check("the finger notch is no deeper than half the lid's thickness (typical)",
                    self.lid.notch_d <= LID_T / 2)
        yield check("the lid's tongue is 0.2 to 0.5mm thinner than its groove (two clearances of 0.15mm)",
                    0.2 * mm <= 2 * CLEAR_LID <= 0.5 * mm)
        yield check("the groove is a third of the wall's thickness, never more than half (kit)",
                    g <= T / 2 and g == T / 3)
        yield check("the bottom's groove's lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("the bottom is not glued to the walls: its clearance is a param (0.2mm a face)",
                    CLEAR_BOTTOM > 0 * mm)


__main_part__ = SlidingBox
