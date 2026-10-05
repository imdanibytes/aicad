"""A machined aluminium VESA bracket that hangs a 24-inch monitor under a shelf.

Two milled 6061 parts and the bought-in screws: an 80 x 80 x 8mm angle screwed
up into the shelf's underside, and a 6mm plate that carries the monitor on its
100 x 100 VESA holes and bolts to the angle's leg. The plate is tall because a
monitor's VESA holes are near its middle, so the plate must drop from the shelf
to below the monitor's centre and the angle's flange must reach out over the
monitor's top edge, over the monitor's weight.

Intake:
- purpose: hang a 24-inch monitor under a shelf, instead of its stand (given);
- what it carries: the monitor, 4kg (given), and the bracket's own 1.1kg
  (measured); the design load counts 3 times the weight, a knock or a bump
  (assumed);
- how it is carried: VESA MIS-D 100, four M4 holes on a 100 x 100mm square
  (given: "100 by 100", "the usual VESA holes"; the M4 thread, the standard's
  size for 100mm, assumed), tapped 10mm deep in the monitor (assumed, typical);
- the shelf: 18mm plywood (given); 700mm wide and 250mm deep, and the bracket
  in the middle of its width, 40mm from the wall (assumed); the shelf is
  already fixed to the wall properly (assumed: not part of this job);
- the monitor, as a block: 540 x 40 x 320mm, the VESA holes at its middle, its
  weight at its middle, 70mm below the shelf's underside (all assumed; a
  typical 24-inch 16:9 panel with its stand removed);
- process and material: machined aluminium, 6061 (given); T6 temper, a clear or
  black anodise afterwards (assumed; the finish is not modelled);
- plain or fancy: plain and functional, a visible bracket (assumed);
- safe hanging every day (given): so every fixing is checked against 3 times
  the weight, with a margin of 5 on its capacity (assumed; checks below);
- tools: a small CNC mill, a saw, a drill and tap, a hand deburring tool
  (assumed).

Bill of materials (bought in; named, holes modelled):
- 1 x 6061-T6 extruded equal angle, 80 x 80 x 8mm (EN 755-9 size), sawn to
  130mm;
- 1 x 6061-T6 plate, 6mm, cut 140 x 300mm (a 5mm clamping margin a side);
- 4 x M4 x 14 ISO 4762 cap screws, into the monitor's VESA holes (6mm plate
  and 8mm of thread, 2 diameters, in a hole 10mm deep), medium threadlocker;
- 4 x M5 x 16 ISO 4762 cap screws, plate to angle, tapped into the leg (8mm of
  thread, 1.6 diameters; the tip 2mm out), medium threadlocker;
- 4 x 5 x 20mm pan-head wood screws (Pozi), angle to shelf: 8mm through the
  flange and 12mm into the plywood (leaving 4mm), each in a pilot hole 70% of
  the thread's diameter (3.5mm) and 14mm deep (assumed sizes: a screw's maker
  sets the real ones).

Options considered:
A. an 80 x 80 x 8mm angle and a 6mm plate, bolted (chosen);
B. one L milled from a solid block: the 8mm flange and the 8mm leg down the
   whole 300mm drop, VESA holes in it (options/one_piece.py).
`aicad compare options/two_piece.py options/one_piece.py`: the masses are
alike (A 1022.8g, B 1042.35g, both 130 x 80 x 300mm, 2 parts against 1), but
B's block is 130 x 80 x 300mm, 3120cm3 (8.4kg of aluminium) for a 386cm3 part:
the compare's own check, a block at most 4 times the part's volume, fails
for B. Its 292mm of 8mm wall would be cut with a long cutter and chatter,
and the flange's underside could only be cut by a side cutter under the leg.
A is two flat or stock pieces: a cut, drilled angle and a plate cut from the
top in one setup each. A needs four bolts more and one more part (the compare's
numbers). B has no joint, but is not made; A is chosen. A third option, bent
sheet, is not machined and was set aside.

Where the load goes: the monitor's weight pulls the plate's four VESA holes
down (shear in the M4 screws, `plate.front` load="down"), the plate hangs on
four M5 bolts in the angle's leg (`leg_face` load="down", `plate.back`
load="up": shear and a small pull on the top two, the monitor's middle being
26mm in front of the leg), the leg hangs from the flange by the corner (a
4mm fillet inside), and the flange hangs from four wood screws in tension
(their axes are vertical) in the shelf. The flange reaches 72mm forward from
the leg, over the monitor, so its screws (15mm and 50mm in front of the leg's
face) are round the monitor's middle (26mm), not behind it: the pull is nearly
the same on all four.

The design for machining (machining-parts), rule by rule:
- stock: the angle is the 80 x 80 x 8mm extruded section, sawn to 130mm (the
  legs and thickness are the stock's; nothing is machined down); the plate is
  6mm 6061 plate, a stock thickness, cut from a 140 x 300mm blank (the 130 x
  286 outline plus 5mm clamping margin a side); a check() in each part keeps
  its sizes within the stock;
- setups, the plate: 1) the blank lies on parallels, its back face down (the
  datum, the stock's own face), gripped by its long sides in the vice by the
  5mm margin outside the profile; cutter down: the 4 VESA holes and the 4 M5
  holes (all drilled through), their front mouths chamfered 0.5mm, the 6mm
  corner radii and the profile except two tabs, the front rim chamfered 0.5mm.
  2) turned over onto soft jaws or a fixture plate with the front face down
  (the datum), the tabs cut and deburred, the back mouths and back rim
  chamfered 0.5mm. Nothing is cut through a clamped face: in 1 the margin is
  the part the jaws hold, and everything cut lies inside the profile;
- setups, the angle: 1) the angle stands in the vice gripped by the lower 45mm
  of its leg, front and back faces, the flange up; datum the flange's top; the
  cutter down: the 4 holes of 5.5mm through the flange, their top mouths
  chamfered, the flange's top and tip edges broken. 2) laid on parallels on
  the leg's back face, the flange standing up along one edge, gripped by the
  two sawn ends of the 130mm; datum the leg's front face; cutter down: the 4
  holes at the tap drill through the leg (then tapped M5), their entries
  chamfered 0.5mm. The flange's underside mouths and the remaining long edges
  are broken by hand with a deburring tool, 0.5mm: a hand job, not a third
  setup. Nothing needs a cutter under an overhang;
- inside corners: no pocket, slot or step is milled; the plate's outline
  corners are 6mm outside radii; the angle's inside corner is the extrusion's
  4mm fillet, not cut: no inside-corner rule applies to a cutter here;
- pockets and deep holes: there is no pocket; the deepest hole is the 8mm
  through the leg or flange, under 2 diameters (4 times the diameter at the
  most);
- walls: min_wall(0.8mm) in each part's checks (the thinnest wall is the 6mm
  plate);
- holes: ISO 273 clearance holes from clearance(): the M4 4.5mm, the M5
  5.5mm (the project's [fits] clearance is 0mm); the 4.2mm M5 tap drill (the
  screw's 5mm less its 0.8mm pitch, ISO 261) tapped through the 8mm leg: 8mm
  of thread, 1.6 diameters (1.5 to 2 in aluminium); the thread is named on the
  port's hardware=M5 and here, aicad has no threads;
- heads: none must sit flush; the cap screws' heads stand 4mm (M4) and 5mm
  (M5) proud, and the pan heads 3.5mm under the flange, in free space (no wall
  behind the plate: the wall is 32mm behind the leg). The hole mouths are
  chamfered 0.5mm so each head seats on a flat;
- tolerances: the shop's default, about +-0.1mm, everywhere. No hole is a fit
  (no bearing, no dowel, no locating face); the clearance holes (4.5mm for a
  4mm screw) absorb the VESA pattern's and the leg's pattern's position
  errors. The project's [fits] press and close are the machined values, and
  unused;
- edges: every outside edge of both parts is broken 0.5mm (a chamfer): the
  plate's perimeter, both faces; the angle's 5 long outside edges and its
  sawn ends; the tapped holes' entries and every clearance hole's mouths;
- turned: nothing is round; both parts are milled or sawn: not applicable.

Where it departs from a skill's convention, and why:
- mounting-and-bracing is for a shelf bracket or a wall hook: this hangs under
  a shelf, so there is no arm for a shelf and no brace; its 'shelf' port is the
  flange's top, load="up", which load-on-brace calls a pull off the face
  (allowed on that port: a genuine misfire, it hangs from its screws by design);
- the plywood's top is not reached, so the screws take the load in withdrawal
  from the shelf, not through-bolts with a washer on top: a through-bolt would
  be stronger, and is what to use if the shelf's top is free (offered, not
  built); the 5 x 20mm pan heads, the pilot sizes and the 300N pull-out are
  assumed: check them against the screw maker's table;
- the angle is stock: nothing is milled in its section, so it is not milled
  'from the top' as the skill's plate is; the corner stays the extrusion's
  fillet.

Installed, used, taken apart: 1) the angle goes up first, its four wood screws
driven from below with nothing hung (the monitor would stand under the front
pair); 2) the plate bolts to the leg, four M5 bolts from the front, their
heads above the monitor's top, a hex key straight in; 3) the monitor is lifted
to the plate and its four M4 screws go in from behind, below the leg (the
bracket's back to the wall is 32mm on the model's shelf; a 3mm hex key needs
about 30mm there). It hangs vertical, fixed: no tilt or swivel was asked for.
It comes down in the reverse order.

Out of scope: the monitor's own VESA threads (its manual says the screw's
length and depth), the shelf's fixing to the wall, and the finish.
"""
from aicad import (deg, M4, M5, Assembly, Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check,
                   clearance, gap, joint, min_wall, mm, no_interference)


