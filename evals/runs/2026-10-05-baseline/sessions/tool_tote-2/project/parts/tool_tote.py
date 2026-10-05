"""A wooden tool tote in pine: the open-top carrier with two low sides, two tall
shaped ends and a round handle along the middle, between the ends' tops. About
500mm long outside, for hand tools carried round the house.

Intake (given = the user's words, assumed = the designer's):
- purpose: carry hand tools round the house, from room to room (given);
- what it carries: about 10kg of hand tools, in the open top, resting on the
  bottom board; the whole weight hangs from the handle when it is lifted
  (given: 10kg); it will be knocked about, so a dynamic factor of 3 is applied
  to the handle's and the bottom's stresses (given: "knocked about");
- plain or fancy: plain, a utility carrier with tapered, rounded ends (assumed);
- sizes: about 500mm long (given), outside along x; 200mm wide outside (assumed:
  a hand saw or a drill sits across it), 140mm high sides, the ends 260mm
  (assumed); a 35mm round handle 62mm over the sides' top, so a hand wraps it
  with room for the fingers (assumed);
- process and material: woodwork, pine (given); 12mm sides and bottom, 18mm
  ends (assumed: stock sizes of planed pine);
- tools: a saw, a drill and some clamps (given); a chisel for the rebates and
  grooves, and wood glue, are assumed;
- fixings: PVA glue throughout, and 4 brads per corner through the sides'
  rebate tongue (assumed); the handle is glued into blind holes drilled with a
  35mm spade bit (assumed); the bottom is NOT glued (floats in its grooves).

Options considered:
1. rebated corners (`wood.rebate`): the sides' ends are stepped, the ends sit
   in the steps, glued and pinned; the bottom floats in grooves in all four
   walls. Cut with a saw and a chisel: the user's tools.
2. finger-jointed corners (modelled in `options/finger_tote.py`): the strongest
   easy corner, but a dozen fingers a corner by hand saw, or a table saw and a
   jig, which the user does not have. The kit's `wood.finger_joint` refuses
   boards that do not end level (the ends stand taller than the sides), so the
   option writes the fingers out with `meeting()` slabs and `Cut`.
3. a plain glued and nailed butt corner: rejected, end grain does not glue
   (`making-joints`), and a tote that is knocked about would open at it.
4. the handle as a sawn board with a hand slot, or a divider across the middle:
   rejected, a round dowel in two drilled holes is the usual tote handle, and
   the drill is what the user has.
`aicad compare parts/tool_tote.py --option "finger options/finger_tote.py"`: both
build with 23/23 checks and no lints, 6 parts, 500 x 200 x 260mm; the rebated
tote weighs 2546.73g, the finger-jointed 2561.09g (14g more: the ends run the full
200mm width instead of 188mm); the differences are the four corners (rebate
against none: written out as slabs) and the ends' width. Neither carries more:
the load goes through the same ends, handle and grooves. Chosen: 1, because it
is cut with the user's hand tools (a saw and a chisel, four steps against about
forty-eight fingers), with long grain glued to long grain, and the finger option
adds weight and work the load does not need.

Pieces (one `Part` each, pine, process none): 2 sides, 2 ends, 1 bottom, 1
handle. Sides are `a` in `wood.rebate(side, end)`: they run the full 500mm and
are stepped 6mm deep over 18mm of their length; the ends, 188mm wide, sit in
the steps. The bottom is `b` in four `wood.groove`s, 10mm up from the walls'
bottom edges; it reaches 3mm into each side's groove and 5mm into each end's,
so it stops 1mm short of the groove's full depth (the numbers: a solid-wood
bottom, pine moves with the humidity), clearance 0.2mm. The handle is glued 12mm
into a blind hole in each end (`Cut(end, by=handle)`: the hole is the dowel's
own size), 6mm of the end's face left outside it.

Loads: the hand lifts the handle (`grip`, "up" on the handle's side); the floor
holds the tote up under the sides' and ends' bottom edges (`foot`, "up").
The load path when it is lifted: hand, handle, ends (the bearing of the dowel in
its holes), the rebate glue faces, the sides, the grooves, the bottom, the
tools. Grain: the sides' and ends' grain runs along their length/width, the
bottom's along the tote (the bottom is not modelled for movement, it is left a
millimetre short in its grooves).

Bill of materials:
- 2 x pine board 12 x 140 x 500mm (sides);
- 2 x pine board 18 x 188 x 260mm, cut to the end's taper (ends);
- 1 x pine board 12 x 182 x 474mm (bottom: one wide board or two edge-glued);
- 1 x 35mm round pine handle, 488mm long (a 35mm dowel, or turned);
- PVA wood glue; 16 x 1.6 x 30mm brads (4 a corner);
- tools: 35mm spade or Forstner bit, saw, chisel, clamps.

Departures from a skill's convention: `making-joints` lists a bottom that
carries the load as a fixed shelf in a dado, the sides running 10mm past it;
here the bottom is the box's bottom and sits in a groove in all four walls (the
box rule), 10mm up from the bottom edge: the same 10mm of side below it.
`mounting-and-bracing` is listed only because the handle's `grip` is loaded
across its face; it is not a bracket, so the bracket items do not apply."""
from itertools import combinations

