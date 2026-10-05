"""A machined aluminium bracket that hangs a 24-inch monitor under a shelf:
a plate bolted to the monitor's four VESA holes, a flange at its top that
screws up into the shelf's underside, and two braces between them.

Intake:
- purpose: hang a 24-inch monitor under the shelf above a desk, in place of its
  stand (given);
- what it carries: the monitor, about 4kg (given), hanging in front of the
  plate with its centre about 25mm out from the plate's front face (assumed:
  a 50mm deep body); designed for 4 times that weight, 157N, for knocks and a
  hand pulling the screen down (assumed);
- plain or fancy: plain, a functional machined part (assumed: "safe" is the
  only look the user asked for);
- constraints: machined 6061 aluminium (given); the monitor's VESA holes are
  100 x 100mm (given), M4 (assumed: VESA MIS-D 100 is M4); the shelf is 18mm
  plywood (given), a shelf at least 300mm deep and 400mm wide, its underside
  level and free to screw into (assumed); the monitor is a 541 x 323mm panel
  50mm deep with its VESA holes in the middle of its back (assumed: a 16:9
  24-inch), its top 28mm under the shelf; the plate sits straight against
  its back (assumed, no spacer).

Bill of materials (bought in, not made):
- 4 x M4 x 20mm cap screws, bracket to the monitor, through the plate into
  the monitor's own M4 threads (assumed: 8mm plate + about 10mm of thread);
- 6 x #8 (4.2mm) x 20mm wood screws, flange up into the shelf: 8mm of flange
  and 12mm into the plywood, leaving 6mm uncut (the shelf is 18mm);
- the plywood shelf and the monitor are modelled only to show where the
  bracket goes and what it carries.

Options considered (both modelled: aicad compare
parts/vesa_bracket.py:VesaBracket options/forward_flange.py:ForwardFlange):
1. the flange behind the plate, toward the wall, with a brace below it on
   each side (chosen);
2. the flange in front of the plate, over the monitor's top edge, no braces:
   the monitor hangs under its screws, so they pull evenly and never pry.
   aicad compare, 1 against 2: 819g against 780g of aluminium, 6 screws
   against 4, and the worst screw at 120N against 48N at the design load (the
   `screws` check, both under the 240N grip assumed). Option 2 is the lighter
   and the easier on its screws; option 1 is chosen because its flange and
   braces are behind the monitor, out of sight, the plate reaches the shelf
   so the monitor's own height does not matter, and the brace below the arm
   is the mounting convention (mounting-and-bracing). Its screws are still
   2 times under the assumed grip at 4 times the weight. A third structure, a
   flat plate bolted to a separate angle, was not modelled: it puts the whole
   load through a bolted joint for no gain.

How it is made and held up (machining-parts and mounting-and-bracing):
- the load: the monitor's weight pulls down on the plate's front face, along
  it (port `monitor`, load down); the plate hands it to the flange through the
  corner and the braces; the flange hangs from the shelf by its screws, which
  are in tension, the flange's top pressed up against the shelf's underside
  (port `shelf`, load up). The monitor's centre is in front of the screws, so
  the flange tries to rotate about its tip: the rear screws (3 rows of 2)
  take more than their share, and check() "screws" computes the worst one at
  the design load from a rigid flange turning about its tip;
- the shelf's face takes the flange from below: a hanging part, not a shelf
  bracket (its arm carries nothing on top). aicad's load-on-brace lint reads
  a load that pulls a part off its face as a mistake (a brace above); here it
  is the design, allowed on that port with the reason;
- stock: 6061 extruded flat bar 120 x 70mm, sawn 252mm long and faced to
  250mm; the width is the bar's own (an extruded face), so it is not machined;
- setups, two, and their datum: 1. the plate's front face (the monitor's
  face, a flat the stock leaves under it) lies on parallels, the vice gripping
  the bar's two x faces, 120mm apart (nothing is cut in those faces); the
  cutter comes from the back (y): it faces the flange's end to 60mm, cuts the
  pocket behind the plate down to the plate's 8mm (a 20mm bull-nose end mill
  with a 3mm corner radius, its floor left 0.3mm for a finishing pass), the
  braces' sloped faces (3-axis, a 20mm cutter, stepped), and drills the four
  VESA holes through the plate; 2. the part stands on its bottom end,
  gripped by the same x faces, datum that end, and the six shelf holes are
  drilled down through the flange from its top, which is faced. No cutter
  works under an overhang;
- inside corners (vertical = along the cutter's axis, y): where each brace
  meets the flange's underside the corner is 14mm round, 1.3 times a 10mm
  radius cutter (13mm) and a third of the brace's 40mm wall (13.3mm); the
  corner between the plate and the flange's underside is a floor corner, 3mm,
  as the bull-nose cutter leaves it;
- pocket depth: the pocket behind the plate is 62mm deep and 108mm wide
  between the braces (0.57 of its width); the longest hole is 8mm in 4.5mm,
  under 2 diameters;
- holes: VESA holes 4.5mm, the shelf's 4.5mm: ISO 273 M4 medium, from
  clearance(); there are no threads (the monitor's are its own);
- heads: no head has to sit flush: the M4 heads stand 4mm proud behind the
  plate and the wood screws' heads under the flange, in free space, so no
  counterbore (not applicable);
- tolerances: none tighter than the shop's default (about +-0.1mm); the
  100 x 100 pattern has 0.5mm of slack in each hole, and the monitor face is
  a plain flat;
- edges: the plate's front, rear, top, tip and bottom faces' edges are broken
  0.5mm, which takes in the VESA holes' mouths on both faces and the shelf
  holes' mouths on the flange's top (a hole's rim is an edge of its face);
  the flange's underside edges (and so the shelf holes' lower mouths), the
  braces' outlines and the x ends' inner edges could not be chamfered in
  aicad (the chamfer failed on them, see the report) and are deburred by
  hand in the shop; no hole has a thread to start;
- the three rows of shelf screws are 14mm apart, the nearest 14mm from the
  plate's corner fillet, the farthest 10mm from the flange's tip.

Not modelled by aicad: the screws' ratings, the plywood's grip and creep, the
alignment of the shelf and the wall. They are stated above, and in the checks
as numbers with their source."""
from aicad import (M4, Assembly, Bolt, Box, Chamfer, Datum, deg, Extrude, Fillet, Holes, Length, Part, Sketch, check,
                   clearance, gap, joint, min_wall, mm, no_interference)

