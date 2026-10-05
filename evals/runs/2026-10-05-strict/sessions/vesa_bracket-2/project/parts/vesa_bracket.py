"""A machined aluminium VESA bracket that hangs a 24-inch monitor under a
plywood shelf, in place of the monitor's own stand: a plate screwed up into the
shelf's underside, and a plate hanging from it that the monitor's four VESA
holes bolt to. The main part is `Hanging`, the assembly: the shelf (context),
the bracket (the thing made) and the monitor (bought in), so the fit, the
clearances and the loads are checked where they meet.

Intake:
- purpose: hang one monitor under the shelf above the desk, instead of its
  stand (given);
- what it carries: the monitor, about 4kg (given), its centre of gravity about
  60mm in front of the VESA face (assumed, conservative: a flat panel's is
  nearer 40 to 50mm), hanging every day, so it is designed for 4 times the
  weight (assumed design factor, "safe hanging there every day");
- the monitor: 24 inch, VESA MIS-D 100 x 100mm, four M4 holes (given); about
  540 x 330mm, 35mm thick behind its bezel, its VESA pattern centred on its
  height, so the top row is 115mm below its top edge (assumed: typical for a
  24 inch; `monitor_h` is the param to change);
- the shelf: 18mm plywood (given); at least 300mm deep, the bracket nearer
  its middle than its edges (assumed); the shelf is high enough above the desk
  for the monitor's 345mm of hang (assumed: the user's shelf, not modelled);
- plain or fancy: plain, a functional machined part, edges broken, no tilt or
  swivel (assumed; "machined aluminium is fine" is given);
- process and material: CNC machined, aluminium 6061 (given), a 3-axis mill
  (assumed), 6061-T6's yield about 240MPa (typical);
- fixings: wood screws up into the shelf, M4 screws into the monitor (assumed:
  the conventional fixings; the user gave none).

Bill of materials (named, not checked; the holes for each are modelled):
- 4 x 5 x 25mm countersunk (90deg) wood screws, steel, into the shelf: 13mm of
  thread in the 18mm plywood, 5mm of ply left above the tips; pilot holes 3.5mm
  x 14mm drilled in the shelf (a 5mm screw's usual pilot, typical);
- 4 x M4 x 16mm ISO 4762 cap screws (steel) from behind the plate into the
  monitor's VESA holes: 8mm through the plate, 8mm of thread in the monitor
  (assumed: a monitor's VESA holes take 8 to 10mm; read yours, and use a
  longer screw if they are deeper and recessed), with a washer each;
- the monitor and the shelf are the user's.

Options considered:
1. a plain L milled from one billet, a flange under the shelf and a thick
   plate hanging from it, joined by a 3mm radius (chosen);
2. the same L with two gusset ribs behind the plate, below the flange
   (`options/vesa_bracket_braced.py`): `aicad compare parts/vesa_bracket.py
   --option "braced options/vesa_bracket_braced.py"` gives the numbers below;
3. two flat plates bolted at a right angle: no billet waste, but a bolted
   corner is a joint to loosen under a monitor that hangs every day (not
   modelled; it carries the same load through two M6 screws instead of one
   section).
The comparison (`aicad compare`, run on the whole assembly, and `aicad measure
"mass(hanging.bracket)"` on each): the same 80 x 120 x 245mm envelope and 20 of
20 checks for both; the bracket weighs 909.7g plain and 987.4g with the ribs
(+77.7g, 8.5% more), and the ribs make the bracket three extrusions instead of
one, each rib a machined web with deep square inside corners against the
plate and the flange (the `inside-corners` rule would ask for radii of a third
of their 60mm depth, about 20mm, in a 8mm web). The stress check shows the
plain section already carries 4 times the monitor at about 7MPa (a thirtieth of
6061-T6's yield, `root_stress()`), so the ribs buy stiffness nothing here
needs. The gusset is the convention for a long shelf bracket
(`mounting-and-bracing`); here the "arm" is an 80mm flange, 120mm wide and
12mm thick, under a load of about 40N, so the convention is not needed, and
the departure is stated below.

Loads: the monitor hangs from the plate's four M4 screws (the `monitor`
pattern; the load is stated on the plate's front face, `hang`, `load="down"`,
along the face). The plate hands it to the flange, which the four wood screws
hold against the shelf: the shelf holds the bracket up (`shelf`, `load="up"`),
the bracket hangs from its fixings. Because the monitor's weight is in front
of the plate, it also tips the plate's foot forward: the rear screws pull
harder, the flange's front edge presses on the shelf. `load-on-brace` reads
a load that pulls a part off its face as "a bracket upside down": here the
bracket really does hang from its screws, so it is allowed on that one port.

The design for machining (machining-parts), rule by rule:
- stock: a 6061 billet 85 x 135 x 250mm (a block, not plate: the 80mm flange
  depth is one of its three sizes); the part is 80 x 120 x 245mm, so about 2mm
  of finishing stock on the depth, and a 7.5mm clamping margin each side on the
  width (the typical 5mm a side or more), 2.5mm on the length;
- setups, two. 1: the billet lies with its front face (x=0, the VESA face)
  down on parallels set clear of the holes, gripped by its two side faces (the
  margins left on the width), cutter down onto the rear face (x=+): the step
  that makes the L (the plate's rear face is its floor, the flange's underside
  its wall), the foot trimmed to length, and the four VESA holes drilled through
  the 8mm plate; datum the front face. The step runs out through the sides
  into the margins, so no inside corner stands in the part and nothing is cut
  under an overhang. The margins are sawn off after. 2: the bracket stands on
  its foot (z=0) in the vice, gripped by its two clean side faces, cutter down
  from the top (z=+): the four screw holes and their countersinks in the
  flange, the shelf face's edge break; datum the foot. No feature is cut through
  a clamped face: the jaws hold the side faces in both setups, and every hole
  is in a face the jaws do not touch. Every feature is reached from the rear or
  the top, no undercut;
- inside corners: the only inside corner of the part is the step's floor
  corner (plate to flange underside), a floor corner cut with a 25mm bull-nose
  cutter's 3mm corner radius; the 3mm radius also takes the stress out of the
  corner (more than a third of the plate's 8mm, typical for a fillet). No
  vertical inside corner stays in the part;
- pocket depth: the step is 72mm deep and the cutter 25mm across, 2.9 times;
  the holes are at most 12mm deep in a 5.5mm hole, 2.2 times;
- walls: aluminium, 0.8mm or more: the thinnest section is the 8mm plate;
- holes: ISO 273 medium clearances from clearance() with [fits] clearance at
  0mm: 4.5mm for the M4 screws, 5.5mm for the 5mm wood screws; no tapped hole
  (the threads are in the monitor, and the screws cut their own in the
  plywood), so no thread to name on a port beyond the M4 and the wood screw;
- heads: the wood screws sit flush: a 90deg countersink to 10.3mm, over the
  screw's 10mm head, leaving 9.6mm of the 12mm flange; the M4 cap screws sit
  proud behind the plate (no flush need, the washer bears on the plate);
- tolerances: none tighter than the shop's default: every size is a free
  dimension, no fit (the monitor's holes are the monitor's; clearance holes
  take the screws loosely, so the VESA pattern keeps its +-0.1mm by the drill);
- edges: every outside edge of the L is broken with a 0.5mm chamfer, the VESA
  holes' mouths on both faces with 0.3mm, the countersinks are the screws'.
- turned: milled, not turned. standard: VESA MIS-D 100 is a pattern (100mm,
  M4) and takes only its pitch and screw, both from the standard.

Margins that `aicad test --strict` finds never fail (kept, on purpose): the
hole-depth check (12mm in a 5.5mm hole is 2.2 times, 8mm in a 4.5mm hole 1.8
times, against 4) and the bending check (about 7MPa at 4 times the weight
against the 120MPa it must stay under): both margins are physical, not tuned:
the 8mm plate and 12mm flange are sized by the screw heads, the machining and
the stiffness a hanging monitor wants, so the stress is far under what the
aluminium takes. The user asked for safe, and these are the numbers that say how.

Departures from a skill's convention:
- mounting-and-bracing `brace-below`: no brace, because the flange is a 12mm
  slab 120mm wide holding 40N (4 times the load: the stress check below);
- mounting-and-bracing `arm-length`: not a shelf bracket: the flange is 80mm
  under a 300mm shelf, not 2/3 to 3/4 of its depth, because nothing rests on
  it; it is the mount's footprint on the shelf, set by the screw spacing;
- mounting-and-bracing `wall-fixing` and `shelf-fixing`: the object hangs from
  its shelf, not a wall: four screws up into the shelf; the "top screw near the
  arm's top" rule has no analogue;
- load-on-brace is allowed on the flange's `shelf` port: the bracket hangs from
  its fixings by design."""
