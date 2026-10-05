"""A pine tool tote, 500mm long: two long sides, two tapered end panels, a bottom in grooves and a round handle
running along the middle between the ends: hand-carried, open-topped, for hand tools around the house.

Intake (the user's words: "A wooden tool carrier in pine, the open-top kind with a handle along the middle, about
500mm long, for carrying hand tools around the house. It'll get knocked about and carry maybe 10kg. I've got
basic tools: a saw, a drill and some clamps."):
- purpose: carry hand tools around the house (given);
- kind: open top, one handle along the middle, between the end panels (given);
- length: about 500mm overall, the sides' ends and the handle's ends flush at 500mm (given: 500mm);
- material: pine (given), all of it: 18mm planed pine for the sides and ends, a 12mm pine bottom, a pine dowel
  (thicknesses assumed: the usual shelving stock);
- load: about 10kg of tools, knocked about (given); designed for 20kg, a shock factor of 2 (assumed);
- width 220mm, sides 130mm tall, the handle's axis 195mm up and 65mm above the sides (assumed: a 184mm wide,
  118mm deep tray holds a drill, a hammer, a tape, clamps; the ends rise to 240mm to carry the handle);
- tools and making: made by hand with a saw, a drill and clamps (given); the rebates and the grooves are sawn and
  cleared with a chisel, the handle's holes drilled with a 32mm spade or Forstner bit, the screws driven with a
  screwdriver: a chisel, the bit and a screwdriver are assumed to be borrowed or bought (assumed);
- plain or fancy: plain; the tapered, rounded ends are the only shaping (assumed);
- fixings: PVA glue and countersunk 4 x 40mm wood screws at the corners (assumed); no finish (assumed: the user
  oils or waxes it; not modelled).

Bill of materials (cutting list, all pine):
- 2 x side 500 x 130 x 18mm, the grain along the length;
- 2 x end panel 202mm wide at the foot, 240mm tall, 18mm thick, tapering to 100mm at the top with the top
  corners rounded 15mm; the grain runs across the width, so the strip of wood above the handle hole is long grain
  and does not split along its fibres when the dowel pulls up on it;
- 1 x bottom 476 x 194 x 12mm, the grain along the length; it floats in its grooves, unglued: it reaches 6mm
  into the end panels' grooves and 5mm into the sides', so it has 1mm each side to swell across the grain (a
  196mm flat-sawn pine board moves about 2% of its width, typical);
- 1 x handle dowel 32mm diameter, 500mm long, straight-grained and knot-free, glued in its holes;
- 8 x 4 x 40mm countersunk wood screws (not in aicad's catalog: WOOD_4x40, its holes sized from its own
  numbers), 2 per corner, through each side's outer lip into the end panel's edge; pilot holes 70% of the screw's
  diameter, 31mm deep (typical for softwood);
- PVA wood glue for the rebates and the dowel (not the bottom).

Making, putting together, using, taking apart: the boards are cut from the stock, the end panels' tapers sawn
and rounded, each end's rebates sawn (two cuts) on the side's ends, the bottom's grooves sawn and chiselled
(12.4mm wide, 6.2mm deep, 12mm up, in all four walls), and the handle holes drilled through both end panels
clamped face to face so they line up. The bottom slides into one side's groove and the two ends' as the box is
glued and clamped square with the dowel pushed in as it closes; the screw clearance holes are drilled through
the sides' lips first, then the pilot holes in the panel edges through them, then the screws. Carried: the hand
pulls the dowel up; the dowel pulls up on the top of each hole through its glued length (1800mm2 each end); each
end panel is held by its two rebated corners (glue and four screws) and the bottom's grooves, which lift the sides
and the bottom. Set down, the tote stands on the walls' bottom edges, the bottom 12mm clear of the floor. It comes
apart only by unscrewing and breaking the glue lines (assumed: a tote is not a service part).

Options considered:
1. rebated corners, the end panels between the sides' lips (chosen): the end panel sits in a rebate across each
   side's end, glued and screwed through the lip; each rebate is two saw cuts;
2. the end panels over the sides' ends (modelled in options/tool_tote_ends_over.py): the sides are 482mm, the end
   panels run the full 220mm and are rebated for the sides, screwed through their lips into the sides' end grain;
3. finger (box) joints (tried in options/tool_tote_finger.py, which the wood kit refuses: bad-joinery, "a finger
   joint needs both boards to end level", since the end panels stand above the sides; and with a handsaw a finger
   joint is 7 fingers a corner to saw square): the strongest easy corner, rejected for the user's tools and
   because the kit cannot cut it here;
4. a plain butt corner, screwed (rejected: end grain does not glue; the screws alone take the knocks).
`aicad compare parts/tool_tote.py --option "ends_over options/tool_tote_ends_over.py"`: both 500 x 220 x 240mm,
6 parts, no warnings; mass 2846g (chosen) against 2866g (ends over); checks 43 of 43 against 35 of 35 (the chosen
one's screw-edge checks are on the sides' holes, which the ends-over option moves into the end panels); the
differences are the sides' length (500 against 482mm), the end panels' width (202 against 220mm) and where the
holes are. A near tie, broken by the corner: in the chosen option the corner's exposed end grain is the side lip's,
9mm thick, while with the ends over it is the end panel's whole 18mm edge, standing proud where a knocked tote
lands.

Orientation: not printed; the tote stands on its sides' and ends' bottom edges.

Departures from a skill's convention (and why):
- making-joints, shelf-housed: the tote's bottom carries the tools but sits in the usual box-bottom grooves in all
  four walls, not in a dado with the sides running 10mm past it: it is a box bottom, the walls run to the floor
  (the groove's lower edge 12mm above it), and the lip below the groove is 12mm of pine (measured);
- making-joints, bottom-groove: the wood kit cuts a groove only as deep as the board reaches in, so the 1mm of room
  to swell in the sides' grooves is a `Relief` tool cut beyond it (the groove is 6.2mm deep, the bottom reaches
  5mm);
- the handle's load is stated on the end panels' holes (where the dowel pulls up), not on the dowel: the user's
  hand is not a part, and a face "up" on the dowel's underside has nothing under it (load-unsupported).

Review (reviewing-a-design): see the answer's Check items; the objections raised and answered are, in short:
the screw holes sit 6.65mm from the lip's end (1.7 diameters, a check at 1.5), the screws are not loaded along x;
the end panel's pilot holes are 7.6mm from its faces; the strip over the dowel hole is 28.9mm of long grain
(a check at 25); the dowel's bending stress under 20kg at its middle is about 7MPa against about 10MPa working
stress (a check; the pull at the middle of the 464mm span is the worst case).
"""
from itertools import combinations