G = 9.81  # m/s^2
DESIGN_FACTOR = 4  # times the monitor's weight (assumed)
SCREW_GRIP = 20  # N per mm of thread in plywood, assumed and conservative (not a standard: the screw maker's rating wins)

WOOD_SCREW = Bolt(name="#8 wood screw", d=4.2 * mm, head_d=8 * mm, head_h=3 * mm, nut_af=7 * mm, nut_h=3 * mm,
                  clearances={"close": 4.4 * mm, "normal": 4.5 * mm, "loose": 4.8 * mm})


def worst_screw_pull(rows, weight_y, tip_y, weight_n, per_row=2):
    """The pull (N) on the most loaded screw of a flange hung on rows of screws
    along y, a weight_n weight acting at weight_y. A rigid flange: a weight
    between the rows' ends is shared by statics; one past them pries the flange
    about its tip at tip_y (the screws' pulls grow with their distance from it)."""
    lo, hi = min(rows), max(rows)
    if lo <= weight_y <= hi:
        # two rows share it: the pulls follow from the weight's place between them
        share_hi = (weight_y - lo) / (hi - lo)
        return max(share_hi, 1 - share_hi) * weight_n / per_row
    d = [abs(y - tip_y) for y in rows]
    k = weight_n * abs(weight_y - tip_y) / (per_row * sum(x * x for x in d))
    return k * max(d)


