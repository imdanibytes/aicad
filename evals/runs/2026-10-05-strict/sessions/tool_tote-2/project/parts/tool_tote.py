"""A pine tool tote, 500mm long: an open-top carrier with a round handle along the middle, for hand tools.

Intake:
- purpose: carry hand tools around the house (given);
- what it carries: about 10kg of tools, and it gets knocked about (given); I take a jolt factor of 2 when it is
  lifted or set down (assumed);
- plain or fancy: plain and conventional (assumed); no lid, an open top (given);
- constraints: about 500mm long (given); pine (given); made with a saw, a drill and clamps (given), plus a chisel,
  a mallet and a square for the joints, which any such kit has (assumed); glued and screwed (assumed);
- sizes I chose: 200mm wide outside, sides 150mm tall, handle axis 215mm above the floor, 32mm round handle, 18mm
  pine for the sides and ends, 9mm pine for the bottom (all assumed; the width and the sides suit a 450mm hand saw
  lying lengthwise, a drill and clamps).

Pieces (one Part each, process "none", material pine; a cutting list):
- 2 x side, 500 x 150 x 18mm, the grain along its length;
- 2 x end, 182mm wide at the base, 260mm tall, 18mm thick, shaped: shoulders rise from the sides' top to a 90mm neck
  with a round crown, and a 32.2mm hole takes the handle; the grain runs up it, along the handle's pull;
- 1 x handle, a 32mm pine dowel, 500mm, glued in the ends' holes (an 0.1mm clearance each side for the glue), its
  ends flush with the ends' outside faces; hardwood (beech) would be stronger, pine is what was asked for;
- 1 x bottom, 475.6 x 174 x 9mm, the grain along its length, floating in a groove in all four walls, unglued.

Bill of materials (bought in, named not checked):
- 8 x 4 x 40mm countersunk wood screws, two through each side's lip into the end's edge at each corner;
- PVA wood glue for the corners and the handle (not the bottom); clear finish if wanted.

Structure and joints:
- corners: a rebate (`wood.rebate`), glued and screwed. The side is cut with a step on its inner end and the end sits
  in it, its edge reaching 9mm (half the 18mm) into the side; the side's lip is long grain glued to the end's
  long-grain edge, and the 4 x 40 screws pass through the lip into the end's edge (clearance hole 4.5mm in the lip,
  3mm pilot in the end). The ends are 182mm wide (200mm less two lips of 9mm). The load path: the hand lifts the
  handle, the handle pulls the ends up, the ends carry the sides and the bottom by their glued rebates, screws and
  the bottom's grooves.
- bottom: in a groove in all four walls (`wood.groove`), a third of the wall deep (6mm), its lower edge 6mm above the
  walls' bottom edge, unglued. The side grooves have 1mm of room each side and at the floor (`play`): the bottom's
  grain runs along x, so it swells across its width: flatsawn pine moves about 2% of its width over the whole
  moisture range (3.5mm over 174mm, typical), about half that between seasons indoors, and 2mm of room (1mm each
  side) takes the seasonal half. The end grooves have 0.2mm: along the grain it hardly moves.
- handle: a round dowel through a drilled hole in each end; it is the part the user's hand carries, 215mm up so its
  underside is 49mm above the sides' top, enough room for fingers to wrap round it.
- not modelled: grain, glue, wood movement and finish are not in aicad; the bottom is unglued (said above).

Options considered (`aicad compare parts/tool_tote.py options/tool_tote_finger.py`):
1. rebated corners, glued and screwed (chosen): 2756g, 500 x 200 x 260mm, 28/28 checks. Cut with a saw and a
   chisel; the user has no table saw, router or jig, and the rebate is the corner the skill gives for hand tools.
2. finger-jointed corners (options/tool_tote_finger.py, the joint written out as odd slabs because `wood.finger_joint`
   refuses an end that rises past the corner): 2764.6g, the same 500 x 200 x 260mm, 28/28 checks. It carries the same
   load, but needs a table saw and jig (the user's tools are a saw, a drill and clamps), so it is not chosen; the
   corners differ only in the joint, and the ends run the full 200mm.
3. a centre divider with a hand hole (a different handle, two compartments): not modelled; it splits the 500mm
   length so a long saw would not lie in it, and the user asked for a handle along the middle.
4. a bottom nailed under the walls: rejected, a 10kg load pulls the nails; the groove carries it in the walls.

Loads: the hand lifts the handle (`handle.grip`, load="up"); the tools rest on the bottom (`bottom.tools`,
load="down"); the tote stands on its walls' bottom edges, free-standing, none stated.

Departures from a skill's convention: `making-joints` says a bottom wider than 300mm floats with room to expand: this
one is 174mm and 475.6mm and floats with 1mm of room across the grain; `mounting-and-bracing` is about brackets and
cleats against a wall, so most of its items do not apply to a hand-carried tote."""
from itertools import combinations
from math import pi

from aicad import (Assembly, Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance,
                   deg, fit, gap, mm, no_interference)
