"""A pine tool tote: an open-top box with a round handle along its middle.

Intake (each line marked given, from the user, or assumed, by the designer):
- purpose: carry hand tools around the house (given);
- what it carries: about 10kg of tools, knocked about (given); a saw lies
  along its length, a drill and clamps lie in the box (assumed);
- plain or fancy: plain, a working tote, nothing decorative (assumed);
- form: open top, one handle along the middle, along the length (given);
- size: about 500mm long (given: 500mm outside); 250mm wide outside, the sides
  140mm high, the ends rising to 290mm to carry the handle (assumed);
- material: pine (given): 18mm boards for the four walls and a 32mm pine
  dowel for the handle, the usual 1-1/4in dowel (assumed); the bottom is 9mm
  plywood, the conventional box bottom (assumed: it does not move, and it
  spans the 214mm between the sides with the grain of one ply along each way);
- tools: a saw, a drill, clamps (given): a hand saw and a chisel for the
  rebates, a drill for the screws and the handle's holes, clamps for the
  glue-up; no table saw, router or jig (assumed from "basic tools");
- fixings (bought in, not modelled as parts): PVA wood glue; 12 wood screws,
  3.5 x 40mm, pan head, 3 at each corner, driven from the outside of the side
  through its lip into the end's edge (assumed); a coat of oil or varnish.
  The screws have no catalog entry (no datasheet: the usual #6 numbers), so
  they are modelled as their holes, from a custom `Bolt`: a 3.8mm clearance
  hole through the 9mm lip, a pilot hole of 0.7 of the screw's diameter
  (2.45mm), 31mm deep, in the end's edge; the screw's centre is 9mm (2.6
  diameters) from the side's end, pre-drilled so the lip does not split. The
  handle is glued in its holes, no screw.

Options considered:
1. rebated corners (`wood.rebate`), chosen: each end sits in a step cut in
   the side's end, glued and screwed. A saw and a chisel cut the step, and
   the screws pull the lip against the end's edge.
2. finger (box) joints, `options/tote_finger.py` (written out with
   `meeting` and `slabs`: `wood.finger_joint` refuses boards that end at
   different heights, and the ends rise above the sides): the strongest
   corner, but each finger is a saw cut and a chisel cut (seven at each of
   four corners), it needs a jig to come out square, and the user has a
   saw, a drill and clamps. `aicad compare parts/tool_tote.py --option
   "finger options/tote_finger.py"`: both 500 x 250 x 290mm, 6 parts, 25/25
   checks and no lints; the rebated tote is 3408.3g against 3463.4g for the
   fingered one (1.6% lighter: the ends are 232mm against 250mm long, and
   the fingers leave more wood in the corner); the differences are the 12
   screw tools and the four rebates against four finger joints and the
   ends' length. Same strength class for a 10kg lift (the load runs along the
   ends' grain, not through the corner); chosen the rebate for the tools.
3. a plain screwed butt corner: not chosen, end grain does not glue, and
   making-joints says never for a box corner.
Handle: a round dowel through a drilled hole in both ends (chosen: round to
the hand, a drill makes the hole, glue holds it) against a flat pine rail
housed in a dado in each end (a board on edge is harder to hold at 10kg and
the dado weakens the end). Bottom: a 9mm plywood panel in a groove in all
four walls (chosen) against a solid-pine bottom nailed or screwed on from
below (not chosen: end grain screwed into, and it moves).
Chosen: 1 with the dowel: it is the corner the user's tools make, the
conventional corner for a hand-built box (making-joints), and the lifting
load runs along the end boards' grain.

Construction: each wall is its own part. The two sides run the full 500mm;
each end sits in a rebate in the side's end, half the side's thickness deep
(`wood.rebate_depth`), so the end's outside face is flush with the side's end
and a lip of the side covers its edge. The end boards' grain runs vertically
(a 250mm-wide board cut 290mm long), along the handle's pull. The bottom
floats in a groove in all four walls (`wood.groove`), unglued, its lower
edge 10mm above the walls' bottom edge. The handle is glued in its holes and
sits flush with the ends' outside faces.

Loads: the hand pulls the handle up ("grip", `load="up"`); the tools rest on
the bottom (`load="down"` on its top face, carried by the four grooves); the
tote stands on its walls' bottom edges (`load="up"` on each wall's foot).

Departures from a convention: making-joints wants the bottom unglued and
grooved, which it is; the skill lists no dowel handle, so the handle's
dowel and its holes are sized from fitting-parts' rule (a slip fit on a glued
dowel, `fit(d, "clearance")`, the project's [fits] clearance 0.2mm); the
corner screws are not in the wood kit, so they are holes from a custom
`Bolt`."""
from itertools import combinations

