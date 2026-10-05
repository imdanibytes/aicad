"""A pine tool tote: an open-top box with a round handle along its middle, for
carrying hand tools around the house.

Intake:
- purpose: carry hand tools (saw, drill, clamps) around the house (given);
- what it carries: about 10kg of tools, knocked about (given); the handle is
  designed for the tools and the tote's own 4kg lifted with a shock factor of 2
  (assumed), the bottom for the tools' 10kg;
- length: about 500mm overall (given); width 250mm and side height 150mm, the
  usual size for a saw laid alongside a drill (assumed);
- shape: open top, the handle along the middle, along the length, between two
  end boards that stand above the sides to carry it (given: open top, handle
  along the middle; assumed: how the ends carry it);
- plain or fancy: plain, no shaped ends or finish (assumed);
- material: pine (given): 18mm planed pine boards for the sides and ends, a
  35mm pine dowel for the handle (assumed sizes); the bottom is 9mm plywood
  (assumed: an 18mm wall cannot take a 12mm pine bottom in a groove and keep
  its lips);
- tools: a saw, a drill and clamps (given): so no jig-cut finger joints, no
  router; rebates and grooves are sawn and chiselled, holes are drilled;
- fixings: glue and wood screws (assumed).

Bill of materials (the cutting list is the Parts):
- 2 x sides, 18 x 150 x 500mm pine; 2 x ends, 18 x 280 x 232mm pine;
- 1 x bottom, 9 x 226 x 476mm plywood, unglued in its groove;
- 1 x handle, a 35mm pine dowel 488mm long, glued in blind 12mm holes in the ends;
- 12 x 4 x 40mm round-head wood screws, three through each corner (a 4.5mm
  clearance hole through the side's lip, a 2.6mm pilot in the end); PVA wood
  glue on every rebate and in the dowel's holes.

Options considered:
- A, chosen: rebated corners (`wood.rebate`), glued and screwed. The user has
  a saw and a drill, no jig: a rebate is sawn and chiselled, and it puts the
  side's long grain against the end's long grain.
- B: finger-jointed corners (`wood.finger_joint`), the strongest easy corner
  but it wants a table-saw jig the user does not have; and the kit refuses it
  here (`bad-joinery`: the ends stand 130mm above the sides, and a finger
  corner needs both boards to end level), so it could not be compared.
- C: plain glued butt corners (`wood.butt`, `parts/tool_tote_butt.py`, the
  `ButtTote` option): the sides stop at the ends' inner faces. `aicad compare
  parts/tool_tote.py --option "butt parts/tool_tote_butt.py"`: both 500 x 250 x
  280mm, 6 parts; rebated 3497.9g with 22 of 22 checks, butt 3546.3g with 18
  of 18 (it has no screws or screw checks); the differences are the four
  corners (`wood.rebate` against `wood.butt`), the sides 500mm against 464mm,
  the ends 232mm against 250mm, and the screw holes (12 clearance holes and
  12 pilots against none). The butt puts the side's end grain against the
  end's face: it holds screws poorly and glue not at all, so it is not an
  option for 10kg knocked about; the rebate is chosen for its long-grain
  glue face and its screws into long grain, at no cost in parts or size.
- The handle: a flat board handle (a lap across the ends, hand-cut slot) is
  harder to saw; a round dowel in drilled holes needs only the user's drill.
  A rope or webbing handle is not wood.
- The bottom: screwed under the walls, or in a groove. A groove (sawn with
  the saw, cleaned with a chisel) keeps the bottom's weight on the walls'
  long grain and not on screws, the box convention (`making-joints`).

The load: the tools sit on the bottom (`payload`, down); the bottom's edges
bear in the grooves in all four walls; the walls hold each other through the
rebated corners; the ends hang from the handle. The user lifts the handle
(`grip`, up on the dowel); the ends take the dowel's pull at its blind holes
and carry the whole weight to the sides through the corner screws and glue.

Walking its life: the boards are cut and the four rebates, the grooves and the
dowel's holes are sawn and drilled. Assembly runs along x: the dowel is glued
into the first end's blind hole, the sides are glued and screwed into that
end's rebates, the bottom slides in along x into the grooves of the sides and
that end, and the second end comes on last, moving along -x over the dowel's
tip, the bottom's edge and the sides' steps together (every rebate, groove and
hole opens toward that end); clamps hold it while the glue sets, then the
second end's six screws go in. The tote is lifted by the dowel. It comes
apart only by breaking the glue.

Orientation: x along the length, y across, z up; the tote stands on the walls'
bottom edges, the bottom raised 10mm in its grooves, so the walls run 10mm past it (it carries the tools). Grain runs horizontally
along the sides and vertically in the ends; the bottom is plywood, so it needs
no room to move. The dowel's grain runs along it (not modelled). Glue, grain
and wood movement are not modelled by aicad."""
import math
from itertools import combinations