def rounded_rect(w, h, r):
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r).close(fillet=r))


WOOD_5x20 = Bolt(name="WOOD_5x20", d=5 * mm, head_d=10 * mm, head_h=3.5 * mm, nut_af=8 * mm, nut_h=4 * mm,
                 clearances={"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})


# VESA FDMI (MIS-D) mounting interface: four holes on a square, M4 for the 100mm size. The 100mm is the user's ("100 by
# 100mm"); the M4 thread is the standard's size for it, from memory of the VESA FDMI standard (typical: not in aicad's
# catalog or the skills' tables, and the standard's document was not read; the monitor's manual has the real depth).
VESA_PITCH = 100 * mm
VESA_SCREW = M4

ANGLE_STOCK = 80 * mm  # the extruded angle's legs
ANGLE_STOCK_T = 8 * mm


class Angle(Part):
    width: Length = 130 * mm
    flange: Length = 80 * mm
    leg_h: Length = 80 * mm
    t: Length = 8 * mm
    inside: Length = 4 * mm
    row1: Length = 15 * mm
    row2: Length = 50 * mm
    sx: Length = 45 * mm
    bx: Length = 40 * mm
    bz1: Length = 26 * mm
    bz2: Length = 52 * mm
    pitch: Length = 0.8 * mm
    edge: Length = 0.5 * mm

    def build(self):
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(
            Sketch.path(start=(self.t, 0 * mm))
            .line_to((self.t - self.flange, 0 * mm), key="top")
            .line_to((self.t - self.flange, -self.t), key="tip")
            .line_to((0 * mm, -self.t), key="under").fillet(self.inside)
            .line_to((0 * mm, -self.leg_h), key="front")
            .line_to((self.t, -self.leg_h), key="bottom")
            .close(key="back")
            .on(self.side_plane),
            self.width)
        mid_y = (self.t - (self.flange - self.t)) / 2
        self.shelf_holes = Holes(clearance(WOOD_5x20), at=[
            (x, -r - mid_y) for x in (-self.sx, self.sx) for r in (self.row1, self.row2)]).through(
            self.profile.side["top"])
        mid_z = -(self.t + self.inside + self.leg_h) / 2
        self.leg_holes = Holes(M5.d - self.pitch, at=[
            (x, -z - mid_z) for x in (-self.bx, self.bx) for z in (self.bz1, self.bz2)]).through(
            self.profile.side["front"])
        # edge breaks: the long outside edges, then the sawn ends, then the hole mouths and tap entries
        self.break_a = Chamfer(self.edge, edges_between=(self.profile.side["top"], self.profile.side["tip"]))
        self.break_b = Chamfer(self.edge, edges_between=(self.profile.side["tip"], self.profile.side["under"]))
        self.break_c = Chamfer(self.edge, edges_between=(self.profile.side["back"], self.profile.side["bottom"]))
        self.break_d = Chamfer(self.edge, edges_between=(self.profile.side["bottom"], self.profile.side["front"]))
        self.break_e = Chamfer(self.edge, edges_between=(self.profile.side["top"], self.profile.side["back"]))
        self.break_ends = Chamfer(self.edge, edges_of=self.profile.start)
        self.break_ends2 = Chamfer(self.edge, edges_of=self.profile.end)
        self.tap_entry = Chamfer(self.edge, edges_between=(self.profile.side["front"], self.leg_holes.wall))
        self.mouth_top = Chamfer(self.edge, edges_between=(self.profile.side["top"], self.shelf_holes.wall))
        self.mouth_under = Chamfer(self.edge, edges_between=(self.profile.side["under"], self.shelf_holes.wall))
        self.port("shelf", self.profile.side["top"], load="up")
        self.allow("load-on-brace", on=self.shelf, reason=(
            "a genuine misfire: the bracket hangs from its fixings by design (it is screwed up into the underside of a "
            "shelf), so the shelf's force on the flange is up, out of the flange's top face, through the four wood "
            "screws in tension; there is no brace above it and nothing to turn over"))
        self.port("screws", self.shelf_holes, hardware=WOOD_5x20)
        self.port("leg_face", self.profile.side["front"], load="down")
        self.port("leg_fixings", self.leg_holes, hardware=M5)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: 80 x 80 x 8mm 6061 extruded angle (EN 755-9 size), sawn to length: flange, leg and "
                    "thickness are the stock's",
                    self.flange == ANGLE_STOCK and self.leg_h == ANGLE_STOCK and self.t == ANGLE_STOCK_T)
        yield check("M5 tapped through the leg: 1.5 to 2 times the diameter of thread in aluminium (typical)",
                    1.5 * M5.d <= self.t <= 2 * M5.d)
        yield check("every drilled hole at most 4 times its diameter deep (typical)",
                    self.t <= 4 * (M5.d - self.pitch) and self.t <= 4 * clearance(WOOD_5x20))
        yield check("wood screws 2 diameters or more from the flange's side and front edges (typical)",
                    self.width / 2 - self.sx >= 2 * clearance(WOOD_5x20)
                    and self.flange - self.t - self.row2 >= 2 * clearance(WOOD_5x20))
        yield check("the wood screws' heads clear the leg by 3mm or more",
                    self.row1 - WOOD_5x20.head_d / 2 >= 3 * mm)
        yield check("tapped holes 2 diameters or more from the leg's side edge (typical)",
                    self.width / 2 - self.bx >= 2 * M5.d)
        yield check("the M5 heads (on the plate) clear the flange's underside by 5mm or more",
                    self.bz1 - M5.head_d / 2 - self.t >= 5 * mm)
        yield check("the edge breaks are 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)
        yield check("the flange holes' chamfered mouths stay inside the wood screws' 10mm heads, which sit on a flat ring",
                    clearance(WOOD_5x20) + 2 * self.edge < WOOD_5x20.head_d)


PLATE_STOCK_W = 140 * mm  # the plate blank cut from 6mm 6061 plate
PLATE_STOCK_L = 300 * mm


class Plate(Part):
    width: Length = 130 * mm
    height: Length = 286 * mm
    t: Length = 6 * mm
    corner: Length = 6 * mm
    vesa_pitch: Length = VESA_PITCH
    vesa_drop: Length = 216 * mm
    bolt_x: Length = 40 * mm
    bolt_top: Length = 12 * mm
    bolt_pitch: Length = 26 * mm
    edge: Length = 0.5 * mm

    def build(self):
        self.frame = Datum.frame(at=(0 * mm, self.t / 2, 0 * mm), normal="-y")
        self.plate = Extrude(rounded_rect(self.width, self.height, self.corner).on(self.frame), self.t)
        h = self.height / 2
        c = h - self.vesa_drop
        self.vesa_holes = Holes(clearance(VESA_SCREW), at=[
            (x, c + z) for x in (-self.vesa_pitch / 2, self.vesa_pitch / 2) for z in (-self.vesa_pitch / 2, self.vesa_pitch / 2)]).through(
            self.plate.end)
        self.bolt_holes = Holes(clearance(M5), at=[
            (x, h - z) for x in (-self.bolt_x, self.bolt_x) for z in (self.bolt_top, self.bolt_top + self.bolt_pitch)]
        ).through(self.plate.start)
        self.edge_front = Chamfer(self.edge, edges_between=(self.plate.end, self.vesa_holes.wall))
        self.edge_back = Chamfer(self.edge, edges_between=(self.plate.start, self.vesa_holes.wall))
        self.bolt_front = Chamfer(self.edge, edges_between=(self.plate.end, self.bolt_holes.wall))
        self.bolt_back = Chamfer(self.edge, edges_between=(self.plate.start, self.bolt_holes.wall))
        self.rim_front = Chamfer(self.edge, edges_of=self.plate.end)
        self.rim_back = Chamfer(self.edge, edges_of=self.plate.start)
        self.port("front", self.plate.end, load="down")
        self.port("back", self.plate.start, load="up")

        self.port("monitor", self.vesa_holes, hardware=VESA_SCREW)
        self.port("bolts", self.bolt_holes, hardware=M5)

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("stock: 6mm plate cut 140 x 300, 5mm a side clamping margin (typical), so the outline is profiled "
                    "inside it",
                    self.width + 10 * mm <= PLATE_STOCK_W and self.height + 10 * mm <= PLATE_STOCK_L)
        yield check("the thickness is a stock plate size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.t == t * mm for t in (6, 8, 10, 12, 15, 20)))
        yield check("VESA MIS-D 100: four M4 holes on a 100 x 100mm square, their clearance holes standard (4.5mm)",
                    self.vesa_pitch == VESA_PITCH == 100 * mm and clearance(VESA_SCREW) == 4.5 * mm)
        yield check("every hole at most 4 times its diameter deep (typical)", self.t <= 4 * clearance(VESA_SCREW))
        yield check("holes 2 diameters or more from every edge (typical): the VESA holes' side and bottom, the M5 "
                    "holes' side and top",
                    self.width / 2 - self.vesa_pitch / 2 >= 2 * clearance(VESA_SCREW)
                    and self.height - self.vesa_drop - self.vesa_pitch / 2 >= 2 * clearance(VESA_SCREW)
                    and self.width / 2 - self.bolt_x >= 2 * clearance(M5)
                    and self.bolt_top >= 2 * clearance(M5))
        yield check("the edge breaks are 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)
        yield check("each hole's chamfered mouth stays inside its head's seat: the M4's 7mm and the M5's 8.5mm heads "
                    "sit on a flat ring",
                    clearance(VESA_SCREW) + 2 * self.edge < VESA_SCREW.head_d and clearance(M5) + 2 * self.edge < M5.head_d)


class Monitor(Part):
    process = "none"
    material = "monitor"
    width: Length = 540 * mm
    depth: Length = 40 * mm
    height: Length = 320 * mm
    vesa_pitch: Length = VESA_PITCH
    tapped: Length = 10 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.holes = Holes(VESA_SCREW.d - 0.7 * mm, self.tapped, at=[
            (x, z) for x in (-self.vesa_pitch / 2, self.vesa_pitch / 2) for z in (-self.vesa_pitch / 2, self.vesa_pitch / 2)]).through(
            self.body.back)
        self.port("back", self.body.back, load="up")
        self.port("vesa", self.holes, hardware=VESA_SCREW)
        self.port("top", self.body.top)


class Shelf(Part):
    process = "none"
    material = "plywood"
    width: Length = 700 * mm
    depth: Length = 250 * mm
    t: Length = 18 * mm
    pilot_dx: Length = 45 * mm
    pilot_v1: Length = 70 * mm
    pilot_v2: Length = 35 * mm
    pilot_depth: Length = 14 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.t)
        pilot = 0.7 * WOOD_5x20.d  # the pilot is about 70% of the screw's nominal diameter (typical, softwood and ply)
        self.pilots = Holes(pilot, self.pilot_depth, at=[
            (x, v) for x in (-self.pilot_dx, self.pilot_dx) for v in (self.pilot_v1, self.pilot_v2)]).through(
            self.board.bottom)
        self.port("underside", self.board.bottom)


class VesaBracket(Assembly):
    monitor_kg = 4.0  # given
    bracket_kg = 1.1  # measured: the plate 0.60 and the angle 0.42kg, rounded up
    dynamic = 3.0  # a knock or a bump counts three times the weight (assumed)
    pullout = 300.0  # N, one 5 x 20 wood screw, 12mm in 18mm plywood (assumed, conservative)
    safety = 5.0  # on a wood screw's pull-out (typical 5 to 10)
    yield_mpa = 240.0  # 6061-T6 (typical minimum)
    wood_screw: Length = 20 * mm  # 5 x 20 pan head
    vesa_screw: Length = 14 * mm  # M4 x 14: the plate's 6mm and 8mm of thread in the monitor
    bolt_len: Length = 16 * mm  # M5 x 16: through the plate's 6mm and the leg's 8mm, 2mm out

    def build(self):
        self.shelf = Shelf(pilot_dx=45 * mm, pilot_v1=70 * mm, pilot_v2=35 * mm).at(0 * mm, -85 * mm, 0 * mm)
        self.angle = Angle()
        joint(self.shelf.underside, self.angle.shelf, offset=(0 * mm, 53 * mm, 0 * mm))
        self.plate = Plate()
        joint(self.angle.leg_fixings, self.plate.bolts, turn=0 * deg)
        self.monitor = Monitor()
        joint(self.plate.monitor, self.monitor.vesa, turn=0 * deg)

    def checks(self):
        yield no_interference(self.angle, self.plate)
        yield no_interference(self.angle, self.monitor)
        yield no_interference(self.plate, self.monitor)
        yield no_interference(self.shelf, self.angle)
        yield no_interference(self.shelf, self.monitor)
        yield no_interference(self.shelf, self.plate)
        yield gap(self.angle.shelf, self.shelf.underside, at_most=0.01 * mm)  # the flange sits on the shelf
        yield gap(self.monitor.top, self.shelf.underside, at_least=50 * mm)  # the monitor clears the shelf
        # the M5 heads stand on the plate's front, above the monitor: the plate's top is below the shelf by the first
        # bolt's depth less its edge distance, and the monitor's top is the VESA centre less half its height
        monitor_top = self.angle.bz1 - self.plate.bolt_top + self.plate.vesa_drop - self.monitor.height / 2
        yield check("the lower M5 heads clear the monitor's top by 5mm or more",
                    monitor_top - self.angle.bz2 - M5.head_d / 2 >= 5 * mm)
        # the wood screws: the weight down their axes, and the monitor's weight a little in front of their middle
        # (every length below is a plain number of mm, every force a number of N)
        w = (self.monitor_kg + self.bracket_kg) * 9.81 * self.dynamic  # N
        cg = (self.plate.t + self.monitor.depth / 2) / mm  # the monitor's middle, in front of the leg's face
        middle = (self.angle.row1 + self.angle.row2) / 2 / mm
        dy = (self.angle.row2 - self.angle.row1) / mm
        pull = w / 4 + w * abs(cg - middle) / (2 * dy)  # N, the busiest screw
        yield check(f"each wood screw's pull ({pull:.0f}N at 3 times the weight) is at most 1/5 of its pull-out "
                    f"(300N: 5 x 20, 12mm into 18mm plywood; typical, assumed)", pull <= self.pullout / self.safety)
        yield check("the wood screws bite 10mm or more into the plywood and leave 3mm or more of it",
                    10 * mm <= self.wood_screw - self.angle.t <= self.shelf.t - 3 * mm)
        yield check("the pilot holes are deeper than the screws' bite and leave 3mm or more of plywood",
                    self.shelf.pilot_depth >= self.wood_screw - self.angle.t
                    and self.shelf.t - self.shelf.pilot_depth >= 3 * mm)
        # the M5 bolts: the monitor's weight pulls the plate's top away from the leg
        pair = w * cg / (2 * self.plate.bolt_pitch / mm)  # N, one upper bolt
        strip = 0.58 * self.yield_mpa * 3.14159 * (M5.d / mm) * (self.angle.t / mm) / 2  # N: the thread's shear
        yield check(f"each upper M5 bolt's pull ({pair:.0f}N) is at most 1/5 of the thread's stripping in the 8mm leg "
                    f"({strip:.0f}N: 0.58 x 240MPa x half of pi x 5mm x 8mm; typical)", pair <= strip / 5)
        yield check("the M5 x 16 bolts bring 2mm of thread out of the leg and no more than 3mm",
                    2 * mm <= self.bolt_len - self.plate.t - self.angle.t <= 3 * mm)
        yield check("the M4 x 14 VESA screws take 8mm of thread (2 diameters) and stop short of the 10mm tapped depth",
                    2 * VESA_SCREW.d <= self.vesa_screw - self.plate.t <= self.monitor.tapped)
        # the corner: the weight's moment at the leg's root, a bending stress against the 8mm section
        moment = w * (cg + self.angle.t / mm / 2)  # N.mm
        stress = 6 * moment / ((self.angle.width / mm) * (self.angle.t / mm) ** 2)  # N/mm2 = MPa
        yield check(f"the angle's corner stress ({stress:.1f}MPa at 3 times the weight) is at most 1/5 of 6061-T6's "
                    f"240MPa yield", stress <= self.yield_mpa / 5)


__main_part__ = VesaBracket