from aicad import (
    Assembly, Bolt, Box, Cut, Datum, Extrude, Holes, Length, Part, Pose, Sketch, Tool, check, clearance, deg, fit,
    gap, mm, no_interference,
)
from aicad.kits import wood

T = 18 * mm  # the walls' pine
# a 3.5 x 40mm pan-head wood screw (#6): a bought-in part with no catalog entry, so its numbers are the usual ones
# for the size; clearance() adds the project's [fits] allowance to the shank's 3.6mm; no nut: a wood screw
SCREW = Bolt(name="WOOD_SCREW_3_5x40", d=3.5 * mm, head_d=7 * mm, head_h=2.2 * mm, nut_af=6 * mm, nut_h=3 * mm,
             clearances={"close": 3.5 * mm, "normal": 3.6 * mm, "loose": 3.9 * mm})
SCREW_ZS = (45 * mm, 80 * mm, 115 * mm)  # three screws up each corner, above the bottom's groove
LIP = T / 2  # the side's lip over the end's edge: the rebate's depth


class Side(Part):
    """A long wall, modelled along x, T thick along y, on z = 0, its inner face +y (outer: front)."""
    material = "pine"
    length: Length = 500 * mm
    height: Length = 140 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("foot", self.board.bottom, load="up")  # the floor holds it up


class End(Part):
    """An end wall, along x, T thick, its inner face +y (outer: front); a round hole for the handle."""
    material = "pine"
    length: Length = 232 * mm
    height: Length = 290 * mm
    handle_d: Length = 32 * mm
    handle_z: Length = 250 * mm  # the handle's axis above the foot

    def build(self):
        self.board = Box(self.length, T, self.height)
        # the front face's frame: u +x, v +z, at its centre; the hole is sized from the dowel
        self.hole = Holes(fit(self.handle_d, "clearance"), at=[(0 * mm, self.handle_z - self.height / 2)]).through(
            self.board.front)
        self.port("foot", self.board.bottom, load="up")
        self.port("inside", self.board.back)
        self.port("outside", self.board.front)
        self.port("top", self.board.top)
        self.port("handle_seat", self.hole.wall)


class ScrewHole(Tool):
    """One corner screw's holes, as a cutter: from the side's outer face, a clearance hole through the lip, then
    the pilot hole in the end's edge. Its axis is +y, its origin on the side's outer face."""
    length: Length = 40 * mm  # the screw's length: the lip, then the thread in the end's edge
    def build(self):
        self.axis = Datum.frame(normal="+y")
        self.lip = Extrude(Sketch.circle(clearance(SCREW) / 2).on(self.axis), LIP)
        self.pilot = Extrude(Sketch.circle(0.7 * SCREW.d / 2).on(self.lip.end), self.length - LIP)


class Bottom(Part):
    material = "plywood"
    length: Length = 476 * mm
    width: Length = 226 * mm
    thickness: Length = 9 * mm

    def build(self):
        self.board = Box(self.length, self.width, self.thickness)
        self.port("tools", self.board.top, load="down")  # the tools rest on it
        self.port("underside", self.board.bottom)


class Handle(Part):
    """A dowel along x, centred on its origin."""
    material = "pine"
    length: Length = 500 * mm
    diameter: Length = 32 * mm

    def build(self):
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.dowel = Extrude(Sketch.circle(self.diameter / 2).on(self.axis), self.length)
        self.port("grip", self.dowel.side, load="up")  # the hand pulls it up