from aicad import Assembly, Bolt, Box, Chamfer, Cut, Datum, Extrude, Holes, Length, Part, Sketch, Tool, check, clearance, \
    deg, fit, gap, mm, no_interference
from aicad.kits import wood

T = 18 * mm  # the sides' and ends' pine
BOTTOM_T = 12 * mm
# a 4 x 40mm countersunk wood screw: not in the catalog, so its holes come from its own numbers
WOOD_SCREW = Bolt(name="WOOD_4x40", d=4 * mm, head_d=8 * mm, head_h=2.4 * mm, nut_af=0 * mm, nut_h=0 * mm,
                  clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 5 * mm})
PILOT_RATIO = 0.7  # a softwood pilot hole: about 70% of the screw's diameter (typical)
SCREW_HEIGHTS = (45 * mm, 100 * mm)  # up the side, above the floor


class Side(Part):
    """A long side, along x, T thick along y, its inner face +y and its outer face -y."""
    material = "pine"
    length: Length = 500 * mm
    height: Length = 130 * mm
    pilot_depth: Length = 31 * mm
    bolt: Bolt = WOOD_SCREW
    screws = True  # a subclass without them sets False
    pilots_in_ends = False  # the option with the ends over the sides: pilot holes in the sides' end grain

    def build(self):
        self.board = Box(self.length, T, self.height)
        self.port("foot", self.board.bottom, load="up")  # the floor holds the tote up here
        self.port("inside", self.board.back)  # n +y, the inner face
        self.port("end_a", self.board.left)
        self.port("end_b", self.board.right)
        self.port("rim", self.board.top)
        if self.pilots_in_ends:
            at = [(0 * mm, h - self.height / 2) for h in SCREW_HEIGHTS]
            self.pilot_a = Holes(PILOT_RATIO * self.bolt.d, depth=self.pilot_depth, at=at).through(self.board.left)
            self.pilot_b = Holes(PILOT_RATIO * self.bolt.d, depth=self.pilot_depth, at=at).through(self.board.right)
        if self.screws:
            u = self.length / 2 - T / 2  # along each end panel's middle
            at = [(s * u, h - self.height / 2) for s in (-1, 1) for h in SCREW_HEIGHTS]
            self.nails = Holes(clearance(self.bolt), at=at).through(self.board.front)
            sink = (self.bolt.head_d - clearance(self.bolt)) / 2  # countersunk: the head sits flush
            self.sink = Chamfer(sink, edges_between=(self.board.front, self.nails.wall))
            self.port("fixings", self.nails, hardware=self.bolt)  # bought-in screws: named in the bill of materials
            self.port("screw_holes", self.nails.wall)


