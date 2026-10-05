"""A pine tool tote: an open-top carrier for hand tools. Two gable end panels
carry a round handle along the middle; two sides and a floating plywood
bottom close the box between them. 500 x 250mm outside, 170mm to the sides'
top, 300mm to the end panels' top.

Intake (the user's words: "A wooden tool carrier in pine, the open-top kind
with a handle along the middle, about 500mm long, for carrying hand tools
around the house. It'll get knocked about and carry maybe 10kg. I've got
basic tools: a saw, a drill and some clamps."):
- purpose: carry hand tools around a house, by a handle (given);
- shape: open top, a handle along the middle, lengthwise (given); the
  classic tote: two end panels that rise to a gable, a round handle between
  their tops, sides and a bottom between them (assumed, the carpenter's tote:
  https://woodworkersinstitute.com/how-to-make-a-simple-tool-tote/,
  https://www.construct101.com/tool-tote-plans/);
- length: about 500mm outside (given); 250mm wide, 170mm to the sides' top
  and 300mm to the end panels' top (assumed: room for a drill, a hammer, a
  plane and a tape on a bottom 464 x 214mm inside);
- it carries: up to 10kg of tools, lifted by the handle and set down hard on
  a floor, knocked about (given); a x2 shock factor on the handle and the
  bottom (assumed);
- plain or fancy: plain, a working tote; square edges (assumed);
- material: pine (given) for the ends, sides and handle, 18mm planed board
  (assumed); the bottom is 6mm plywood in grooves (assumed, see Options);
- how it is made: a saw, a drill and clamps (given): hand-sawn rebates and
  grooves, a drilled hole; PVA glue and screws; no table saw, jig or router
  (assumed);
- must it come apart? No: glued and screwed furniture-grade carrier (assumed).

Bill of materials (bought in, cut to size):
- 2 x end panels, 18 x 250 x 300mm pine, the grain running up the panel so the
  wood over the handle hole is loaded along the grain (not modelled);
- 2 x sides, 18 x 482 x 170mm pine, the grain along the length;
- 1 x bottom, 6mm plywood, 476 x 226mm: floats in the grooves, unglued;
- 1 x handle, 32mm pine dowel, 500mm long, glued through both end panels,
  flush with their outsides, the hole sized fit(32mm, "close");
- 12 x 4 x 40mm countersunk wood screws, 3 a corner, and PVA wood glue on
  each rebate; the 4.5mm clearance holes are in the end panels' lips
  (ISO 273 normal, the project's [fits] clearance is 0) and the 2.5mm pilot
  holes in the sides' end grain (7/64in = 2.8mm for a #8 screw in softwood,
  60 to 70% of the shank: https://whatdrillbit.com/pilot-hole-size-for-8-screw),
  both modelled.

Options considered:
1. Rebated corners, glued and screwed (chosen). A saw and a chisel cut them,
   which the user has: four rebates and a few screws a corner. The side's
   long-grain face meets the end panel's long-grain edge (good glue), the
   side's end grain sits behind the panel's lip, and the screws hold the lip.
2. Finger (box) joints (options/finger.py, written out with `meeting` and
   `Cut`: `wood.finger_joint` refuses a gable end, since both boards must end
   level along the corner): the strongest easy corner, but nine fingers a
   corner, 36 cuts to saw by hand, or a table saw and a jig, which the user
   does not have. `aicad compare parts/tool_tote.py --option "finger
   options/finger.py"`: both 500 x 250 x 300mm, 6 parts; the rebated tote
   3426.93g with 26/26 checks and the fingered one 3428.88g with 24/24
   (no screw checks), no lints in either. Strength is not modelled, so the
   numbers do not separate them: the user's tools decide.
3. A plain butt corner, screwed: the beginner's default (end grain on long
   grain); rejected, not modelled.
The bottom: a 6mm plywood panel floating in a groove in all four walls (the
box convention) against a pine board screwed up from below. The groove was
chosen: plywood is stable, the lip under the groove carries the tools, and
a screwed bottom puts screws into end grain. A solid pine bottom wider
than 300mm would also need room to expand.

Pieces: two End (gable, pine), two Side (pine), a Bottom (plywood) and a
Handle (pine dowel), each `process = "none"`; the ToolTote assembly places
them and cuts the joints.

Loads: the tote is lifted by the handle, so the dowel's grip port is loaded
"up" (the hand lifts it), and each end panel's handle_seat port is loaded
"up" (the dowel lifts the panel by the hole's roof). The tote stands on the
four walls' bottom edges, loaded "up" by the floor; the bottom is raised
10mm and carries nothing to the floor. The tools rest on the bottom's top
face (its "tools" port, "down"), and the groove lips carry them to the walls.

Departures: the plywood bottom against "in pine" (given for the body; the
convention for a box bottom is a plywood panel in a groove), and the handle,
a dowel glued through holes in the end panels, which no wood-kit call covers:
it is a hole in each end panel (`Extrude` cut) sized fit(d, "close"). A
tote that lies and stands on its sides' edges carries nothing a bracket
carries, so `mounting-and-bracing` (listed because the handle's and seat's
ports state loads across curved faces) has no bracket, hook or wall fixing
to check.
"""
from itertools import combinations