from aicad import Assembly, Box, Cut, Datum, Extrude, Length, Part, Sketch, check, deg, mm, no_interference
from aicad.kits import wood

PI = 3.141592653589793
LOAD_KG = 10  # given
DYNAMIC = 3  # assumed: knocked about
PINE_E = 9000  # N/mm2, pine (typical, assumed)
PINE_ALLOWED = 10  # N/mm2: C16 softwood's 16 characteristic bending strength less ~40% for knots (assumed)


class Side(Part):
    process = "none"
    material = "pine"
    length: Length = 500 * mm
    thickness: Length = 12 * mm
    height: Length = 140 * mm

    def build(self):
        self.board = Box(self.length, self.thickness, self.height)
        self.port("foot", self.board.bottom, load="up")  # the floor holds the tote up under this edge


class End(Part):
    """An end panel standing on z=0, thickness along x, centred on x=0: the width
    to the shoulder (the sides' height), then tapering to the top width, the top
    corners rounded."""

    process = "none"
    material = "pine"
    width: Length = 188 * mm
    thickness: Length = 18 * mm
    shoulder: Length = 140 * mm
    height: Length = 260 * mm
    top_width: Length = 110 * mm
    top_round: Length = 15 * mm

    def width_at(self, z):
        if z <= self.shoulder:
            return self.width
        return self.width - (self.width - self.top_width) * ((z - self.shoulder) / (self.height - self.shoulder))

    def build(self):
        w, tw, s, h = self.width / 2, self.top_width / 2, self.shoulder, self.height
        # a plane square to x: n +x, u +y, v +z
        self.plane = Datum.frame(at=(-self.thickness / 2, 0 * mm, 0 * mm), normal="+x")
        self.panel = Extrude(
            Sketch.path(start=(-w, 0 * mm))
            .line_to((w, 0 * mm), key="foot")
            .line_to((w, s), key="edge_r")
            .line_to((tw, h), key="taper_r").fillet(self.top_round)
            .line_to((-tw, h), key="top").fillet(self.top_round)
            .line_to((-w, s), key="taper_l")
            .close(key="edge_l")
            .on(self.plane),
            self.thickness)
        self.port("foot", self.panel.side["foot"], load="up")  # the floor holds the tote up under this edge


class Handle(Part):
    process = "none"
    material = "pine"
    length: Length = 488 * mm
    diameter: Length = 35 * mm

    def build(self):
        self.axis = Datum.frame(normal="+x")
        self.dowel = Extrude(Sketch.circle(self.diameter / 2).on(self.axis), self.length)
        self.port("grip", self.dowel.side, load="up")  # the hand lifts it from underneath


class Bottom(Part):
    process = "none"
    material = "pine"
    length: Length = 474 * mm
    width: Length = 182 * mm
    thickness: Length = 12 * mm

    def build(self):
        self.board = Box(self.length, self.width, self.thickness)


