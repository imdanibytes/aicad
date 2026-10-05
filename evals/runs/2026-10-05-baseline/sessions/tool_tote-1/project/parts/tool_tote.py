"""A tool tote: an open-top pine carrier, 500mm long, with a round handle along
the middle between two tall ends.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: carry hand tools around the house (given);
- what it carries: about 10kg of hand tools, in a box that gets knocked about
  (given); designed for 2x that as a shock load when it is set down hard (assumed);
- plain or fancy: plain, a conventional open-top tote (assumed: "a tool carrier");
- length: about 500mm (given): 500mm outside, end to end;
- width, height: 200mm wide outside, sides 140mm, ends 300mm to carry the
  handle (assumed: a saw's blade lies in 200mm; a hand needs ~100mm between the
  sides' top and the handle);
- process and material: hand-made in pine, `process = "none"` (given: pine);
- tools: a hand saw, a drill, clamps (given); no table saw, no router (assumed
  from "basic tools"), so no finger joints and no machined housings;
- fixings: PVA glue and 4mm wood screws, which a drill drives (assumed: the
  conventional fixings of a box for a hand-tool maker); the handle is a 32mm
  pine dowel, glued in drilled holes (assumed: the conventional tote handle);
- stock: 18mm planed pine for the sides and ends, 12mm pine for the bottom
  (assumed: common planed stock; 12mm pine for a bottom that carries 10kg).

Bill of materials (bought in, named not checked):
- 8 x 4 x 40mm wood screws, 2 a corner (a drill drives them;
  modelled as their clearance holes and pilots);
- PVA wood glue (corners and dowel; not the bottom);
- pine: 18mm planed board for 2 sides and 2 ends, 12mm board for the bottom,
  1 x 32mm pine dowel, 500mm long (a hardwood dowel is stronger and is fine).

Cutting list (one Part each, process "none", pine): 2 sides 500 x 140 x 18;
2 ends 182 x 300 x 18 (grain running up the height); a bottom 476 x 174 x 12
(grain along its length); a handle, 32mm dowel, 500mm long.

Options considered:
1. rebated corners (chosen): each end sits in a rebate across the side's end,
   which a hand saw and a chisel cut, glued and screwed through the side's
   outer 9mm skin into the end's long-grain edge. The ends' grain runs up
   their height, so the wood over the handle hole holds the lift along its grain.
2. finger-jointed corners (`options/tote_finger.py`, kept out of parts/):
   the strongest easy corner, but it needs a table saw and a jig, which the
   user does not have. `aicad compare parts/tool_tote.py options/tote_finger.py`:
   both are 500 x 200 x 300mm, 6 parts, every check and lint clean; the finger
   tote is 3178g against 3120g (59g more, the ends are 18mm wider and no screws),
   so the choice is the tools, not the weight. The kit's `wood.finger_joint`
   refuses a corner whose boards are not level (the end stands 160mm above
   the side), so that option's fingers are written out with `meeting` and `Cut`.
3. a plain glued butt corner: never, end grain does not glue.
4. the handle, a round dowel through both ends (chosen: the conventional tote
   handle; a drill makes the holes) or a flat bar housed in the ends (a stopped
   slot needs a chisel, and it gains nothing at 10kg). The dowel's bending
   stress is checked below.

The load: a hand lifts the dowel (`handle.grip`, load "up"); the dowel pulls
up on the top of its hole in each end (`end.seat`, load "up"); each end
carries its half through its screws and glue into the sides, and the sides
carry the bottom through its grooves (the contents rest on the bottom's top,
load "down"). At rest the tote stands on the bottom edges of the sides and
ends (`foot`, load "up"). The bottom floats in a groove in all four walls,
unglued, 10mm above their bottom edge (5 to 6mm deep, about a third of the wall); its grain
runs along x, so it moves across its 174mm width and is cut 1mm shy each side.
The tote weighs about 3.1kg empty (pine, 0.55g/cm3, the mass of the model).

Orientation of the grain (not modelled): sides horizontal, ends vertical,
bottom along its length.

Departures from a skill's convention, and why: none from making-joints
(rebated corners for hand tools, a groove bottom, no shelf, no lid).
mounting-and-bracing is listed because the build states loads; it is about
brackets and hooks on a wall, so only its `load-stated` item applies. The wood
screws have no catalog entry, so they are a custom `Bolt` with the maker's
numbers and their holes are modelled; the pilots are 3/4 of the screw."""
from itertools import combinations
from math import pi

