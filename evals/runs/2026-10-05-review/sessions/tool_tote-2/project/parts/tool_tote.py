"""A pine tool tote, 500mm long: two tall shaped ends joined by two low sides, a
plywood bottom floating in grooves, and a round hardwood handle along the middle
between the ends. Open top, plain, made with a saw, a drill and clamps.

Intake (the user's words: "A wooden tool carrier in pine, the open-top kind with a
handle along the middle, about 500mm long, for carrying hand tools around the
house. It'll get knocked about and carry maybe 10kg. I've got basic tools: a saw,
a drill and some clamps."):
- purpose: carry hand tools around the house (given);
- kind: open top, a handle along the middle (given);
- length: about 500mm, taken as 500mm outside, along the handle (given);
- material: pine (given); 18mm boards for the ends and sides, the usual planed
  3/4in board (assumed);
- what it carries: about 10kg of hand tools, knocked about (given); designed
  for 3 times that, 30kg, for knocks and for being set down hard (assumed);
- width 200mm and sides 120mm high, outside (assumed: a saw, a hammer, a drill and
  a tape lie in a 164mm wide, about 100mm deep tray);
- plain or fancy: plain, a saw-cut taper on the ends the only shaping (assumed);
- tools: a hand saw, a drill and clamps, no table saw, no router (given): so the
  corners are rebates cut with a saw and chisel, and the bottom's grooves are
  sawn and chiselled (or a plough plane) (assumed);
- fixings: PVA glue and wood screws (assumed); finish: oil or varnish, not
  modelled (assumed); must it come apart: no (assumed).

Bill of materials (bought in or cut from stock; only the holes are modelled):
- 2 x 18 x 200 x 255mm pine, the ends (one 200mm board each, tapered with a saw
  above the 130mm shoulder);
- 2 x 18 x 120 x 482mm pine, the sides;
- 1 x 9 x 176 x 476mm plywood, the bottom;
- 1 x 32mm beech dowel, 488mm long, the handle (hardwood dowel stock);
- 8 x 4 x 40mm wood screws (pan head, steel; modelled as `WOOD4`), 2 a corner,
  with PVA glue in every rebate; PVA glue in the handle's stopped holes.

Options considered:
1. Rebated corners, the ends' inner halves rebated so the sides run into them and
   the ends' outer halves cover the sides' end grain, glued and screwed (chosen).
   The corner for hand tools (making-joints: a box corner, hand tools or a
   beginner -> rebate): two saw cuts and a chisel clean-up.
2. The same rebate the other way, the ends between the sides, the sides rebated
   (`options/tool_tote_between.py`, modelled and compared:
   `aicad compare parts/tool_tote.py --option "between options/tool_tote_between.py"`).
   Same size, 500 x 200 x 255mm, same 33/33 checks and no lints; 2645.9g against
   2670.1g (24g lighter); it differs in the sides running the full 500mm and the
   ends 182mm wide. Not chosen: it leaves a 9mm sliver of each side's end grain
   showing outside, where the chosen one covers the end grain; and the chosen
   one's sides are plain rectangles, cut square, the rebate being the only cut
   at each corner (in the end's inner half).
3. Finger (box) joints: refused by the kit for this tote (bad-joinery: the ends are
   taller than the sides, and a finger joint needs both boards to end level along
   the corner); also needs a table saw and a jig, which the user does not have.
4. Butt corners with nails: rejected, end grain does not glue and the corners carry
   the contents' weight when the tote is lifted by the handle.
5. A solid pine bottom: rejected, a 476 x 176mm solid panel moves about 3.5mm across
   its grain and would bend across it; plywood (the skill's own box bottom) does not.
6. A pine dowel handle: rejected, at a 464mm span the bending stress in a 32mm dowel
   at 3 times 10kg is 10.6MPa, about a quarter of pine's rupture (about 40MPa,
   typical) with no margin for a knot, against about a tenth of its rupture for beech
   (about 100MPa, typical): a beech dowel is the usual handle (the
   `check()`s below).

The load path: the tools rest on the plywood bottom (`contents`, "down"), which
floats unglued in a groove in all four walls; the walls hang from the ends by the
rebates, glue and screws; each end holds the handle in a stopped glued hole; the hand
lifts the handle (`grip`, "up"). Set down, the tote stands on the walls' bottom
edges (`foot`, "up"). Grain: the ends' grain runs up, the sides' along the length.

The ends: 200mm wide up to a 130mm shoulder, then tapered in to 100mm at the top,
255mm tall; the handle's hole is drilled from the inside face, 210mm up, 12mm deep
(two thirds of the 18mm), the dowel glued in; the screws' clearance holes are in the
outer half, over the pilot holes in the sides' end grain.

Where this design departs from a skill's convention, and why:
- the bottom is plywood and the handle beech, not pine (the user said pine for the
  carrier: every board a user sees is pine; a plywood bottom is the convention for
  a box bottom, and a pine dowel is too weak at this span);
- the bottom's groove is 9.4mm wide in an 18mm wall (half the wall, the groove 6.2mm
  deep, a third), leaving 4.3mm lips: checked below, and why the walls are 18mm;
- the handle's hole is stopped at two thirds of the end, not through, so no end grain
  of the dowel shows; the glue and the 12mm bearing hold it.
"""
from itertools import combinations