class Tote(Assembly):
    length: Length = 500 * mm  # outside, along x (given: about 500mm)
    width: Length = 200 * mm  # outside, along y
    side_t: Length = 12 * mm
    end_t: Length = 18 * mm
    side_h: Length = 140 * mm
    end_h: Length = 260 * mm
    raised: Length = 10 * mm  # the grooves' lower edge above the walls' bottom edge
    handle_d: Length = 35 * mm
    handle_z: Length = 220 * mm  # the handle's axis above the floor
    handle_reach: Length = 12 * mm  # how far the handle is glued into each end
    bottom_t: Length = 12 * mm
    shy: Length = 1 * mm  # the bottom stops this short of each groove's depth (solid wood moves)

    def end_width(self):
        """The ends' width: between the sides, reaching into the rebates' steps."""
        return self.width - 2 * (self.side_t - wood.rebate_depth(self.side_t))

    def corners(self):
        for name, end in (("fl", self.left), ("fr", self.right)):
            setattr(self, f"r_{name}", wood.rebate(self.front, end, reason="a corner a hand saw and a chisel cut, glued and pinned"))
        for name, end in (("bl", self.left), ("br", self.right)):
            setattr(self, f"r_{name}", wood.rebate(self.back, end, reason="a corner a hand saw and a chisel cut, glued and pinned"))

    def build(self):
        L, W, ts, te = self.length, self.width, self.side_t, self.end_t
        self.front = Side(length=L, thickness=ts, height=self.side_h).at(0 * mm, -W / 2 + ts / 2, 0 * mm)
        self.back = Side(length=L, thickness=ts, height=self.side_h).at(0 * mm, W / 2 - ts / 2, 0 * mm, turn=180 * deg)
        end = dict(width=self.end_width(), thickness=te, shoulder=self.side_h, height=self.end_h)
        self.left = End(**end).at(-L / 2 + te / 2, 0 * mm, 0 * mm)
        self.right = End(**end).at(L / 2 - te / 2, 0 * mm, 0 * mm)
        inside_l = L - 2 * te
        self.handle = Handle(length=inside_l + 2 * self.handle_reach, diameter=self.handle_d).at(
            -inside_l / 2 - self.handle_reach, 0 * mm, self.handle_z)
        # the bottom reaches into each groove by its depth less `shy`
        side_in = wood.groove_depth(ts) - self.shy
        end_in = wood.groove_depth(te) - self.shy
        self.bottom = Bottom(length=inside_l + 2 * end_in, width=W - 2 * ts + 2 * side_in, thickness=self.bottom_t).at(
            0 * mm, 0 * mm, self.raised)
        self.corners()
        for name in ("front", "back", "left", "right"):
            setattr(self, f"g_{name}", wood.groove(getattr(self, name), self.bottom, clearance=0.2 * mm,
                                                    reason="the bottom floats in a groove, unglued"))
        self.h_left = Cut(self.left, by=self.handle)
        self.h_right = Cut(self.right, by=self.handle)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.handle, self.bottom]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        d = self.handle_d
        inside_l = self.length - 2 * self.end_t
        # the handle: a hand wraps it, with room for the fingers under it, and it carries the lift
        yield check("the grip is 30 to 38mm across, a hand's power grip (typical)", 30 * mm <= d <= 38 * mm)
        under = self.handle_z - d / 2 - self.side_h
        yield check("the fingers have 50mm or more under the handle, over the sides' top (typical)", under >= 50 * mm)
        force = LOAD_KG * 9.81 * DYNAMIC  # N
        d_mm, l_mm = d / mm, inside_l / mm
        stress = force * l_mm / 4 / (PI * d_mm ** 3 / 32)  # midspan bending, N/mm2
        yield check(f"the handle's bending stress under {LOAD_KG}kg x {DYNAMIC} stays under {PINE_ALLOWED}N/mm2 "
                    "(pine, knots allowed; assumed)", stress <= PINE_ALLOWED)
        # the ends: wood round the handle's hole
        at_hole = End(width=self.end_width(), shoulder=self.side_h, height=self.end_h).width_at(self.handle_z)
        yield check("the end keeps 25mm or more of wood each side of the handle's hole (typical)",
                    (at_hole - d) / 2 >= 25 * mm)
        yield check("the end keeps 20mm or more of wood above the handle's hole (typical)",
                    self.end_h - (self.handle_z + d / 2) >= 20 * mm)
        yield check("the handle is glued in 12mm or more, a blind hole leaving 5mm or more of the end's face",
                    self.handle_reach >= 12 * mm and self.end_t - self.handle_reach >= 5 * mm)
        # the bottom: in grooves, up from the edge, carrying the tools
        yield check("the grooves' lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        span = (self.width - 2 * self.side_t) / mm
        q = LOAD_KG * 9.81 * DYNAMIC / (l_mm * span)  # N/mm2 over the bottom
        sag = 5 * q * span ** 4 / (384 * PINE_E * (self.bottom_t / mm) ** 3 / 12)  # mm, a 1mm strip across the span
        yield check("the bottom's sag under the tools stays under 1.7mm per metre of its span (typical)",
                    sag <= 1.7 * span / 1000)


__main_part__ = Tote