from aicad.kits import wood

LOAD_KG, JOLT = 10, 2  # what it carries (given) and the jolt factor when carried or set down (assumed)
DESIGN_STRESS = 24 / 3  # MPa: EN 338 strength class C24 softwood bending 24 MPa, with a safety factor of 3
T = 18 * mm  # the pine stock of the sides and the ends
SCREW_L = 40 * mm  # the screws' length (the catalog's Bolt has none)
SCREW = Bolt(name="4x40", d=4 * mm, head_d=8 * mm, head_h=3.5 * mm, nut_af=7 * mm, nut_h=3 * mm,
             clearances={"close": 4.1 * mm, "normal": 4.3 * mm, "loose": 4.6 * mm})


class Side(Part):
    process = "none"
    material = "pine"
    SCREWED = True  # a rebated corner is glued and screwed through the side's lip
    length: Length = 500 * mm
    height: Length = 150 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)  # along x; the outside is its front, the inside its back
        if self.SCREWED:
            x, v = self.length / 2 - T / 2, self.height / 4
            self.screw_holes = Holes(clearance(SCREW), at=[(-x, -v), (-x, v), (x, -v), (x, v)]).through(
                self.board.front)
            self.sink = Chamfer(1.5 * mm, edges_between=(self.board.front, self.screw_holes.wall))
            self.port("screws", self.screw_holes, hardware=SCREW)


class End(Part):
    process = "none"
    material = "pine"
    SCREWED = True
    width: Length = 182 * mm
    height: Length = 150 * mm  # the sides' height: the shoulders start here
    handle_z: Length = 215 * mm
    handle_d: Length = 32 * mm
    neck: Length = 90 * mm

    def build(self):
        self.plane = Datum.frame(normal="+x")  # u +y, v +z, n +x: the profile stands upright, T thick along x
        hw, nw, hz = self.width / 2, self.neck / 2, self.handle_z
        profile = (Sketch.path(start=(-hw, 0 * mm)).line_to((hw, 0 * mm), key="bottom")
                   .line_to((hw, self.height), key="edge_r")
                   .line_to((nw, self.height + 40 * mm), key="shoulder_r").line_to((nw, hz), key="neck_r")
                   .arc_to((-nw, hz), center=(0 * mm, hz), key="crown")
                   .line_to((-nw, self.height + 40 * mm), key="neck_l").line_to((-hw, self.height), key="shoulder_l")
                   .line_to((-hw, 0 * mm), key="edge_l").close())
        self.body = Extrude(profile.on(self.plane), T)
        self.outer = Datum.frame(at=(T, 0 * mm, 0 * mm), normal="+x")  # the far face: a cut runs against n
        self.hole = Extrude(Sketch.circle(fit(self.handle_d, "clearance") / 2).on(self.outer, offset=(0 * mm, hz)),
                            cut=True)
        self.port("socket", self.hole.side)
        if self.SCREWED:
            self.pilots()

    def pilots(self):
        # pilot holes for the side's screws, in the end's two vertical edges: 75% of the screw's diameter (softwood,
        # typical), as deep as the screw is long less the side's lip and 6mm so the tip stops short
        pilot, depth = 0.75 * SCREW.d, SCREW_L - wood.rebate_depth(T) - 6 * mm
        at = [(0 * mm, -self.height / 4), (0 * mm, self.height / 4)]  # u runs along x: the end's middle
        self.pilot_r = Holes(pilot, depth, at=at).through(self.body.side["edge_r"])
        self.pilot_l = Holes(pilot, depth, at=at).through(self.body.side["edge_l"])
        self.port("pilots_r", self.pilot_r, hardware=SCREW)
        self.port("pilots_l", self.pilot_l, hardware=SCREW)


class Handle(Part):
    process = "none"
    material = "pine"
    length: Length = 500 * mm
    diameter: Length = 32 * mm

    def build(self):
        self.plane = Datum.frame(normal="+x")
        self.dowel = Extrude(Sketch.circle(self.diameter / 2).on(self.plane), self.length)
        self.port("grip", self.dowel.side, load="up")


class Bottom(Part):
    process = "none"
    material = "pine"
    length: Length = 475.6 * mm
    width: Length = 174 * mm
    thickness: Length = 9 * mm

    def build(self):
        self.board = Box(self.length, self.width, self.thickness)
        self.port("tools", self.board.top, load="down")
        self.port("edge_f", self.board.front)
        self.port("edge_b", self.board.back)
        self.port("edge_l", self.board.left)
        self.port("edge_r", self.board.right)