from aicad import (Assembly, Bolt, Box, Cut, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, fit, gap, meeting, mm,
                   deg, no_interference)
from aicad.kits import wood

T = 18 * mm  # the pine boards: planed 18mm
# a 4mm wood screw: ISO 273 clearance 4.5mm; the pilot is 2.5mm in softwood
# (60 to 70% of the shank: https://whatdrillbit.com/pilot-hole-size-for-8-screw, 7/64in = 2.8mm for #8)
WOOD4 = Bolt(name="WOOD4", d=4 * mm, head_d=8 * mm, head_h=3 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
             clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})
PILOT = 2.5 * mm
SCREW_Z = [35 * mm, 85 * mm, 135 * mm]  # three a corner, up the side (the groove is at 10 to 16mm)
SCREW_L = 40 * mm
HANDLE_D = 32 * mm  # the grip: 30 to 45mm across (https://www.ccohs.ca/oshanswers/ergonomics/handtools/tooldesign.html)
BOTTOM_T = 6 * mm
LOAD_KG = 10  # given
SHOCK = 2  # the load is set down hard and knocked about: a x2 factor on the handle and the bottom (assumed)
# Scots pine's modulus of rupture 83MPa: https://www.mdpi.com/1999-4907/15/3/567
PINE_MOR = 83
# Baltic birch plywood 30MPa across the face grain (45 along): https://shanonply.com/product/avron-baltic-birch-plywood/
PLY_MOR = 30


class Side(Part):
    """A side: x along its length, 18mm thick along y, standing on z = 0, its inner face +y."""

    material = "pine"
    length: Length = 482 * mm
    height: Length = 170 * mm
    screwed = True  # drill the pilot holes in the end grain for the screwed corner

    def build(self):
        self.board = Box(self.length, T, self.height)
        if self.screwed:  # on an end face, u runs along y and v up: the screws are centred in the thickness
            at = [(0 * mm, z - self.height / 2) for z in SCREW_Z]
            self.pilot_right = Holes(PILOT, depth=SCREW_L - (T - wood.rebate_depth(T)), at=at).through(self.board.right)
            self.pilot_left = Holes(PILOT, depth=SCREW_L - (T - wood.rebate_depth(T)), at=at).through(self.board.left)
        self.port("floor", self.board.bottom, load="up")  # the tote stands on the sides' bottom edges


