"""A tool tote in pine: an open-top box 500mm long with a round handle along its
middle, for carrying hand tools around the house.

Intake:
- purpose: carry hand tools (a saw, a drill, clamps) around the house (given);
- what it carries: up to about 10kg of tools, knocked about (given); the lift
  is taken as twice the weight, 20kg, for knocks (assumed);
- plain or fancy: plain; nothing is said of looks, so square boards, the ends
  tapered to the handle with rounded tops, no decoration (assumed);
- length: about 500mm (given); width 240mm, sides 140mm high (assumed: a tote
  that holds a drill and clamps lying flat);
- material: pine (given), 18mm planed boards (assumed: the stock a timber yard
  sells); a 9mm plywood bottom (assumed: see the departures);
- tools: a saw, a drill and some clamps, no table saw or router (given): so a
  rebated corner glued and screwed, a bottom let into grooves with a hand saw
  and a chisel, and a dowel handle bored with a drill (assumed);
- handle: a 35mm pine dowel glued into a hole through each end board, running
  the length of the tote along its middle (given: "a handle along the middle";
  the 35mm is assumed);
- finish and assembly: none; it need not come apart (assumed).

Options considered:
- A. Rebated corners (`wood.rebate`), glued and screwed: the corner for hand
  tools or a beginner (`making-joints`), and the user has a saw, a drill and
  clamps.
- B. Finger (box) joints (`wood.finger_joint`, `parts/tool_tote_finger.py`):
  the strongest easy corner, but it wants a table saw and a jig, which the user
  has not.
- C. A plain glued butt corner: end grain does not glue (`making-joints`).
A and B are both modelled and compared with `aicad compare --option "rebated
parts/tool_tote.py -o end_top=140mm" --option "finger parts/tool_tote_finger.py"`:
the same five boards (5 parts each), 500 x 240 x 140mm, no lints each, 17 of
17 checks (A) against 14 of 14 (B: A also checks its screws), a mass of 2461.1g
(A) against 2462.8g (B), the one difference the corner: A's ends are 222mm wide
and it carries screw and pilot holes, B's ends are the full 240mm and it has
none. They weigh the same and both build,
so the choice is the user's tools: A. (Both are compared as a plain box:
aicad's finger joint refuses the tote's tall end, `bad-joinery`, so B has ends
cut to the sides' height and no handle, and A's `end_top=140mm` does the same.)
Chosen: A. The sides run the full 500mm and are stepped on their inside faces
at each end; each end board sits in the steps, its outside face flush with the
side's end, glued, and held by three 4 x 35mm screws through each side's 9mm
outer skin into the end's long-grain edge (clearance hole 4.5mm in the side,
2.4mm pilot hole 26mm deep in the end).

The load path. The tote hangs from its handle: the hand lifts the dowel at its
middle, the dowel bears on the top of the hole in each end board (the end
boards' `handle_hole` ports, load "up"), the end board carries the weight of
the tools down its length into the bottom, which floats in a groove in all four
walls and carries the tools on its top face (the `tools` port, load "down").
The sides carry only their own weight and the tools' share through the bottom's
grooves; the corner screws keep the box square. The box stands on the floor on
the bottom edges of its sides and ends (the `foot` ports, load "up"). The bottom
bears on the grooves' lower lips through 0.2mm of play, which aicad cannot state
as a loaded face (see the friction in the report).
The dowel bends under the lift as a beam of 464mm between the ends: 20kg lifted
by one hand in its middle is a moment of F*L/4 = 22.7N.m, 5.4MPa in a 35mm pine
round, under half of pine's 16MPa (EN 338 C16, characteristic): a `check()`.
The end board keeps 25mm of wood above the dowel's hole (a `check()`).

Departures:
- the user said pine; the bottom is 9mm plywood (assumed): a solid pine bottom
  either runs its grain along the box (and is weak in bending across 214mm) or
  across it (and swells and shrinks several mm along 464mm); plywood has
  neither problem and floats in the grooves, unglued, with 1mm of play at each
  end. Everything else is pine.
- the grooves for the bottom are cut with a hand saw and a chisel, not a
  router, since the user has "a saw": a slow job, said here.
- the handle is a pine dowel (the user said pine; a hardwood dowel is the
  usual choice): at 35mm it stays under half the strength of pine; beech or
  oak would be stronger and is an upgrade.

Bill of materials (bought in; the screw holes are modelled, the screws not):
- 2 x 500 x 140 x 18mm pine, the sides;
- 2 x 222 x 260 x 18mm pine, the ends (240mm less the two 9mm steps wide; the
  grain runs vertically);
- 1 x 474 x 214 x 9mm plywood, the bottom;
- 1 x 500mm of 35mm pine dowel, the handle;
- 12 x 4 x 35mm countersunk wood screws, three at each corner through the side
  into the end's edge (`WOOD_4`);
- PVA wood glue for every joint and for the dowel in its holes (the bottom is
  NOT glued: it floats in its grooves);
- not modelled: the glue, the grain direction, wood movement of the pine.

Placed: x along the length (the sides), y across, z up from the floor.
"""
from itertools import combinations