from aicad import (
    Assembly, Bolt, Box, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, fit, gap, mm,
    no_interference,
)
from aicad.kits import wood

T = 18 * mm  # the pine boards of the ends and the sides
BOTTOM_T = 9 * mm  # the plywood bottom
LENGTH = 500 * mm  # outside, along the handle (given)
WIDTH = 200 * mm  # outside, across (assumed)
SIDE_H = 120 * mm  # the sides' height (assumed)
END_H = 255 * mm  # the ends' height
SHOULDER = 130 * mm  # where the ends start to taper, above the sides' top
TOP_W = 100 * mm  # the ends' width at their top
HANDLE_D = 32 * mm  # the dowel
HANDLE_Z = 210 * mm  # the dowel's axis above the floor
HOLE_DEPTH = 12 * mm  # the handle's stopped hole, two thirds of the end
RAISED = 10 * mm  # the groove's lower edge above the walls' bottom edge
GROOVE_CLEARANCE = 0.2 * mm  # the bottom's clearance in each groove, on each face and at its floor (plywood: no movement)
FLOATS = "the bottom floats in a groove, unglued"
SCREW = Bolt(name="WOOD4", d=4 * mm, head_d=8 * mm, head_h=3 * mm, nut_af=7 * mm, nut_h=3 * mm,
             clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 5 * mm})
SCREW_LENGTH = 40 * mm
SCREW_ZS = (30 * mm, 90 * mm)  # two screws a corner up the side's 120mm, 4 a corner with the two rows' mates
LOAD = 10 * 9.81 * 3  # N: the 10kg given, times 3 for knocks (assumed)
BEECH_RUPTURE = 100  # MPa, bending, typical for beech; a quarter of it is the working stress
PLY_RUPTURE = 30  # MPa, bending, typical for 9mm plywood; a quarter of it is the working stress
PILOT = 0.75 * SCREW.d  # the pilot hole in the side's end grain: three quarters of the shank (typical)


class End(Part):
    process = "none"
    material = "pine"
    width: Length = WIDTH
    height: Length = END_H
    shoulder: Length = SHOULDER
    top_width: Length = TOP_W
    screwed = True  # the corners are screwed (False for the finger-joint option)

    def build(self):
        w, tw = self.width / 2, self.top_width / 2
        self.frame = Datum.frame(normal="+x")  # u is +y, v is +z: the profile is drawn in y, z
        outline = (Sketch.path(start=(-w, 0 * mm)).line_to((w, 0 * mm), key="bottom")
                   .line_to((w, self.shoulder), key="right").line_to((tw, self.height), key="slope_r")
                   .line_to((-tw, self.height), key="top").line_to((-w, self.shoulder), key="slope_l")
                   .close(key="left"))
        self.board = Extrude(outline.on(self.frame), T)  # x from 0 (outside) to T (inside)
        # the handle's stopped hole, from the inside face, 0.15mm over the dowel (glue room)
        self.hole = Holes(fit(HANDLE_D, "close"), depth=HOLE_DEPTH,
                          at=[(0 * mm, HANDLE_Z)]).through(self.board.end)
        if self.screwed:
            # the screws' clearance holes through the outer half, into the sides' end grain
            self.screws = Holes(clearance(SCREW), at=[(sgn * (self.width / 2 - T / 2), z)
                                                       for sgn in (-1, 1) for z in SCREW_ZS]).through(self.board.start)
            self.port("fixings", self.screws, hardware=SCREW)  # the corner screws: bought-in, 4 x 40mm
        self.port("seat", self.hole.wall)  # the handle's hole wall: the dowel's clearance is a gap() to it
        self.port("outside", self.board.start)  # the end's outer face: the tote's length is measured between them
        self.port("foot", self.board.side["bottom"], load="up")  # the end's bottom edge on the floor