from aicad import (
    Assembly, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, fit, gap, mm,
    no_interference,
)
from aicad.kits import wood

T = 18 * mm  # the sides' and ends' pine
BOTTOM_T = 12 * mm
# a 4mm wood screw, 40mm long; the maker's numbers (the catalog has no wood screws)
WOOD4 = Bolt(name="WOOD4", d=4 * mm, head_d=8 * mm, head_h=3 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
             clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 5 * mm})
SCREW_L = 40 * mm
SKIN = T / 2  # the side's outer skin the screw passes through: what the rebate leaves (wood.rebate_depth(T) = T/2 deep)
SCREW_Z = (35 * mm, 105 * mm)  # the two screws' heights above the floor, 2 a corner
PILOT = 0.75 * WOOD4.d  # a pilot hole 3/4 of the screw's diameter (softwood, typical)
LOAD_KG = 10  # given: what the tote carries
FLOATS = "the bottom floats in a groove, unglued"


class Side(Part):
    """A long side, modelled along x, standing on z=0, its inner face +y."""
    material = "pine"
    length: Length = 500 * mm
    height: Length = 140 * mm
    inset: Length = 9 * mm  # the end's centre from the side's end: half the end's thickness
    screw: Bolt = WOOD4
    SCREWED = True  # a corner that is screwed (the rebate); the finger-jointed option is glued only

    def build(self):
        self.board = Box(self.length, T, self.height)
        if self.SCREWED:
            # two screws a corner, through the outer skin into the end's edge; u is +x, v is +z on the outer face
            e = self.length / 2 - self.inset
            z = [SCREW_Z[0] - self.height / 2, SCREW_Z[1] - self.height / 2]
            self.screws = Holes(clearance(self.screw), at=[(s * e, v) for s in (-1, 1) for v in z]).through(
                self.board.front)
        self.port("foot", self.board.bottom, load="up")  # the floor holds it up


class End(Part):
    """An end, modelled thick along x, its inner face +x, its handle hole through it."""
    material = "pine"
    width: Length = 182 * mm
    height: Length = 300 * mm
    handle_d: Length = 32 * mm
    handle_z: Length = 255 * mm  # the handle's axis above the floor
    screw: Bolt = WOOD4
    SCREWED = True

    def build(self):
        self.board = Box(T, self.width, self.height)
        # the dowel's hole, a drilled bit a glue line over the dowel: through the end, centred across it
        self.hole = Holes(fit(self.handle_d, "clearance"), at=[(0 * mm, self.handle_z - self.height / 2)]).through(
            self.board.right)
        if self.SCREWED:
            # pilot holes for the screws, from each long edge: 3mm (3/4 of the screw), 31mm deep (the 40mm screw less the 9mm skin)
            z = [SCREW_Z[0] - self.height / 2, SCREW_Z[1] - self.height / 2]
            self.pilots_front = Holes(PILOT, depth=SCREW_L - SKIN, at=[(0 * mm, v) for v in z]).through(self.board.front)
            self.pilots_back = Holes(PILOT, depth=SCREW_L - SKIN, at=[(0 * mm, v) for v in z]).through(self.board.back)
        self.port("seat", self.hole.wall, load="up")  # the dowel lifts the end by the top of its hole
        self.port("foot", self.board.bottom, load="up")  # the floor holds it up


class Bottom(Part):
    material = "pine"
    length: Length = 476 * mm
    width: Length = 174 * mm

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)
        self.port("top", self.board.top, load="down")  # the tools rest on it


class Handle(Part):
    """A dowel along x, centred on its middle."""
    material = "pine"
    length: Length = 500 * mm
    diameter: Length = 32 * mm

    def build(self):
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")  # the dowel's left end, n along it
        self.rod = Extrude(Sketch.circle(self.diameter / 2).on(self.axis), self.length)
        self.port("grip", self.rod.side, load="up")  # a hand lifts it