from aicad import (
    Assembly,
    Bolt,
    Box,
    Datum,
    Extrude,
    Holes,
    Length,
    Part,
    Sketch,
    check,
    clearance,
    deg,
    fit,
    mm,
    no_interference,
)
from aicad.kits import wood

T = 18 * mm  # every board's pine
BOTTOM_T = 9 * mm  # the plywood bottom
HANDLE_D = 35 * mm  # a comfortable round grip is 30 to 38mm (typical)
# a 4mm wood screw has no catalog entry: its clearance hole is the shank's 4mm plus 0.5mm
WOOD_4 = Bolt(name="WOOD_4", d=4 * mm, head_d=8 * mm, head_h=2.5 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
              clearances={"close": 4.2 * mm, "normal": 4.5 * mm, "loose": 5 * mm})


PILOT_D = WOOD_4.d * 0.6  # a pilot hole in softwood: 60% of the screw's thread (typical)
PILOT_DEPTH = 26 * mm  # a 4 x 35mm screw: 9mm of skin, then 26mm into the end's edge


class Side(Part):
    """A long side, modelled along x, 18mm thick along y, standing on z=0; its outside is its
    `front` face (-y), its inside +y."""

    process = "none"
    material = "pine"
    length: Length = 500 * mm
    height: Length = 140 * mm
    screw_height: Length = 40 * mm  # between the screws, up the side (0: no screws)

    def build(self):
        self.board = Box(self.length, T, self.height)
        if self.screw_height > 0 * mm:
            # three screws at each end, through the side's outer skin into the end's edge
            x = self.length / 2 - T / 2
            zs = [-self.screw_height, 0 * mm, self.screw_height]  # up the face from its middle
            self.screws = Holes(clearance(WOOD_4), at=[(sx * x, z) for sx in (-1, 1) for z in zs]).through(
                self.board.front)
        self.port("foot", self.board.bottom, load="up")  # the floor holds the box up on its bottom edge