class Side(Part):
    process = "none"
    material = "pine"
    length: Length = LENGTH - T  # between the ends' outer halves, into the rebates
    height: Length = SIDE_H
    screwed = True

    def build(self):
        self.board = Box(self.length, T, self.height)
        if self.screwed:
            # pilot holes in the end grain at each end, in line with the end's clearance holes
            for name, face in (("pilot_a", self.board.left), ("pilot_b", self.board.right)):
                setattr(self, name, Holes(PILOT, depth=SCREW_LENGTH - T / 2,
                                          at=[(0 * mm, z - self.height / 2) for z in SCREW_ZS]).through(face))
            # each end's outer half holds the side up by its end grain, along the face (the contents' weight hangs
            # from the ends when the tote is lifted by the handle)
            self.port("hang_a", self.board.left, load="up")
            self.port("hang_b", self.board.right, load="up")
        self.port("rim", self.board.top)
        self.port("foot", self.board.bottom, load="up")  # the sides' bottom edges on the floor


class Bottom(Part):
    process = "none"
    material = "plywood"
    length: Length = LENGTH - 2 * T + 2 * wood.groove_depth(T)  # inside length plus two groove depths
    width: Length = WIDTH - 2 * T + 2 * wood.groove_depth(T)

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)
        self.port("contents", self.board.top, load="down")  # the tools lie on it
        self.port("edge_a", self.board.right)  # the +x edge, in its end's groove
        self.port("edge_b", self.board.left)  # the -x edge
        self.port("edge_front", self.board.front)  # the -y edge, in its side's groove
        self.port("edge_back", self.board.back)  # the +y edge


class Handle(Part):
    process = "none"
    material = "beech"
    length: Length = LENGTH - 2 * T + 2 * HOLE_DEPTH  # between the ends, plus into each stopped hole

    def build(self):
        self.axis = Datum.frame(normal="+x")  # the dowel runs along +x from its origin
        self.rod = Extrude(Sketch.circle(HANDLE_D / 2).on(self.axis), self.length)
        self.port("grip", self.rod.side, load="up")  # the hand lifts it