class End(Part):
    """An end panel in the y-z plane, T thick along x, centred on x = 0: a tombstone, as wide as its rebates allow
    up to the sides' height, then tapering in to the handle."""
    material = "pine"
    width: Length = 202 * mm
    height: Length = 130 * mm  # the sides' height: where the taper starts
    peak: Length = 240 * mm  # the panel's height
    top_width: Length = 100 * mm
    hole_z: Length = 195 * mm
    hole_d: Length = 32 * mm  # the handle's diameter: the hole is sized from it
    pilot_depth: Length = 31 * mm  # into the edge: the screw's length less the lip
    bolt: Bolt = WOOD_SCREW
    screws = True
    screws_across = False  # the option with the ends over the sides: screws through the end, into the sides

    def build(self):
        self.plane = Datum.frame(at=(-T / 2, 0 * mm, 0 * mm), normal="+x")  # u +y, v +z, n +x
        w, t = self.width / 2, self.top_width / 2
        outline = (Sketch.path(start=(-w, 0 * mm)).line_to((w, 0 * mm), key="bottom")
                   .line_to((w, self.height), key="edge_r").line_to((t, self.peak), key="slope_r").fillet(15 * mm)
                   .line_to((-t, self.peak), key="top").fillet(15 * mm).line_to((-w, self.height), key="slope_l")
                   .close(key="edge_l"))
        self.panel = Extrude(outline.on(self.plane), T)
        self.outer = Datum.frame(at=(T / 2, 0 * mm, 0 * mm), normal="+x")  # the far face: a cut runs against n
        self.hole = Extrude(Sketch.circle(fit(self.hole_d, "clearance") / 2).on(self.outer, offset=(0 * mm, self.hole_z)),
                            cut=True)
        self.port("handle_hole", self.hole.side, load="up")  # the dowel pulls up on the hole's top
        self.port("crown", self.panel.side["top"])
        self.port("slope", self.panel.side["slope_r"])
        self.port("inside", self.panel.end)  # n +x: faces into the tote on the front end, the back end is turned
        self.port("foot", self.panel.side["bottom"], load="up")
        if self.screws_across:  # through the panel's outer lip, at each side's middle, up the side
            # the start face's frame sits on the sketch's origin (z = 0), not at its centroid: measured
            at = [(s * (self.width / 2 - T / 2), h) for s in (-1, 1) for h in SCREW_HEIGHTS]
            self.nails = Holes(clearance(self.bolt), at=at).through(self.panel.start)
            sink = (self.bolt.head_d - clearance(self.bolt)) / 2
            self.sink = Chamfer(sink, edges_between=(self.panel.start, self.nails.wall))
            self.port("fixings", self.nails, hardware=self.bolt)
        if self.screws:  # pilot holes in the edges, one set each side
            at = [(0 * mm, h - self.height / 2) for h in SCREW_HEIGHTS]
            self.pilot_r = Holes(PILOT_RATIO * self.bolt.d, depth=self.pilot_depth, at=at).through(self.panel.side["edge_r"])
            self.pilot_l = Holes(PILOT_RATIO * self.bolt.d, depth=self.pilot_depth, at=at).through(self.panel.side["edge_l"])