class Tote(Assembly):
    SIDE = Side
    END = End
    length: Length = 500 * mm  # outside, along x
    width: Length = 200 * mm  # outside, along y
    side_h: Length = 140 * mm
    end_h: Length = 300 * mm
    handle_d: Length = 32 * mm
    handle_z: Length = 255 * mm
    raised: Length = 10 * mm  # the bottom's groove lower edge above the walls' bottom edge
    shy: Length = 1 * mm  # the bottom's gap each side across its grain

    def build(self):
        l, w = self.length, self.width
        self.front = self.SIDE(length=l, height=self.side_h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = self.SIDE(length=l, height=self.side_h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        end_w = self.end_width()
        self.left = self.END(width=end_w, height=self.end_h, handle_d=self.handle_d, handle_z=self.handle_z).at(
            -l / 2 + T / 2, 0 * mm, 0 * mm)
        self.right = self.END(width=end_w, height=self.end_h, handle_d=self.handle_d, handle_z=self.handle_z).at(
            l / 2 - T / 2, 0 * mm, 0 * mm, turn=180 * deg)
        depth = wood.groove_depth(T)
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=w - 2 * T + 2 * depth - 2 * self.shy).at(
            0 * mm, 0 * mm, self.raised)
        self.handle = Handle(length=l, diameter=self.handle_d).at(0 * mm, 0 * mm, self.handle_z)
        self.corners()
        for name, wall in (("gf", self.front), ("gb", self.back), ("gl", self.left), ("gr", self.right)):
            setattr(self, name, wood.groove(wall, self.bottom, clearance=0.2 * mm, reason=FLOATS))

    def end_width(self):
        """Across y: the ends reach rebate_depth into each side, between the sides' inner faces."""
        return self.width - 2 * T + 2 * wood.rebate_depth(T)

    def corners(self):
        why = "the end sits in the side's rebate, glued and screwed"
        self.rl = wood.rebate(self.front, self.left, reason=why)
        self.rr = wood.rebate(self.front, self.right, reason=why)
        self.bl = wood.rebate(self.back, self.left, reason=why)
        self.br = wood.rebate(self.back, self.right, reason=why)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.handle]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        # the dowel's glue line in each hole: 0.05 to 0.15mm a side, measured (the hole is fit(32mm, "clearance"))
        for end in (self.left, self.right):
            yield gap(self.handle.grip, end.seat, at_least=0.05 * mm, at_most=0.15 * mm)
        # the load: 10kg, doubled for a knock when it is set down, a hand at the handle's middle
        force = 2 * LOAD_KG * 9.81  # N
        span = (self.length - 2 * T) / mm  # between the ends' inner faces
        d = self.handle_d / mm
        stress = (force * span / 4) / (pi * d ** 3 / 32)  # MPa: a central point load on a beam
        yield check("the handle's bending stress under 10kg doubled for shock stays below 10MPa "
                    "(pine bends at about 40MPa; a safety factor of 4, typical)", stress < 10)
        b = (self.width - 2 * T + 2 * wood.groove_depth(T) - 2 * self.shy) / mm
        a = (self.length - 2 * T + 2 * wood.groove_depth(T)) / mm
        pressure = force / (a * b)
        t = BOTTOM_T / mm
        yield check("the bottom's bending stress across its grain under 10kg doubled stays below 2MPa "
                    "(a strip across its 174mm width, pine across the grain, typical)",
                    0.75 * pressure * b ** 2 / t ** 2 < 2)
        yield check("a hand fits between the handle and the sides' top: 90mm or more (typical)",
                    self.handle_z - self.handle_d / 2 - self.side_h >= 90 * mm)
        yield check("the wood over the handle hole is at least 3/4 of the dowel's diameter (typical)",
                    self.end_h - self.handle_z - self.handle_d / 2 >= 0.75 * self.handle_d)
        yield check("the dowel is 28 to 38mm across, a comfortable grip (typical)",
                    28 * mm <= self.handle_d <= 38 * mm)
        yield check("the bottom's groove lower edge is 4mm or more above the walls' bottom edge (typical), "
                    "so the tote stands on its walls", self.raised >= 4 * mm)
        yield check("the bottom is cut 1mm or more shy each side across its grain, room to swell (typical)",
                    self.shy >= 1 * mm)
        yield check("the screws reach 2/3 of their length or more into the end's edge (typical)",
                    (SCREW_L - SKIN) >= SCREW_L * 2 / 3)
        yield check("each screw keeps 1.5 diameters or more of end wood either side (typical)",
                    (T - WOOD4.d) / 2 >= 1.5 * WOOD4.d)
        yield check("the rebate leaves the side's outer skin 6mm or more thick for the screw's clearance hole (typical)",
                    SKIN >= 6 * mm)


__main_part__ = Tote