class End(Part):
    """An end panel: a gable, x across, 18mm thick along y, standing on z = 0, its inner face +y."""

    material = "pine"
    width: Length = 250 * mm
    height: Length = 300 * mm
    shoulder: Length = 170 * mm  # where the gable starts, at the sides' height
    top_width: Length = 110 * mm
    hole_z: Length = 258 * mm  # the handle's axis above the foot, 42mm under the top
    screwed = True  # drill the screws' clearance holes through the lips

    def build(self):
        w, tw = self.width / 2, self.top_width / 2
        outline = (Sketch.path(start=(-w, 0 * mm)).line_to((w, 0 * mm), key="base").line_to((w, self.shoulder))
                   .line_to((tw, self.height)).line_to((-tw, self.height)).line_to((-w, self.shoulder)).close())
        self.plane = Datum.frame(at=(0 * mm, -T / 2, 0 * mm), normal="+y")  # u -x, v +z
        self.board = Extrude(outline.on(self.plane), T)
        # the handle's seat: a hole right through, sized to the dowel
        self.seat_plane = Datum.frame(at=(0 * mm, T / 2, self.hole_z), normal="+y")  # on the inner face, n out of the body
        self.seat = Extrude(Sketch.circle(fit(HANDLE_D, "close") / 2).on(self.seat_plane), T, cut=True)
        self.port("floor", self.board.side["base"], load="up")  # it stands on its bottom edge too
        self.port("outer", self.board.start)  # the outside face, for the overall length
        self.port("handle_seat", self.seat.side, load="up")  # the dowel pulls the panel up by the hole's roof
        if self.screwed:  # from the outside face, through the lip that is left over the side's end
            self.outer_plane = Datum.frame(at=(0 * mm, -T / 2, 0 * mm), normal="-y")  # n out of the body: u +x, v +z
            for i, (sx, z) in enumerate((sx, z) for sx in (-1, 1) for z in SCREW_Z):
                at = (sx * (self.width / 2 - T / 2), z)
                self.add(f"screw_{i}", Extrude(Sketch.circle(clearance(WOOD4) / 2).on(self.outer_plane, offset=at),
                                               T, cut=True))


class Bottom(Part):
    material = "plywood"
    length: Length = 476 * mm
    width: Length = 226 * mm

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)
        self.port("tools", self.board.top, load="down")  # the tools rest on it; the groove lips carry them


class Handle(Part):
    """A dowel along x."""

    material = "pine"
    length: Length = 492 * mm

    def build(self):
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.rod = Extrude(Sketch.circle(HANDLE_D / 2).on(self.axis), self.length)
        self.port("grip", self.rod.side, load="up")  # the hand lifts it by the underside