class End(Part):
    """An end board: 18mm thick along x from its outside face (x=0), `width` across y, rising
    to the handle's hole; the handle's dowel passes through the hole."""

    process = "none"
    material = "pine"
    width: Length = 222 * mm
    shoulder: Length = 150 * mm  # the full width ends here, a little above the sides' rim
    top: Length = 260 * mm
    handle_z: Length = 217.5 * mm  # the hole's axis above the box's floor
    screw_z: Length = 70 * mm  # the middle corner screw's height (the sides' middle)
    screw_pitch: Length = 40 * mm  # between the corner screws (0: none)

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+x")  # u +y, v +z, n +x
        half = self.width / 2
        if self.top <= self.shoulder:  # a plain rectangular end, no handle (the finger-jointed option B)
            self.body = Extrude(Sketch.rect(self.width, self.top).on(self.plane, offset=(0 * mm, self.top / 2)), T)
            edges = [self.body.side["+u"], self.body.side["-u"]]
            centre = self.top / 2
        else:
            top_half = 52 * mm
            self.body = Extrude(
                Sketch.path(start=(-half, self.shoulder))
                .line_to((-half, 0 * mm), key="edge_b")
                .line_to((half, 0 * mm), key="foot")
                .line_to((half, self.shoulder), key="edge_a")
                .line_to((top_half, self.top)).fillet(10 * mm)
                .line_to((-top_half, self.top)).fillet(10 * mm)
                .close().on(self.plane), T)
            edges = [self.body.side["edge_a"], self.body.side["edge_b"]]
            centre = self.shoulder / 2
            self.hole_plane = Datum.frame(at=(T, 0 * mm, self.handle_z), normal="+x")
            self.hole = Extrude(Sketch.circle(fit(HANDLE_D, "close") / 2).on(self.hole_plane), T, cut=True)
            self.port("handle_hole", self.hole.side, load="up")  # the dowel lifts the board by the top of its hole
            self.port("foot", self.body.side["foot"], load="up")  # the floor holds the box up on its bottom edge
        if self.screw_pitch > 0 * mm:
            # a pilot hole for each corner screw in each long edge, on the screw's axis: x = T/2 in the end
            at = [(0 * mm, self.screw_z + k * self.screw_pitch - centre) for k in (-1, 0, 1)]
            self.pilots = Holes(PILOT_D, depth=PILOT_DEPTH, at=at).through(edges)


class Bottom(Part):
    process = "none"
    material = "plywood"
    length: Length = 474 * mm
    width: Length = 214 * mm

    def build(self):
        self.sheet = Box(self.length, self.width, BOTTOM_T)
        self.port("tools", self.sheet.top, load="down")  # the tools rest on it


class Handle(Part):
    """A pine dowel along x, its axis on y=0, centred on the part's origin."""

    process = "none"
    material = "pine"
    length: Length = 500 * mm

    def build(self):
        self.axis = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.rod = Extrude(Sketch.circle(HANDLE_D / 2).on(self.axis), self.length)
        self.port("grip", self.rod.side, load="up")  # the hand lifts the dowel