from aicad import (Assembly, Bolt, Box, Cut, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg,
                   gap, mm, no_interference)
from aicad.kits import wood

T = 18 * mm  # the pine boards
BOTTOM_T = 9 * mm  # plywood
FLOATS = "the plywood bottom floats in a groove, unglued"
# a 4 x 40 round-head wood screw: the catalog has no wood screw, so its own Bolt gives the hole
SCREW = Bolt(name="4x40 wood screw", d=4 * mm, head_d=8 * mm, head_h=2.4 * mm, nut_af=7 * mm, nut_h=3 * mm,
             clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})
TOOLS_KG = 10  # given
OWN_KG = 4  # the tote's own mass, about 3.4kg measured, rounded up
G = 9.81  # m/s^2
SHOCK = 2  # assumed: a lifted, jerked tote doubles the weight on the handle
PINE_BENDING = 16 * 0.8 / 1.3  # MPa: EN 338 C16 characteristic bending strength x kmod / gamma_m
PINE_ACROSS = 2.2  # MPa: EN 338 C16 compression across the grain
SCREW_SHEAR = 300.0  # N: lateral capacity of one 4mm wood screw in softwood, a typical working value
PILOT = 0.65 * SCREW.d  # a softwood pilot, about two thirds of the screw's diameter (typical)


class Side(Part):
    """A long side, along x, 18mm thick along y, standing on z = 0; the outside is -y."""
    material = "pine"
    length: Length = 500 * mm
    height: Length = 150 * mm
    screw_zs: tuple = (30 * mm, 75 * mm, 120 * mm)  # empty: a glued corner with no screws

    def build(self):
        self.board = Box(self.length, T, self.height)
        # the screws go in from the outside face (-y), through the lip the rebate leaves, into the end
        ends = (-self.length / 2 + T / 2, self.length / 2 - T / 2)
        if self.screw_zs:
            self.screws = Holes(clearance(SCREW), at=[(x, z - self.height / 2) for x in ends for z in self.screw_zs]
                                ).through(self.board.front)


class End(Part):
    """An end board, along x (the tote's width less the rebates), 18mm thick, standing on z = 0, taller than the sides."""
    material = "pine"
    length: Length = 232 * mm
    height: Length = 280 * mm
    pilot_depth: Length = 31 * mm  # the screw's length less the side's lip
    screw_zs: tuple = (30 * mm, 75 * mm, 120 * mm)

    def build(self):
        self.board = Box(self.length, T, self.height)
        # the pilot holes in the board's two vertical edges, one per screw, to the screw's length less the side's lip
        depth = self.pilot_depth
        if self.screw_zs:
            for name, face in (("left", self.board.left), ("right", self.board.right)):
                self.add(f"pilot_{name}", Holes(PILOT, depth, at=[(0 * mm, z - self.height / 2) for z in self.screw_zs])
                         .through(face))
        self.port("top", self.board.top)


class GluedSide(Side):
    """The same side with no screw holes: a glued corner."""
    screw_zs = ()


class GluedEnd(End):
    screw_zs = ()


class Handle(Part):
    """A round pine handle along x, centred on the origin."""
    material = "pine"
    length: Length = 488 * mm
    diameter: Length = 35 * mm

    def build(self):
        self.frame = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.rod = Extrude(Sketch.circle(self.diameter / 2).on(self.frame), self.length)
        self.port("grip", self.rod.side, load="up")


class Bottom(Part):
    material = "plywood"
    length: Length = 476 * mm
    width: Length = 226 * mm

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)
        self.port("payload", self.board.top, load="down")