class ToolTote(Assembly):
    length: Length = 500 * mm  # outside, along x (given: about 500mm)
    width: Length = 250 * mm  # outside, along y (assumed)
    height: Length = 170 * mm  # floor to the sides' top (assumed)
    end_height: Length = 300 * mm  # floor to the end panels' top, the gable (assumed)
    handle_drop: Length = 42 * mm  # the end panels' top to the handle's axis: 25mm of wood over a 32mm hole
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge
    corner = "rebate"  # or "finger" (options/finger.py)
    side_kind = Side  # the finger option uses boards with no screw holes
    end_kind = End

    def build(self):
        l, w, h = self.length, self.width, self.height
        hole_z = self.end_height - self.handle_drop
        rebate = wood.rebate_depth(T)  # 9mm: how far a side's end reaches into an end panel
        rebated = self.corner == "rebate"
        side_len = l - 2 * (T - rebate) if rebated else l
        self.front = self.side_kind(length=side_len, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = self.side_kind(length=side_len, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        end = dict(width=w, height=self.end_height, shoulder=h, hole_z=hole_z)
        self.left = self.end_kind(**end).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = self.end_kind(**end).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        depth = wood.groove_depth(T)  # 6mm: how far the bottom reaches into each wall
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=w - 2 * T + 2 * depth).at(0 * mm, 0 * mm, self.raised)
        self.handle = Handle(length=l).at(0 * mm, 0 * mm, hole_z)  # through both end panels, flush with their outsides
        for name, side in (("f", self.front), ("b", self.back)):
            for end_name, end_panel in (("l", self.left), ("r", self.right)):
                if rebated:
                    joint_ = wood.rebate(end_panel, side, reason="a glued and screwed rebate: the side's long-grain face "
                                         "against the end panel's long-grain edge, screws through the lip; "
                                         "made with a saw and a chisel")
                    setattr(self, f"corner_{name}{end_name}", joint_)
                else:  # written out: wood.finger_joint wants both boards level at the top, and the gable is taller
                    m = meeting(end_panel, side)
                    fingers = m.slabs(count=9, along="+z")  # about as wide as the board is thick, an odd count
                    setattr(self, f"corner_{name}{end_name}_m", m)
                    setattr(self, f"corner_{name}{end_name}_end", Cut(end_panel, by=fingers[0::2]))
                    setattr(self, f"corner_{name}{end_name}_side", Cut(side, by=fingers[1::2]))
        floats = "the bottom floats in a groove, unglued"
        for name, wall in (("f", self.front), ("b", self.back), ("l", self.left), ("r", self.right)):
            setattr(self, f"groove_{name}", wood.groove(wall, self.bottom, clearance=0.2 * mm, reason=floats))

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom, self.handle]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        yield gap(self.left.outer, self.right.outer, at_least=499 * mm, at_most=501 * mm)  # name: given length
        # the handle: a grip 30 to 45mm across, 120mm or more between the end panels, clear of the sides
        r = HANDLE_D / 2
        yield check("handle grip is 30 to 45mm across (CCOHS)", 30 * mm <= HANDLE_D <= 45 * mm)
        yield check("handle has 120mm or more of free grip between the end panels (CCOHS, about 120mm)",
                    self.length - 2 * T >= 120 * mm)
        yield check("handle's underside clears the sides' top by 50mm or more for the fingers (assumed, typical)",
                    self.end_height - self.handle_drop - r - self.height >= 50 * mm)
        yield check("25mm or more of wood over the handle hole, as the pine tote plan (Woodworkers Institute)",
                    self.handle_drop - fit(HANDLE_D, "close") / 2 >= 25 * mm)
        # the dowel as a beam, loaded at its middle by the load x2 for knocks, supported at the end panels' inner faces
        force_n = LOAD_KG * 9.81 * SHOCK
        span = (self.length - 2 * T) / mm
        stress = (force_n * span / 4) / (3.14159265 * (HANDLE_D / mm) ** 3 / 32)  # M / Z, N/mm2 = MPa
        yield check(f"handle bends at {stress:.1f}MPa, under a fifth of pine's 83MPa modulus of rupture (Scots pine)",
                    stress <= PINE_MOR / 5)
        # the bottom: a strip across its short span, simply supported on the long grooves, the load spread over it
        inside_w = (self.width - 2 * T) / mm
        pressure = force_n / ((self.length - 2 * T) / mm * inside_w)
        bottom_stress = 6 * (pressure * inside_w ** 2 / 8) / (BOTTOM_T / mm) ** 2
        yield check(f"6mm plywood bottom bends at {bottom_stress:.1f}MPa across its {inside_w:.0f}mm span, under a fifth "
                    "of birch plywood's 30MPa across the grain (Baltic birch)", bottom_stress <= PLY_MOR / 5)
        yield check("the bottom's groove is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("the bottom is 6mm plywood, in grooves a third of the pine deep, so each wall keeps 12mm of pine",
                    T - wood.groove_depth(T) >= 12 * mm)
        if self.corner == "rebate":
            lip = T - wood.rebate_depth(T)
            yield check("each screw bites two thirds of its length or more into the side's end grain (typical)",
                        SCREW_L - lip >= 2 * SCREW_L / 3)
            yield check("a screw is 10mm or more from the groove, and from the side's top edge (typical)",
                        min(SCREW_Z[0] - (self.raised + BOTTOM_T), self.height - SCREW_Z[-1]) >= 10 * mm)


__main_part__ = ToolTote