class VesaBracket(Part):
    width: Length = 120 * mm  # the bar's own width
    height: Length = 250 * mm  # the plate: shelf underside down to its foot
    plate: Length = 8 * mm
    flange_t: Length = 8 * mm
    depth: Length = 60 * mm  # the flange's reach behind the plate's front face
    corner: Length = 3 * mm  # the floor corner between plate and flange (bull-nose cutter's radius)
    vesa: Length = 100 * mm  # the monitor's hole pattern, square (given)
    vesa_z: Length = 60 * mm  # the pattern's centre above the plate's foot: 190mm under the shelf
    rib: Length = 6 * mm  # a brace's thickness
    run: Length = 40 * mm  # a brace along the flange, from the plate's rear face
    drop: Length = 40 * mm  # a brace down the plate: 45deg
    rib_corner: Length = 14 * mm  # where a brace meets the flange's underside
    cutter: Length = 20 * mm  # the end mill behind the plate
    stock_w: Length = 120 * mm  # 6061 flat bar
    stock_d: Length = 70 * mm
    stock_len: Length = 252 * mm  # sawn, faced to height
    screw_x: Length = 35 * mm  # the shelf screws' columns, either side
    screw_rows = (-22 * mm, -36 * mm, -50 * mm)  # their rows' y, from the plate's front face
    screw_len: Length = 20 * mm  # the wood screws, under the head
    monitor_kg = 4.0  # given
    monitor_cog: Length = 25 * mm  # the monitor's centre in front of the plate's front face (assumed)

    def screw_pull(self):
        """The pull on the worst shelf screw (N), at the design load."""
        w = self.monitor_kg * G * DESIGN_FACTOR
        rows = [float(y / mm) for y in self.screw_rows]
        return worst_screw_pull(rows, float(self.monitor_cog / mm), -float(self.depth / mm), w)

    def screw_grip(self):
        """What one screw holds in the shelf (N): SCREW_GRIP per mm of thread in the plywood (assumed)."""
        return SCREW_GRIP * float((self.screw_len - self.flange_t) / mm)

    def build(self):
        H = self.height
        t = self.plate
        ft = self.flange_t
        # the L's profile in the y-z plane: u is y, v is z; +y is toward the monitor
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.side_plane_r = Datum.frame(at=(self.width / 2 - self.rib, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((-t, 0 * mm), key="bottom")
            .line_to((-t, H - ft), key="rear").fillet(self.corner)
            .line_to((-self.depth, H - ft), key="under")
            .line_to((-self.depth, H), key="tip")
            .line_to((0 * mm, H), key="top")
            .close(key="front")
            .on(self.side_plane),
            self.width)
        # a brace at each end of the flange: a triangle below it, behind the plate
        tri = [(-t, H - ft), (-t - self.run, H - ft), (-t, H - ft - self.drop)]
        self.rib_l = Extrude(Sketch.polygon(points=tri).on(self.side_plane), self.rib)
        self.rib_r = Extrude(Sketch.polygon(points=tri).on(self.side_plane_r), self.rib)
        self.rib_fillet_l = Fillet(self.rib_corner, edges_between=(self.rib_l.end, self.profile.side["under"]))
        self.rib_fillet_r = Fillet(self.rib_corner, edges_between=(self.rib_r.start, self.profile.side["under"]))
        # the VESA pattern through the plate: the front face's centre is at mid height; u runs -x
        self.vesa_holes = Holes(clearance(M4), at=[
            (u, self.vesa_z - H / 2 + v) for u in (-self.vesa / 2, self.vesa / 2) for v in (-self.vesa / 2, self.vesa / 2)
        ]).through(self.profile.side["front"])
        # the shelf screws up through the flange: the top face's centre is 30mm behind the front (v is +y)
        mid = -self.depth / 2
        self.shelf_holes = Holes(clearance(WOOD_SCREW), at=[
            (u, y - mid) for u in (-self.screw_x, self.screw_x) for y in self.screw_rows
        ]).through(self.profile.side["top"])
        self.break_front = Chamfer(0.5 * mm, edges_of=self.profile.side["front"])
        self.break_top = Chamfer(0.5 * mm, edges_of=self.profile.side["top"])
        self.break_tip = Chamfer(0.5 * mm, edges_of=self.profile.side["tip"])
        self.break_bottom = Chamfer(0.5 * mm, edges_of=self.profile.side["bottom"])
        self.break_rear = Chamfer(0.5 * mm, edges_of=self.profile.side["rear"])
        self.port("fixings", self.vesa_holes, hardware=M4)  # M4 x 20 cap screws into the monitor's threads
        self.port("monitor", self.profile.side["front"], load="down")  # the monitor hangs from it, along the face
        self.port("shelf", self.profile.side["top"], load="up")  # the shelf holds it up, through the screws
        self.port("shelf_fixings", self.shelf_holes, hardware=WOOD_SCREW)
        # a hanging part, not a shelf bracket: the screws pull the flange up into the shelf, which the lint
        # reads as a bracket hung upside down. The brace is below the flange, and the face is meant to be pulled
        # from.
        self.allow("load-on-brace", on=self.shelf,
                   reason="the flange hangs from the shelf by its screws, in tension, by design: it is not a bracket "
                          "carrying a shelf, so the load pulls off the face (the brace is below the flange)")

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: the part fits the 120 x 70 x 252mm bar (the width is the bar's own)",
                    self.width <= self.stock_w and self.depth <= self.stock_d and self.height <= self.stock_len)
        yield check("the VESA holes keep 2 hole diameters from the plate's edges (centre to edge, typical)",
                    self.width / 2 - self.vesa / 2 >= 2 * clearance(M4)
                    and self.vesa_z - self.vesa / 2 >= 2 * clearance(M4))
        yield check("a brace's corner at the flange: 1.3 times the cutter's radius and a third of its wall (typical)",
                    self.rib_corner >= 1.3 * self.cutter / 2 and self.rib_corner >= self.run / 3)
        yield check("the pocket behind the plate is no deeper than 4 times its width between the braces (typical)",
                    self.stock_d - self.plate <= 4 * (self.width - 2 * self.rib))
        yield check("the holes are no deeper than 4 times their diameter (typical)",
                    max(self.plate, self.flange_t) <= 4 * clearance(M4))
        yield check("the holes are ISO 273 M4 (4.5mm): standard drills",
                    abs((clearance(M4) - 4.5 * mm) / mm) < 1e-6 and abs((clearance(WOOD_SCREW) - 4.5 * mm) / mm) < 1e-6)
        yield check("the brace meets the flange at half its length or more from the plate (mounting-and-bracing, typical)",
                    self.run >= (self.depth - self.plate) / 2)
        yield check("the brace is below the flange and no steeper than the plate's corner allows: a drop of 40mm",
                    self.drop <= self.height - self.vesa_z - self.vesa / 2 - 40 * mm)
        yield check("the nearest screw row's head clears the plate's corner fillet",
                    -self.screw_rows[0] - WOOD_SCREW.head_d / 2 >= self.plate + self.corner)
        yield check("the farthest screw row keeps 2 hole diameters to the flange's tip (typical)",
                    self.depth + self.screw_rows[-1] >= 2 * clearance(WOOD_SCREW))
        yield check(f"screws: the worst of 6 pulls {self.screw_pull():.0f}N at 4 times the monitor's weight, under "
                    f"one screw's assumed grip {self.screw_grip():.0f}N ({SCREW_GRIP}N per mm of thread in plywood, assumed)",
                    self.screw_pull() <= self.screw_grip())
        yield check("the shelf holes sit between the braces: head clear of the brace's inner face",
                    self.width / 2 - self.rib - self.screw_x - WOOD_SCREW.head_d / 2 >= 0 * mm)


class Shelf(Part):
    """The user's shelf as a context board: 18mm plywood (given), not made here."""

    process = "none"
    material = "plywood"
    thickness: Length = 18 * mm

    def build(self):
        self.board = Box(400 * mm, 300 * mm, self.thickness)
        self.port("underside", self.board.bottom)


class Monitor(Part):
    """The 24-inch monitor as a block: its back (-y) carries the VESA holes."""

    process = "none"
    material = "monitor"
    width: Length = 541 * mm
    depth: Length = 50 * mm
    height: Length = 323 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        # the Box's front is -y: the monitor's back, toward the wall
        self.back_holes = Holes(M4.d - 0.7 * mm, 10 * mm, at=[
            (u, v) for u in (-50 * mm, 50 * mm) for v in (-50 * mm, 50 * mm)]).through(self.body.front)
        self.port("vesa", self.back_holes, hardware=M4)
        self.port("back", self.body.front)
        self.port("top", self.body.top)


class Mounted(Assembly):
    """The bracket with the shelf above it and the monitor on it."""

    def build(self):
        self.bracket = VesaBracket()
        self.monitor = Monitor()
        self.shelf = Shelf()
        joint(self.bracket.fixings, self.monitor.vesa, turn=0 * deg)
        # the shelf's front edge 80mm in front of the bracket's front face; it runs behind it
        joint(self.bracket.shelf, self.shelf.underside, offset=(0 * mm, -40 * mm, 0 * mm))

    def checks(self):
        b = self.bracket
        yield no_interference(self.monitor, self.bracket)
        yield no_interference(self.bracket, self.shelf)
        yield gap(self.monitor.back, self.bracket.monitor, at_most=0.01 * mm)
        yield gap(self.monitor.top, self.shelf.underside, at_least=20 * mm, at_most=40 * mm)
        yield check("the wood screws stay 4mm or more short of the shelf's top (18mm plywood)",
                    b.screw_len - b.flange_t <= self.shelf.thickness - 4 * mm)


__main_part__ = Mounted