class ToolTote(Assembly):
    END = End  # the options change the corner: a subclass swaps these and corners()
    SIDE = Side

    def build(self):
        half = LENGTH / 2
        self.end_a = self.END().at(-half, 0 * mm, 0 * mm)
        self.end_b = self.END().at(half, 0 * mm, 0 * mm, turn=180 * deg)
        self.side_a = self.SIDE().at(0 * mm, -(WIDTH / 2 - T / 2), 0 * mm)
        self.side_b = self.SIDE().at(0 * mm, WIDTH / 2 - T / 2, 0 * mm)
        self.bottom = Bottom().at(0 * mm, 0 * mm, RAISED)
        handle = Handle()
        self.handle = handle.at(-handle.length / 2, 0 * mm, HANDLE_Z)
        self.corners()
        for wall in ("end_a", "end_b", "side_a", "side_b"):
            setattr(self, f"groove_{wall}", wood.groove(getattr(self, wall), self.bottom, clearance=GROOVE_CLEARANCE, reason=FLOATS))
        # the groove floors, where the bottom's edges stop: for the gap() checks that the bottom slides in
        self.port("floor_end_a", self.groove_end_a_end_a.faces)
        self.port("floor_end_b", self.groove_end_b_end_b.faces)
        self.port("floor_side_a", self.groove_side_a_side_a.faces)
        self.port("floor_side_b", self.groove_side_b_side_b.faces)

    def corners(self):
        """Rebates in the ends' inner halves: the sides run into them, the ends' outer halves cover the end grain."""
        for end in ("end_a", "end_b"):
            for side in ("side_a", "side_b"):
                setattr(self, f"rebate_{end[-1]}{side[-1]}", wood.rebate(
                    getattr(self, end), getattr(self, side), reason="a saw-and-chisel corner, glued and screwed"))

    def checks(self):
        parts = [self.end_a, self.end_b, self.side_a, self.side_b, self.bottom, self.handle]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        yield gap(self.end_a.outside, self.end_b.outside, at_least=499.9 * mm, at_most=500.1 * mm)  # 500mm long (given)
        # the handle along the middle: the same distance to each side wall's top edge (82mm across and 90mm down, so
        # 105.8mm to the dowel's surface)
        for side in (self.side_a, self.side_b):
            yield gap(self.handle.grip, side.rim, at_least=105.5 * mm, at_most=106 * mm)
        for end in (self.end_a, self.end_b):  # the dowel glued in a close hole: 0.075mm all round (fit "close" 0.15mm)
            yield gap(self.handle.grip, end.seat, at_least=0.05 * mm, at_most=0.15 * mm)
        yield check("handle: 70mm or more of clear height between the dowel and the sides' rim, for fingers (typical)",
                    HANDLE_Z - HANDLE_D / 2 - SIDE_H >= 70 * mm)
        # the bottom drops into its grooves: 0.2mm clear of each groove's floor at its four edges (plywood, so it
        # does not move; a solid panel would stop 1mm short each side)
        for edge, floor in (("edge_a", "floor_end_b"), ("edge_b", "floor_end_a"),
                            ("edge_front", "floor_side_a"), ("edge_back", "floor_side_b")):
            yield gap(getattr(self.bottom, edge), getattr(self, floor), at_least=0.1 * mm, at_most=0.3 * mm)  # GROOVE_CLEARANCE is 0.2mm
        span = (LENGTH - 2 * T) / mm  # the handle's free span between the ends, mm
        d = HANDLE_D / mm
        stress = LOAD * span / 4 / (3.14159265 * d ** 3 / 32)  # a simply supported dowel, load at midspan, N/mm2
        yield check(f"handle: bending stress at 3x10kg ({stress:.1f}MPa) is under a quarter of beech's rupture "
                    f"({BEECH_RUPTURE}MPa, typical)", stress <= BEECH_RUPTURE / 4)
        bearing = LOAD / 2 / (d * HOLE_DEPTH / mm)  # each stopped hole carries half, over its projected area, N/mm2
        yield check(f"handle: bearing on each hole ({bearing:.2f}MPa) is under 2MPa (pine across the grain, typical)",
                    bearing <= 2)
        yield check("handle: 24mm or more of end above the hole against break-out (3/4 of the dowel, typical)",
                    (END_H - HANDLE_Z - HANDLE_D / 2) >= 0.75 * HANDLE_D)
        yield check("handle: the stopped hole is 2/3 of the end's thickness (typical), not through",
                    abs(HOLE_DEPTH - 2 * T / 3) < 0.01 * mm)
        inside_w = (WIDTH - 2 * T) / mm
        ply = LOAD * inside_w / 8 / ((LENGTH - 2 * T) / mm * (BOTTOM_T / mm) ** 2 / 6)  # as a beam across the width, N/mm2
        yield check(f"bottom: plywood bending stress at 3x10kg ({ply:.2f}MPa) is under a quarter of its rupture "
                    f"({PLY_RUPTURE}MPa, typical)", ply <= PLY_RUPTURE / 4)
        lip = (T - BOTTOM_T - 2 * GROOVE_CLEARANCE) / 2
        yield check("groove: each lip beside the 9.4mm groove is at least 4mm (about a quarter of the wall, typical)",
                    lip >= 4 * mm)
        yield check("groove: the lower edge is 4mm or more above the walls' bottom edge (typical)", RAISED >= 4 * mm)
        yield check("corner screws: the screw reaches 2/3 of its length into the side's end grain (typical)",
                    (SCREW_LENGTH - T / 2) >= 2 * SCREW_LENGTH / 3)
        yield check("corner screws: 4 diameters or more from the side's top and bottom edge (typical)",
                    min(min(SCREW_ZS), SIDE_H - max(SCREW_ZS)) >= 4 * SCREW.d)
        yield check("corner screws: a pilot hole of 3/4 of the shank, not the clearance size, in the end grain",
                    abs(PILOT - 0.75 * SCREW.d) < 0.01 * mm)


__main_part__ = ToolTote