class Dowel(Part):
    """The handle: a round pine dowel along x, centred on its origin."""
    material = "pine"
    length: Length = 500 * mm
    diameter: Length = 32 * mm

    def build(self):
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.rod = Extrude(Sketch.circle(self.diameter / 2).on(self.plane), self.length)
        self.port("grip", self.rod.side)


class Relief(Tool):
    """The extra depth of a side's groove, for the bottom to swell into: a block cut from the groove's floor."""
    length: Length = 464 * mm
    depth: Length = 1 * mm
    width: Length = 12.4 * mm

    def build(self):
        self.block = Box(self.length, self.depth, self.width)


class Bottom(Part):
    """The bottom, floating in its grooves, its grain along x."""
    material = "pine"
    length: Length = 476 * mm
    width: Length = 196 * mm

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)
        self.port("upper", self.board.top)
        self.port("lower", self.board.bottom)


class ToolTote(Assembly):
    length: Length = 500 * mm  # outside, along x
    width: Length = 220 * mm  # outside, along y
    height: Length = 130 * mm  # the sides' top above the floor
    raised: Length = 12 * mm  # the bottom's underside above the floor: the grooves' lower edge
    handle_z: Length = 195 * mm  # the dowel's axis above the floor
    groove_play: Length = 0.2 * mm  # the bottom's play on each face of its groove
    swell: Length = 1 * mm  # the bottom's room to swell across its grain, each side, beyond the groove's play
    handle_d: Length = 32 * mm  # the dowel: 25 to 35mm across fills a hand (assumed, typical)
    screw_length: Length = 40 * mm  # the wood screws' length
    bolt: Bolt = WOOD_SCREW  # the 4mm wood screws: their holes come from this

    def end_width(self) -> Length:
        return self.width - 2 * (T - wood.rebate_depth(T))  # the rebate leaves the outer lip of each side

    def side_length(self) -> Length:
        return self.length  # the sides run the full length: the end panels sit in their rebated ends

    side_kind = Side
    end_kind = End

    def corners(self):
        for hand, side in (("l", self.left), ("r", self.right)):
            for end_name, end in (("f", self.front), ("b", self.back)):
                setattr(self, f"corner_{hand}{end_name}",
                        wood.rebate(side, end, reason="the end panel sits in a rebate across the side's end, "
                                                        "glued and screwed: sawn with a hand saw"))

    def build(self):
        L, W, H = self.length, self.width, self.height
        gd = wood.groove_depth(T)  # the grooves' depth: 6mm, a third of the wall
        lip = T - wood.rebate_depth(T)  # the side's outer lip the screw passes through
        pilot = self.screw_length - lip  # what is left of the screw to bite into the other board
        self.left = self.side_kind(length=self.side_length(), height=H, pilot_depth=pilot, bolt=self.bolt).at(0 * mm, -(W / 2 - T / 2), 0 * mm)
        self.right = self.side_kind(length=self.side_length(), height=H, pilot_depth=pilot, bolt=self.bolt).at(0 * mm, W / 2 - T / 2, 0 * mm, turn=180 * deg)
        end = dict(width=self.end_width(), height=H, hole_z=self.handle_z, hole_d=self.handle_d, pilot_depth=pilot, bolt=self.bolt)
        self.front = self.end_kind(**end).at(-(L / 2 - T / 2), 0 * mm, 0 * mm)
        self.back = self.end_kind(**end).at(L / 2 - T / 2, 0 * mm, 0 * mm, turn=180 * deg)
        self.handle = Dowel(length=L, diameter=self.handle_d).at(0 * mm, 0 * mm, self.handle_z)
        self.bottom = Bottom(length=L - 2 * T + 2 * gd, width=W - 2 * T + 2 * (gd - self.swell)).at(0 * mm, 0 * mm, self.raised)
        self.corners()
        floats = "the bottom floats in a groove in each wall, unglued, so it can swell"
        for name, wall in (("l", self.left), ("r", self.right), ("f", self.front), ("b", self.back)):
            setattr(self, f"groove_{name}", wood.groove(wall, self.bottom, clearance=self.groove_play, reason=floats))
        # the sides' grooves are the full 6mm deep, the bottom reaches 5mm into them: the kit cuts a groove to what
        # the board reaches, so the last millimetre, the room to swell across the grain, is a relief cut beyond it
        floor = W / 2 - T + gd - self.swell + self.groove_play  # |y| of the groove floor the kit cut
        play = self.groove_play
        for name, side, sign in (("l", self.left, -1), ("r", self.right, 1)):
            relief = Relief(length=L - 2 * T, depth=self.swell, width=BOTTOM_T + 2 * play)
            setattr(self, f"relief_{name}", relief.at(0 * mm, sign * (floor + self.swell / 2), self.raised - play))
            setattr(self, f"relief_cut_{name}", Cut(side, by=relief))

    def checks(self):
        for groove in (self.groove_l_left, self.groove_r_right, self.groove_f_front, self.groove_b_back):
            for face in (self.bottom.upper, self.bottom.lower):  # the bottom's play in each groove: 0.1 to 0.25mm a face
                yield gap(face, groove.faces, at_least=0.1 * mm, at_most=0.25 * mm)
        parts = [self.left, self.right, self.front, self.back, self.bottom, self.handle]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        for end in (self.front, self.back):
            yield gap(self.handle.grip, end.handle_hole, at_least=0.05 * mm, at_most=0.15 * mm)  # the glue line
            yield gap(end.handle_hole, end.crown, at_least=25 * mm)  # long grain above the handle hole
            yield gap(end.handle_hole, end.slope, at_least=25 * mm)  # and beside it
        for side in (self.left, self.right) if self.side_kind.screws else ():  # a screw's hole keeps 1.5 diameters or more from the lip's end and edges
            for face in (side.end_a, side.end_b, side.rim, side.foot):
                yield gap(side.screw_holes, face, at_least=1.5 * self.bolt.d)
        yield gap(self.bottom.lower, self.front.foot, at_least=4 * mm)  # the groove's lower edge 4mm or more up (typical)
        yield gap(self.front.inside, self.back.inside, at_least=100 * mm)  # a hand is about 100mm wide
        yield gap(self.left.inside, self.right.inside, at_most=40 * BOTTOM_T)  # the bottom's span (typical)
        yield check("the dowel's axis is 45mm or more above the sides' top, clear for fingers under it",
                    self.handle_z - self.handle_d / 2 - self.height >= 45 * mm)
        span = self.length - 2 * T  # the dowel, held by its ends, pulled up at its middle by a hand
        load = 2 * 10 * 9.81  # N: 10kg, doubled for a shock
        stress = load * (span / (1 * mm)) / 4 / (3.14159265 * (self.handle_d / (1 * mm)) ** 3 / 32)
        yield check("the handle dowel's bending stress under 10kg doubled stays under pine's working stress "
                    "(about 10MPa, typical)", stress <= 10)
        lip = T - wood.rebate_depth(T)
        yield check("each screw bites 2/3 of its length or more into the board it is driven into (typical)",
                    self.screw_length - lip >= 2 * self.screw_length / 3)


__main_part__ = ToolTote