class ToolTote(Assembly):
    length: Length = 500 * mm  # outside, along x
    width: Length = 250 * mm  # outside, along y
    side_h: Length = 140 * mm
    end_h: Length = 290 * mm
    handle_d: Length = 32 * mm
    handle_z: Length = 250 * mm
    screw_len: Length = 40 * mm  # the corner screws: 9mm of lip, 31mm into the end's edge
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge
    bottom_t: Length = 9 * mm
    end_trim = T  # a rebated end is shorter than the outside width by this (a side's lip, both ends)
    corner_reason = "a hand-cut corner: the end sits in the side's rebate, glued and screwed"
    CARRY_KG = 10  # given
    KNOCK = 2  # a dynamic factor for a tote that is knocked about (assumed)
    PINE_BENDING_MPA = 8  # about a fifth of pine's 40MPa bending strength (typical)

    def corner(self, name, side, end):
        self.add(name, wood.rebate(side, end, reason=self.corner_reason))

    def fasten(self):
        """Three screws up each rebated corner, driven from the side's outer face: each cuts its side and its end."""
        l, w = self.length, self.width
        for name, side, end, sx, sy in (("cl_front", self.front, self.left, -1, -1), ("cr_front", self.front, self.right, 1, -1),
                                        ("cl_back", self.back, self.left, -1, 1), ("cr_back", self.back, self.right, 1, 1)):
            turn = 0 * deg if sy < 0 else 180 * deg  # the tool's +y goes into the box
            poses = [Pose(sx * (l / 2 - T / 2), sy * w / 2, z, turn) for z in SCREW_ZS]
            tool = self.add(f"screws_{name}", ScrewHole(length=self.screw_len).at_each(poses))
            self.add(f"sc_side_{name}", Cut(side, by=tool))
            self.add(f"sc_end_{name}", Cut(end, by=tool))

    def build(self):
        l, w = self.length, self.width
        self.front = Side(length=l, height=self.side_h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Side(length=l, height=self.side_h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        end = dict(length=w - self.end_trim, height=self.end_h, handle_d=self.handle_d, handle_z=self.handle_z)
        self.left = End(**end).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = End(**end).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        groove = wood.groove_depth(T)  # 6mm: how far the bottom reaches into a wall
        self.bottom = Bottom(length=l - 2 * T + 2 * groove, width=w - 2 * T + 2 * groove,
                             thickness=self.bottom_t).at(0 * mm, 0 * mm, self.raised)
        self.handle = Handle(length=l, diameter=self.handle_d).at(0 * mm, 0 * mm, self.handle_z)
        self.corner("cl_front", self.front, self.left)
        self.corner("cr_front", self.front, self.right)
        self.corner("cl_back", self.back, self.left)
        self.corner("cr_back", self.back, self.right)
        self.fasten()
        floats = "the bottom floats in a groove, unglued"
        self.g_front = wood.groove(self.front, self.bottom, clearance=0.2 * mm, reason=floats)
        self.g_back = wood.groove(self.back, self.bottom, clearance=0.2 * mm, reason=floats)
        self.g_left = wood.groove(self.left, self.bottom, clearance=0.2 * mm, reason=floats)
        self.g_right = wood.groove(self.right, self.bottom, clearance=0.2 * mm, reason=floats)

    def checks(self):
        walls = [self.front, self.back, self.left, self.right]
        for a, b in combinations([*walls, self.bottom, self.handle], 2):
            yield no_interference(a, b)
        # given: about 500mm long, measured between the ends' outside faces
        yield gap(self.left.outside, self.right.outside, at_least=499.5 * mm, at_most=500.5 * mm)
        # a hand is about 85 to 100mm across (typical): the free length of the handle between the ends
        yield gap(self.left.inside, self.right.inside, at_least=110 * mm)
        # the dowel slips into its holes: 0.05 to 0.3mm of air each side (a glued slip fit)
        for end in (self.left, self.right):
            yield gap(self.handle.grip, end.handle_seat, at_least=0.05 * mm, at_most=0.3 * mm)
        # the wood above the dowel's hole is the end's strip that carries the lift: 20mm or more (typical)
        for end in (self.left, self.right):
            yield gap(self.handle.grip, end.top, at_least=20 * mm)
        # a hand hangs under the dowel: 90mm or more of air under it above the sides' rim, a fist (typical)
        yield check("90mm or more of air under the handle above the sides' rim (a fist, typical)",
                    self.handle_z - self.handle_d / 2 - self.side_h >= 90 * mm)
        # the dowel as a beam between the ends, 10kg knocked about, in bending
        span = (self.length - 2 * T) / mm  # between the ends, in mm
        load = self.CARRY_KG * 9.81 * self.KNOCK  # N
        stress = (load * span / 4) / (3.14159265 * (self.handle_d / mm) ** 3 / 32)  # N/mm2 = MPa
        yield check(f"dowel in bending under 10kg x 2 (knocks): at most {self.PINE_BENDING_MPA}MPa "
                    f"(1/5 of pine's 40, typical); it is {stress:.1f}MPa", stress <= self.PINE_BENDING_MPA)
        # a screw's thread bites 8 diameters or more into the end's edge (typical); the pilot hole's depth is the
        # screw's length less the lip, and each cut's volume is measured in the report
        yield check("each corner screw's thread is 8 diameters (28mm) or more into the end's edge (typical)",
                    self.screw_len - LIP >= 8 * SCREW.d)
        # a groove: its lower edge 4mm or more above the walls' bottom edge, so the foot stays sound
        # (measured from the bottom's underside to a side's foot; 10mm is the skill example's, so this has a margin)
        yield gap(self.bottom.underside, self.front.foot, at_least=4 * mm)


__main_part__ = ToolTote