from aicad import (M4, Assembly, Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance,
                   deg, gap, joint, min_wall, mm, no_interference)

# a countersunk wood screw, 5mm: shank 5mm, head 10mm across, 3mm tall; its
# hole is ISO 273's 5.5mm (the maker's numbers are typical: a bought-in screw)
WOOD_5 = Bolt(name="WOOD_5", d=5 * mm, head_d=10 * mm, head_h=3 * mm, nut_af=8 * mm, nut_h=4 * mm,
              clearances={"close": 5.5 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})

G = 9.81  # m/s2
YIELD_6061_T6 = 240.0  # MPa, typical


class VesaBracket(Part):
    process = "cnc"
    material = "aluminium_6061"

    width: Length = 120 * mm  # across the monitor, along y: the VESA pattern 100mm plus 10mm a side
    depth: Length = 80 * mm  # the flange under the shelf, along x, towards the wall
    plate: Length = 8 * mm  # the hanging plate
    flange: Length = 12 * mm  # the plate under the shelf
    corner: Length = 3 * mm  # the step's floor corner: a bull-nose cutter's corner radius
    vesa: Length = 100 * mm  # VESA MIS-D 100 x 100 (given)
    top_gap: Length = 15 * mm  # the monitor's top edge below the shelf
    monitor_h: Length = 330 * mm  # the monitor's height, its VESA pattern centred on it (assumed)
    bottom_margin: Length = 15 * mm  # the plate below the lowest VESA row
    screw_dx: Length = 30 * mm  # the four wood screws, along x
    screw_dy: Length = 80 * mm  # and along y
    screw_len: Length = 25 * mm  # 5 x 25mm countersunk wood screws
    shelf_t: Length = 18 * mm  # the plywood (given)
    vesa_len: Length = 16 * mm  # the M4 screws, plate 8mm + 8mm into the monitor
    thread_depth: Length = 10 * mm  # the monitor's VESA holes' thread (assumed, typical 8 to 10mm)
    cog: Length = 60 * mm  # the monitor's centre of gravity in front of the VESA face (assumed)
    cutter: Length = 25 * mm  # the end mill that cuts the step
    reach: Length = 75 * mm  # its flute length: a long-series 25mm end mill (assumed, typical)
    sink_d: Length = 2.4 * mm  # the countersink's 45deg chamfer: 10.3mm across over the 10mm head
    stock_d: Length = 85 * mm  # the 6061 billet
    stock_w: Length = 135 * mm
    stock_h: Length = 250 * mm
    load_kg: float = 4.0  # the monitor's mass (given)
    factor: float = 4.0  # design factor on the weight (assumed)
    withdrawal: float = 20.0  # N per mm of wood-screw thread in plywood (assumed, conservative)
    screw_factor: float = 2.0  # a further factor on the pull-out rating (plywood varies)
    screw: Bolt = WOOD_5
    vesa_bolt: Bolt = M4

    def drop(self):
        """The shelf's underside down to the foot: the monitor's top gap, then to the VESA pattern's top row,
        the pattern, and the margin."""
        return self.top_gap + (self.monitor_h - self.vesa) / 2 + self.vesa + self.bottom_margin

    def design_load(self):
        """The design force, N: the monitor's weight times the factor."""
        return self.load_kg * G * self.factor

    def rear_row(self):
        """The rear screws' distance from the flange's front edge (the tipping line), along x."""
        return (self.depth + self.screw_dx) / 2

    def screw_pull(self):
        """The pull on each rear screw, N: the tipping moment shared by the two rear screws, plus a quarter of the
        weight (conservative: the front screws also share the moment)."""
        f = self.design_load()
        return f * (self.cog / mm) / (self.rear_row() / mm) / 2 + f / 4

    def screw_rating(self):
        """What a screw holds, N: its thread in the shelf times 20N per mm (assumed)."""
        return self.withdrawal * ((self.screw_len - self.flange) / mm)

    def root_stress(self):
        """The bending stress at the plate's root, MPa: M = F x cog on a section width x plate."""
        m = self.design_load() * (self.cog / mm)  # N.mm
        return 6 * m / ((self.width / mm) * (self.plate / mm) ** 2)

    def build(self):
        t, tf, D, H, W = self.plate, self.flange, self.depth, self.drop(), self.width
        # drawn on a plane square to y (n -y, u +x, v +z) through the middle of the width, moved half the width
        # to +y, so the extrude along -y is centred: x runs from the VESA face (x=0) back towards the wall
        self.side_plane = Datum.frame(at=(0 * mm, W / 2, 0 * mm), normal="-y")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((t, 0 * mm), key="foot")
            .line_to((t, H - tf), key="rear").fillet(self.corner)
            .line_to((D, H - tf), key="underside")
            .line_to((D, H), key="end")
            .line_to((0 * mm, H), key="shelf")
            .close(key="front")
            .on(self.side_plane), W)
        s = self.profile.side
        # the VESA pattern through the plate, from its front face (n -x, u -y, v +z, at the face's centre, H/2 up)
        v0 = self.bottom_margin + self.vesa / 2 - H / 2
        pts = [(u, v0 + v) for u in (-self.vesa / 2, self.vesa / 2) for v in (-self.vesa / 2, self.vesa / 2)]
        self.vesa_holes = Holes(clearance(self.vesa_bolt), at=pts).through(s["front"])
        # the four wood screws up through the flange, from the shelf face (n +z, u +x, v +y, at its centre)
        sx, sy = self.screw_dx / 2, self.screw_dy / 2
        self.mount = Holes(clearance(self.screw), at=[(u, v) for u in (-sx, sx) for v in (-sy, sy)]).through(s["shelf"])
        self.sink = Chamfer(self.sink_d, edges_between=(s["shelf"], self.mount.wall))  # 90deg: 10.3mm across the head
        # every outside edge broken 0.5mm: both ends' outlines, then the five edges along y
        self.break_start = Chamfer(0.5 * mm, edges_of=self.profile.start)
        self.break_end = Chamfer(0.5 * mm, edges_of=self.profile.end)
        self.break_front_foot = Chamfer(0.5 * mm, edges_between=(s["front"], s["foot"]))
        self.break_foot_rear = Chamfer(0.5 * mm, edges_between=(s["foot"], s["rear"]))
        self.break_flange_end = Chamfer(0.5 * mm, edges_between=(s["underside"], s["end"]))
        self.break_end_shelf = Chamfer(0.5 * mm, edges_between=(s["end"], s["shelf"]))
        self.break_shelf_front = Chamfer(0.5 * mm, edges_between=(s["shelf"], s["front"]))
        self.break_holes_front = Chamfer(0.3 * mm, edges_between=(s["front"], self.vesa_holes.wall))
        self.break_holes_rear = Chamfer(0.3 * mm, edges_between=(s["rear"], self.vesa_holes.wall))
        self.break_mount_under = Chamfer(0.3 * mm, edges_between=(s["underside"], self.mount.wall))
        # ports: the shelf holds the bracket up through its screws, the monitor hangs along the plate's front face
        self.port("shelf", s["shelf"], load="up")
        self.port("fixings", self.mount, hardware=self.screw)
        self.port("hang", s["front"], load="down")
        self.port("monitor", self.vesa_holes, hardware=self.vesa_bolt)
        self.allow("load-on-brace", on=self.shelf,
                   reason="the bracket hangs from its four wood screws by design: the shelf's pull on the flange is "
                          "tension through the fixings, with nothing braced above it")

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: the part fits the 85 x 135 x 250mm billet with 1mm or more to finish on the depth, "
                    "5mm a side clamping margin on the width and 1mm on the length (typical)",
                    self.depth + 1 * mm <= self.stock_d and self.width + 10 * mm <= self.stock_w
                    and self.drop() + 1 * mm <= self.stock_h)
        yield check("the step's floor corner is the bull-nose cutter's 3mm radius or more, and a third of the plate "
                    "or more (stress relief, typical)",
                    self.corner >= 3 * mm and self.corner >= self.plate / 3)
        yield check("the step (the L's rear cut) is no deeper than the cutter's flute and 4 times its diameter "
                    "(typical)",
                    self.depth - self.plate <= min(self.reach, 4 * self.cutter))
        yield check("the screw holes are at most 4 times their diameter deep (typical)",
                    self.flange <= 4 * clearance(self.screw) and self.plate <= 4 * clearance(self.vesa_bolt))
        yield check("the countersinks take the 10mm screw head, with 3mm or more of flange left under it (typical)",
                    clearance(self.screw) + 2 * self.sink_d >= self.screw.head_d
                    and self.flange - self.sink_d >= 3 * mm)
        yield check("the VESA holes are 100mm apart, given, and inside the plate with 5mm or more to its edges",
                    self.vesa == 100 * mm and (self.width - self.vesa) / 2 >= 5 * mm
                    and self.bottom_margin >= 5 * mm)
        yield check("the wood screws stop 3mm or more short of the shelf's top (do not break through)",
                    self.screw_len - self.flange <= self.shelf_t - 3 * mm)
        yield check("the M4 screws bite 1.5 diameters or more into the monitor, and no deeper than its thread",
                    1.5 * self.vesa_bolt.d <= self.vesa_len - self.plate <= self.thread_depth)
        yield check("the rear screws' pull under 4 times the weight is half or less of their rated pull-out "
                    "(20N/mm of thread, assumed), so 8 times the weight in all",
                    self.screw_pull() * self.screw_factor <= self.screw_rating())
        yield check("bending at the plate's root under 4 times the weight stays under half of 6061-T6's yield",
                    self.root_stress() <= YIELD_6061_T6 / 2)