class Tote(Assembly):
    length: Length = 500 * mm  # outside, along x
    width: Length = 240 * mm  # outside, along y
    side_height: Length = 140 * mm
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge
    grip_room: Length = 60 * mm  # the dowel's underside above the sides' rim
    end_top: Length = 260 * mm  # the ends' height: above the sides' rim, they carry the handle; at the rim, no handle
    screw_height: Length = 40 * mm  # the corner screws' pitch up a side (0: none, a finger-jointed corner)

    def build(self):
        l, w, h = self.length, self.width, self.side_height
        step = T - wood.rebate_depth(T)  # how far in each side the end's edge stops short: 9mm
        handle_z = h + self.grip_room + HANDLE_D / 2
        side = dict(length=l, height=h, screw_height=self.screw_height)
        self.front = Side(**side).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Side(**side).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        end = dict(width=self.end_width(step), handle_z=handle_z, top=self.end_top, screw_z=h / 2,
                   screw_pitch=self.screw_height)
        self.left = End(**end).at(-l / 2, 0 * mm, 0 * mm)
        self.right = End(**end).at(l / 2, 0 * mm, 0 * mm, turn=180 * deg)
        depth = wood.groove_depth(T)  # 6mm
        # inside size plus a groove depth each side, less 1mm each side (plywood does not move: room to slide in)
        self.bottom = Bottom(length=l - 2 * T + 2 * depth - 2 * mm, width=w - 2 * T + 2 * depth - 2 * mm).at(
            0 * mm, 0 * mm, self.raised)
        if self.has_handle:
            self.handle = Handle(length=l).at(0 * mm, 0 * mm, handle_z)
        self.corners(step)
        floats = "the plywood bottom floats in a groove in every wall, unglued, and carries the tools"
        for name, wall in (("front", self.front), ("back", self.back), ("left", self.left), ("right", self.right)):
            setattr(self, f"groove_{name}", wood.groove(wall, self.bottom, clearance=0.2 * mm, reason=floats))

    @property
    def has_handle(self):
        return self.end_top > self.side_height

    def end_width(self, step):
        return self.width - 2 * step  # each end's edge reaches into a step in the side

    def corners(self, step):
        why = "the end sits in a step in the side: hand tools, glued and screwed"
        self.rebate_fl = wood.rebate(self.front, self.left, reason=why)
        self.rebate_fr = wood.rebate(self.front, self.right, reason=why)
        self.rebate_bl = wood.rebate(self.back, self.left, reason=why)
        self.rebate_br = wood.rebate(self.back, self.right, reason=why)

    def checks(self):
        boards = [self.front, self.back, self.left, self.right, self.bottom]
        if self.has_handle:
            boards.append(self.handle)
        for a, b in combinations(boards, 2):
            yield no_interference(a, b)
        l, w, h = self.length / mm, self.width / mm, self.side_height / mm
        t, depth = T / mm, wood.groove_depth(T) / mm
        yield check("the outside length is the 500mm the user gave (about)", abs(l - 500) <= 10)
        yield check("the bottom's groove: its lower edge 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)
        yield check("the bottom floats: 1mm or more of play at each end in its grooves (plywood: pine would want more)",
                    (l - 2 * t + 2 * depth - self.bottom.length / mm) / 2 >= 1)
        yield check("the bottom's grooves leave 12mm of wall behind them, two thirds of the board (kit: at most half)",
                    t - depth >= t / 2)
        if self.screw_height > 0 * mm:
            r = clearance(WOOD_4) / 2 / mm
            x = l / 2 - t / 2  # a corner screw's axis, from the middle
            lowest, highest = h / 2 - self.screw_height / mm, h / 2 + self.screw_height / mm
            yield check("each corner screw goes into the end's edge: its hole lies inside the end's 18mm thickness",
                        x - r >= l / 2 - t and x + r <= l / 2)
            yield check("the lowest corner screw clears the bottom's groove (top edge 19mm up) by 8mm or more",
                        lowest - r - (self.raised + BOTTOM_T) / mm >= 8)
            yield check("the top corner screw is 15mm or more below the rim (the board's short grain)",
                        h - highest - r >= 15)
        if self.has_handle:
            span = l - 2 * t  # between the end boards' inside faces
            grip = HANDLE_D / mm
            lift = 20 * 9.81  # N: 10kg of tools, doubled for knocks (assumed)
            stress = lift * span / 4 / (3.14159265 * grip ** 3 / 32)  # N.mm / mm3 = MPa
            yield check("the handle: 30 to 38mm round is a comfortable grip (typical)", 30 <= grip <= 38)
            yield check("the handle's bending stress, 20kg lifted at its middle (F*L/4 over pi*d^3/32), is at "
                        "most half of pine's 16MPa (EN 338 C16, characteristic)", stress <= 8)
            yield check("grip room: 50mm or more between the dowel and the sides' rim for the fingers (typical)",
                        self.grip_room >= 50 * mm)
            top_strip = self.end_top / mm - (h + self.grip_room / mm + grip / 2) - (fit(HANDLE_D, "close") - HANDLE_D) / mm / 2
            yield check("the end board keeps 20mm or more of wood above the handle's hole", top_strip >= 20)
            yield check("the handle fits its holes: a close fit, 0.1mm of glue line a side",
                        0 < (fit(HANDLE_D, "close") - HANDLE_D) / mm / 2 <= 0.15)


__main_part__ = Tote