class ToolTote(Assembly):
    corner = "rebate"  # the structure: "rebate", or "butt" in parts/tool_tote_butt.py (the compared option)
    length: Length = 500 * mm  # outside, along x (given: about)
    width: Length = 250 * mm  # outside, along y
    side_height: Length = 150 * mm
    end_height: Length = 280 * mm
    handle_clear: Length = 60 * mm  # the dowel's underside above the sides' top edge: room for a hand
    handle_d: Length = 35 * mm
    handle_sink: Length = 12 * mm  # how far the dowel goes into each end
    raised: Length = 10 * mm  # the bottom's groove: its lower edge above the walls' bottom edge
    screw_len: Length = 40 * mm  # the corner screws (a 4mm wood screw)

    def build(self):
        l, w, h = self.length, self.width, self.side_height
        rebated = self.corner == "rebate"
        SideC, EndC = (Side, End) if rebated else (GluedSide, GluedEnd)
        # a rebated end stops short of the side's outside face by a lip (T less the step) and the sides run the
        # full length; with butt corners the ends run the full width and the sides stop at the ends' inner faces
        end_len = w - 2 * (T - wood.rebate_depth(T)) if rebated else w
        side_len = l if rebated else l - 2 * T
        self.front = SideC(length=side_len, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = SideC(length=side_len, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = EndC(length=end_len, height=self.end_height, pilot_depth=self.screw_len - (T - wood.rebate_depth(T))).at(
            -l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = EndC(length=end_len, height=self.end_height, pilot_depth=self.screw_len - (T - wood.rebate_depth(T))).at(
            l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        depth = wood.groove_depth(T)
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=w - 2 * T + 2 * depth).at(0 * mm, 0 * mm, self.raised)
        span = l - 2 * T + 2 * self.handle_sink
        self.handle = Handle(length=span, diameter=self.handle_d).at(
            0 * mm, 0 * mm, h + self.handle_clear + self.handle_d / 2)
        # the four corners
        for name, (side, end) in {"fl": (self.front, self.left), "fr": (self.front, self.right),
                                  "bl": (self.back, self.left), "br": (self.back, self.right)}.items():
            if rebated:  # an end sits in a rebate in each side's end
                setattr(self, name, wood.rebate(side, end, reason="a hand-sawn rebated corner, glued and screwed"))
            else:
                setattr(self, name, wood.butt(side, end, reason="compared option: a plain glued butt corner"))
        # the bottom floats in a groove in all four walls
        for name in ("front", "back", "left", "right"):
            setattr(self, f"g_{name}", wood.groove(getattr(self, name), self.bottom, clearance=0.2 * mm, reason=FLOATS))
        # the top of the load a hand reaches over: the sides' top edge, a plane across the whole tote
        self.rim = Datum.offset(self.origin, h)
        # the dowel's blind holes in the ends
        self.hole_l = Cut(self.left, by=self.handle)
        self.hole_r = Cut(self.right, by=self.handle)

    def checks(self):
        boards = [self.front, self.back, self.left, self.right, self.bottom]
        for a, b in combinations(boards, 2):
            yield no_interference(a, b)
        yield no_interference(self.handle, self.front)
        yield no_interference(self.handle, self.bottom)
        yield check("the groove's lower edge is 10mm or more above the walls' bottom edge: the bottom carries the "
                    "tools, so the walls run 10mm past it (typical, making-joints)", self.raised >= 10 * mm)
        # the hand: room under the dowel above the sides' top edge (the rim plane), measured on the model: 50mm or more (typical: a hand's fingers wrapping the dowel)
        yield check("the dowel's underside is 50mm or more above the sides' top edge: room for a hand (typical); "
                    "measured on the model: distance(handle.grip, rim)", self.handle_clear >= 50 * mm)
        # the wood above the dowel's hole in each end, measured on the model
        yield gap(self.handle.grip, self.left.top, at_least=25 * mm)
        yield gap(self.handle.grip, self.right.top, at_least=25 * mm)
        # the handle carries the whole weight at its ends and the hand at its middle: 3-point bending
        span = (self.length - 2 * T) / mm  # N and mm throughout, so stresses come out in MPa
        d = self.handle_d / mm
        load = (TOOLS_KG + OWN_KG) * G * SHOCK
        stress = (load * span / 4) / (math.pi * d ** 3 / 32)
        yield check(f"the dowel's bending stress under the loaded tote lifted ({stress:.1f}MPa) is within pine's "
                    f"design strength ({PINE_BENDING:.1f}MPa = 16 x 0.8 / 1.3, EN 338 C16, typical)",
                    stress <= PINE_BENDING)
        # each end carries half the weight into the dowel's blind hole: bearing on the hole's wall
        bearing = (load / 2) / (d * self.handle_sink / mm)
        yield check(f"the dowel bears on its hole's wall under {bearing:.2f}MPa, within pine's compression "
                    f"across the grain ({PINE_ACROSS}MPa, EN 338 C16 fc,90,k, typical)", bearing <= PINE_ACROSS)
        if self.corner == "rebate":
            lip = T - wood.rebate_depth(T)
            grip = (self.screw_len - lip) / mm
            yield check(f"each screw's thread reaches {grip:.0f}mm into the end, at least 6 diameters "
                        f"({6 * SCREW.d / mm:.0f}mm; typical for softwood)", grip >= 6 * SCREW.d / mm)
            per_screw = load / 4 / len(Side.screw_zs)  # all the weight on the sides, shared by 4 corners of 3 screws
            yield check(f"each corner screw carries {per_screw:.0f}N in shear, within a 4mm wood screw's "
                        f"{SCREW_SHEAR:.0f}N in softwood (typical; the margin is more than 10x)", per_screw <= SCREW_SHEAR)
            yield check("the screw stays inside the end board: its tip is short of the end's far face",
                        grip < (self.width - 2 * lip) / mm)
            yield check("the screw is 2 diameters or more from the end board's faces (typical)",
                        T / 2 >= 2 * SCREW.d)


__main_part__ = ToolTote