class ToolTote(Assembly):
    SIDE, END = Side, End  # a variant swaps the corner's boards (options/tool_tote_finger.py)
    length: Length = 500 * mm
    width: Length = 200 * mm
    height: Length = 150 * mm  # the sides
    handle_z: Length = 215 * mm  # the handle's axis above the floor
    handle_d: Length = 32 * mm
    bottom_t: Length = 9 * mm
    raised: Length = 7 * mm  # the groove's lower edge above the walls' bottom edge
    play: Length = 1 * mm  # the solid bottom's room across the grain: clearance on each face of the side grooves

    def end_width(self):
        """The end between the sides, reaching a rebate's depth into each (the rebate leaves the outer half)."""
        return self.width - 2 * (T - wood.rebate_depth(T))

    def corners(self):
        corner = "rebated corner: the end sits in a step across the side's inner edge, glued and screwed"
        self.r_fl = wood.rebate(self.front, self.end_l, reason=corner)
        self.r_fr = wood.rebate(self.front, self.end_r, reason=corner)
        self.r_bl = wood.rebate(self.back, self.end_l, reason=corner)
        self.r_br = wood.rebate(self.back, self.end_r, reason=corner)

    def build(self):
        L, W, H = self.length, self.width, self.height
        groove = wood.groove_depth(T)
        self.front = self.SIDE(length=L, height=H).at(0 * mm, -W / 2 + T / 2, 0 * mm)
        self.back = self.SIDE(length=L, height=H).at(0 * mm, W / 2 - T / 2, 0 * mm, turn=180 * deg)
        end = dict(width=self.end_width(), height=H, handle_z=self.handle_z, handle_d=self.handle_d)
        self.end_l = self.END(**end).at(-L / 2, 0 * mm, 0 * mm)
        self.end_r = self.END(**end).at(L / 2 - T, 0 * mm, 0 * mm)
        self.handle = Handle(length=L, diameter=self.handle_d).at(-L / 2, 0 * mm, self.handle_z)
        end_clear = 0.2 * mm  # along the grain the bottom hardly moves
        self.bottom = Bottom(length=L - 2 * T + 2 * (groove - end_clear), width=W - 2 * T + 2 * (groove - self.play),
                             thickness=self.bottom_t).at(0 * mm, 0 * mm, self.raised)
        self.corners()
        floats = "the bottom floats in a groove, unglued"
        self.g_f = wood.groove(self.front, self.bottom, clearance=self.play, reason=floats)
        self.g_b = wood.groove(self.back, self.bottom, clearance=self.play, reason=floats)
        self.g_l = wood.groove(self.end_l, self.bottom, clearance=end_clear, reason=floats)
        self.g_r = wood.groove(self.end_r, self.bottom, clearance=end_clear, reason=floats)

    def checks(self):
        L, W, T_ = self.length, self.width, T
        parts = [self.front, self.back, self.end_l, self.end_r, self.handle, self.bottom]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        # the sizes the user gave and the room a hand needs
        yield check("about 500mm long: within 5% of the given 500mm", abs(L - 500 * mm) <= 25 * mm)
        yield check("hand room: the handle's underside is 40mm or more above the sides' top (typical)",
                    self.handle_z - self.handle_d / 2 - self.height >= 40 * mm)
        yield check("the handle's grip is 100mm or more between the ends (a hand is 85 to 100mm wide, typical)",
                    L - 2 * T_ >= 100 * mm)
        # the load: 10kg, jolted, as a point load at mid-span (bending, N and mm)
        force = LOAD_KG * 9.81 * JOLT
        handle_stress = force * ((L - 2 * T_) / mm) / 4 / (pi * (self.handle_d / mm) ** 3 / 32)
        yield check("the handle bears 10kg x 2 in bending, within C24 softwood's 24MPa over a safety factor of 3 "
                    "(typical)", handle_stress <= DESIGN_STRESS)
        bottom_stress = force * ((W - 2 * T_) / mm) / 4 / (100 * (self.bottom_t / mm) ** 2 / 6)
        yield check("the bottom bears 10kg x 2 as a point load over a 100mm strip, within 8MPa (typical)",
                    bottom_stress <= DESIGN_STRESS)
        # the end's wood round the handle's hole
        yield check("the end leaves 25mm or more of wood each side of the handle's hole (typical)",
                    (self.end_l.neck - self.handle_d) / 2 >= 25 * mm)
        # the handle in its holes, and the bottom floating in its grooves
        for end in (self.end_l, self.end_r):
            yield gap(self.handle.grip, end.socket, at_least=0.05 * mm, at_most=0.25 * mm)
        yield gap(self.bottom.edge_f, self.g_f_front.faces, at_least=0.5 * mm, at_most=1.5 * mm)
        yield gap(self.bottom.edge_b, self.g_b_back.faces, at_least=0.5 * mm, at_most=1.5 * mm)
        yield gap(self.bottom.edge_l, self.g_l_end_l.faces, at_least=0.1 * mm, at_most=0.3 * mm)
        yield gap(self.bottom.edge_r, self.g_r_end_r.faces, at_least=0.1 * mm, at_most=0.3 * mm)
        yield check("the groove's lower edge is 4mm or more above the walls' bottom edge, and the wood under it as "
                    "tall as the groove is deep (typical)",
                    self.raised - self.play >= max(4 * mm, wood.groove_depth(T)))


__main_part__ = ToolTote