class Shelf(Part):
    """The user's 18mm plywood shelf, context: not made, drilled with the pilot holes the screws need."""

    process = "none"
    material = "plywood"
    depth: Length = 300 * mm  # along x, the front edge at -x, the wall at +x (assumed)
    length: Length = 600 * mm
    thickness: Length = 18 * mm  # given
    pilot: Length = 0.7 * WOOD_5.d  # a wood screw's pilot, 70% of its diameter (typical): 3.5mm
    pilot_depth: Length = 14 * mm
    dx: Length = 30 * mm
    dy: Length = 80 * mm

    def build(self):
        self.board = Box(self.depth, self.length, self.thickness)
        sx, sy = self.dx / 2, self.dy / 2
        self.pilot_holes = Holes(self.pilot, self.pilot_depth,
                                 at=[(u, v) for u in (-sx, sx) for v in (-sy, sy)]).through(self.board.bottom)
        self.port("pilots", self.pilot_holes, hardware=WOOD_5)
        self.port("underside", self.board.bottom)  # a context part: no load stated, it is not made


class Monitor(Part):
    """The monitor, bought in: a block of its size with its four VESA holes, tapped M4 8 to 10mm deep."""

    process = "none"
    material = "monitor"  # the density in project.toml gives it 4kg
    width: Length = 540 * mm
    thick: Length = 35 * mm
    height: Length = 330 * mm
    pitch: Length = 100 * mm
    thread: Length = 10 * mm  # tapped depth (assumed, typical)

    def build(self):
        self.body = Box(self.width, self.thick, self.height)
        pts = [(u, v) for u in (-self.pitch / 2, self.pitch / 2) for v in (-self.pitch / 2, self.pitch / 2)]
        self.taps = Holes(M4.d - 0.7 * mm, self.thread, at=pts).through(self.body.back)  # the tap drill: the screw's diameter less M4's 0.7mm pitch (ISO 261)
        self.port("vesa", self.taps, face=self.body.back, hardware=M4)
        self.port("crown", self.body.top)


class Hanging(Assembly):
    """The shelf, the bracket screwed up into it, and the monitor bolted to the bracket."""

    monitor_h: Length = 330 * mm
    top_gap: Length = 15 * mm

    def make_bracket(self):
        return VesaBracket(monitor_h=self.monitor_h, top_gap=self.top_gap)

    def build(self):
        self.shelf = Shelf()
        self.bracket = self.make_bracket()
        self.monitor = Monitor(height=self.monitor_h)
        joint(self.shelf.pilots, self.bracket.fixings, turn=0 * deg)
        joint(self.bracket.monitor, self.monitor.vesa, turn=0 * deg)

    def checks(self):
        yield no_interference(self.bracket, self.monitor)
        yield no_interference(self.bracket, self.shelf)
        yield no_interference(self.monitor, self.shelf)
        yield gap(self.monitor.crown, self.shelf.underside, at_least=10 * mm, at_most=25 * mm,
                  name="the monitor's top edge hangs 10 to 25mm under the shelf (it clears, the plate reaches)")
        yield gap(self.bracket.shelf, self.shelf.underside, at_most=0.01 * mm,
                  name="the flange's top face lies against the shelf's underside")


__main_part__ = Hanging
