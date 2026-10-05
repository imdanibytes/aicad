"""A VESA bracket that hangs a 24-inch monitor under a plywood shelf: one
machined 6061 aluminium L. A flange is screwed up into the shelf's underside; a
stem hangs from the flange's front edge, and the monitor's four M4 VESA holes
(100 x 100mm) are bolted to the stem. The assembly `UnderShelf` shows the
bracket on the shelf with the monitor on it.

Intake (the user's words, each line marked given or assumed):
- purpose: hang the monitor under the shelf above the desk, instead of using
  its stand (given);
- what it carries: a 24-inch monitor of about 4kg (given) on its VESA
  100 x 100mm pattern (given), with M4 screws, the thread VESA MIS-D 100 uses
  (assumed, typical); the panel 540 x 325mm and 50mm thick, its pattern at the
  middle of its back, its M4 holes 10mm deep, its centre of gravity 50mm in
  front of the stem (all assumed, typical of a 24-inch flat panel);
- the shelf: 18mm plywood (given), 250mm deep and 800mm long (assumed), the
  bracket's stem 20mm behind its front edge and the monitor's top 20mm under it
  (assumed); no stud to find, the screws go into the plywood;
- strength: "safe hanging there every day" (given), read as every fixing
  carrying at least 5 times its share of the load (assumed, a common margin for
  something hanging over a desk), and no part loaded near its yield;
- plain or fancy: plain (assumed); "machined aluminium is fine" (given), 6061 on
  a CNC mill (given); the monitor fixed and vertical, no tilt or swivel (assumed);
- fixings, bought in, named for the bill of materials and modelled as their holes
  (assumed): four 5 x 20mm pan-head wood screws up through the flange, in 3.5mm
  pilot holes 14mm deep in the plywood (no catalog wood screw: `WOOD_5X20` below,
  a custom Bolt with the 5.5mm hole of M5's ISO 273); four M4 x 14mm steel cap
  screws through the stem into the monitor's holes (6mm of stem, 8mm of thread).

Options considered:
1. one machined L, stem and flange in one piece, the inside corner filleted,
   the flange 80mm deep (chosen, this file);
2. the same L with a solid 45deg web in the corner, as a shelf bracket has
   (`options/vesa_bracket_braced.py`, kept out of parts/ because one of its
   checks fails): `aicad compare parts/vesa_bracket.py --option "braced
   options/vesa_bracket_braced.py"` gives the bracket 743.8g against 1168.6g
   (425g, 57% more metal), a 100mm deep flange in a 130 x 100mm bar instead of
   80, and each of the two front screws at 3.6 times its share of the weight
   instead of 5.9 (the web is in the screws' way, so they move back, nearer the
   flange's rear pivot: a third screw would be needed);
3. two flat plates bolted at 90deg, each a one-setup plate part: the joint would
   be two M5 screws in an 8mm edge, which cannot carry the monitor's moment; not
   modelled.
Why 1: unlike a shelf bracket's arm, this flange is not a cantilever: its screws
hold it flat to the shelf. The only bending in the corner is the monitor's weight
times its 50mm lever, about 2.7 MPa against 6061-T6's 240 MPa yield (a check()),
which a web does not need; option 2 is heavier, dearer to machine and has weaker
fixings.

The load (mounting-and-bracing). The monitor's 39N hangs from the stem's front
face; it goes up the stem into the flange, and the flange passes it up into the
shelf through its screws, in withdrawal: this bracket hangs from its screws. The
monitor's centre of gravity is in front of the stem, so it also levers the
flange: the front of the flange wants to pull off the shelf and the back to bear
on it. Taking the flange's rear edge as the pivot and counting only the two front
screws as holding, each carries (weight x (flange depth + 50mm)) / (depth less
the row's 20mm) / 2 = 42.5N. A 5mm wood screw 12mm deep in 18mm plywood holds
about 250N in withdrawal (assumed: a conservative round figure, not a tested
one), so each carries about 5.9 times its share. The four M4 screws carry the
weight in shear and the lever in tension, about 10N each.
Ports: `shelf` is the flange's flat top against the shelf's underside, load="up"
(the shelf holds the bracket up, through the screws `fixings` names); `monitor` is
the stem's front face, load="down" (the monitor's weight along it, through the
screws `vesa` names). The shelf's port gets a `load-on-brace` warning, because
aicad reads a load that pulls off its face as a bracket upside down; here it is
the design (see `self.allow` in `VesaBracket.build`, narrowly, on that port).

The design for machining (machining-parts), rule by rule:
- stock: a 6061 flat bar, 130 x 80mm section, cut 280mm long: the part's width
  and depth are the bar's own faces (not machined, only chamfered), and its 255mm
  height leaves 12.5mm tabs at each end to clamp and face off. 8kg of bar for a
  0.74kg part: a lot of swarf, which a one-piece machined L costs; a check() keeps
  the part within the bar;
- two setups. **1**: the bar lies on its front face (y = 0, the stem's monitor
  side, the stock's own face and the datum for every depth in y) on parallels,
  held by toe clamps on the two end tabs' back faces (nothing is cut in the tabs).
  The cutter comes down from the back (+y): the step that leaves the 6mm stem and
  the 8mm flange (74mm deep, open at both x ends and at the bottom, so it has no
  vertical inside corner; a 12mm ball-end finishing pass leaves the corner's 6mm
  fillet), the four 4.5mm VESA holes through the stem, the flange's end and its
  underside, the chamfers on those faces, and the cut that frees the part from
  its tabs, leaving two 3mm bridges (nothing is cut through a clamped face);
  **2**: the part, bridges removed, stands on its stem's bottom end (z = -255) on
  parallels, gripped by its two x end faces (x = +-65) in the vice, which carry no
  feature (the chamfers of these faces are cut in 1); datum the flange's top face
  (z = 0, the face that meets the shelf); the cutter comes down from there for the
  four 5.5mm screw holes through the flange and the chamfers of the flange's top
  and the stem's bottom. Nothing needs a cutter under an overhang: the L's every
  face is seen from +y or from +z;
- inside corners: the only inside corner is the step's floor corner (stem's back
  to the flange's underside), 6mm round, the radius of the finishing pass's
  12mm ball end; a check() keeps the fillet at the cutter's radius;
- pocket depth: the step is 74mm deep, over 130mm wide (open) and 247mm high, far
  under 4 times its narrowest width; each hole is under 4 times its diameter deep
  (6mm in 4.5mm: 1.3 times; 8mm in 5.5mm: 1.5 times); each in a check();
- walls: the stem is 6mm and the flange 8mm, over the 0.8mm of metal
  (`min_wall(0.8mm)`); the holes keep 1.5 diameters of metal to every edge (checks);
- holes: 4.5mm (ISO 273 for M4, `clearance(M4)`) and 5.5mm (M5's, for the 5mm wood
  screw, from `WOOD_5X20`'s clearances): both standard drills; no tapped hole (the
  threads are the monitor's M4 and the wood screws' own), named on the ports'
  hardware=;
- heads: none must sit flush, so no counterbore or countersink: the M4 heads stand
  4mm proud on the back of the stem, in the open under the flange, and the wood
  screws' 3.5mm heads under the flange, behind the monitor;
- tolerances: no fit. Everything is at the shop's default, about +-0.1mm; the VESA
  pattern's 100mm +-0.1mm is taken up by the 0.5mm the holes have over the M4
  screws. `[fits]` is set to the machined values and none is used;
- edges: every outside edge and every hole's mouth has a 0.5mm chamfer.

The standard (working-to-a-standard, which no build lists): VESA MIS-D, 100 x
100mm, M4 (FDMI). The skill has no VESA table: the 100mm square is the user's
(given), the M4 screw is the usual one for a 100mm pattern (assumed), and the
hole is `clearance(M4)`, 4.5mm.
"""
from aicad import (
    M4, Assembly, Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, gap, joint,
    min_wall, mm, no_interference,
)

# the standard's and the user's numbers
VESA = 100 * mm  # VESA MIS-D, the square pattern the user gave
G = 9.81  # m/s2
MONITOR_KG = 4.0  # the user's "about 4kg"
YIELD_6061_T6 = 240.0  # MPa, typical minimum yield of 6061-T6
WOOD_SCREW_PULLOUT_N = 250.0  # N, assumed (conservative): one 5mm wood screw, 12mm deep in 18mm plywood
VESA_SCREW_LEN = 14 * mm  # the M4 cap screws (bought in): 6mm of stem and 8mm into the monitor
MONITOR_THREAD = 10 * mm  # the depth of the monitor's M4 holes (assumed, typical)
SAFETY = 5.0  # assumed: each fixing carries 5 times its share

# a 5 x 20mm wood screw: the catalog has no wood screw, so its hole is a custom Bolt's clearance
WOOD_5X20 = Bolt(name="WOOD_5X20", d=5 * mm, head_d=9.5 * mm, head_h=3.5 * mm, nut_af=8 * mm, nut_h=4 * mm,
                 clearances={"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})


class VesaBracket(Part):
    process = "cnc"
    material = "aluminium_6061"

    width: Length = 130 * mm  # across (x): the pattern's 100mm and 15mm of edge each side
    stem_t: Length = 6 * mm  # the stem's thickness (y)
    flange_t: Length = 8 * mm  # the flange's thickness (z)
    depth: Length = 80 * mm  # the flange's depth from the stem's front face (y)
    drop: Length = 255 * mm  # the stem's height under the flange's top (z)
    vesa_drop: Length = 182.5 * mm  # the pattern's centre below the shelf: 20mm clear + half the 325mm panel
    fillet: Length = 6 * mm  # the inside corner: a 12mm ball-end mill's radius
    front_row: Length = 20 * mm  # the front screw row's distance from the stem's front face (y)
    rear_row: Length = 60 * mm
    screw_x: Length = 45 * mm  # the screws' distance from the middle, each side
    com: Length = 50 * mm  # the monitor's centre of gravity in front of the stem (assumed)
    cutter: Length = 12 * mm  # the ball-end mill that rounds the corner
    chamfer: Length = 0.5 * mm  # the edge break
    stock_w: Length = 130 * mm  # the bar's section: the part's width and depth are the bar's own, not machined
    stock_d: Length = 80 * mm
    stock_h: Length = 280 * mm  # cut long: 12.5mm tabs each end to clamp, then faced
    screw: Bolt = WOOD_5X20
    vesa_bolt: Bolt = M4

    def outline(self):
        """The L in the y-z plane (u = y, v = z): the flange's top at z = 0, the stem under it."""
        return (Sketch.path(start=(0 * mm, -self.drop))
                .line_to((self.stem_t, -self.drop), key="stem_bottom")
                .line_to((self.stem_t, -self.flange_t), key="stem_back").fillet(self.fillet)
                .line_to((self.depth, -self.flange_t), key="flange_under")
                .line_to((self.depth, 0 * mm), key="flange_end")
                .line_to((0 * mm, 0 * mm), key="shelf")
                .close(key="front"))

    def screw_rows(self):
        return (self.front_row, self.rear_row)

    def build(self):
        # drawn on a plane square to x (n +x, u +y, v +z: `aicad help frames`) at the -x end, extruded along +x
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(self.outline().on(self.side_plane), self.width)
        # the VESA pattern through the stem, from its front face: u +x, v +z, at the face's centre
        mid = -self.drop / 2  # the front face's centre height
        vz = -self.vesa_drop - mid
        pattern = [(u, vz + v) for u in (-VESA / 2, VESA / 2) for v in (-VESA / 2, VESA / 2)]
        self.vesa_holes = Holes(clearance(self.vesa_bolt), at=pattern).through(self.profile.side["front"])
        # the wood screws up through the flange, from its top: u +x, v +y, at the face's centre
        cy = self.depth / 2
        xs = (-self.screw_x, self.screw_x)
        holes = [(x, y - cy) for y in self.screw_rows() for x in xs]
        self.screw_holes = Holes(clearance(self.screw), at=holes).through(self.profile.side["shelf"])
        # every outside edge broken: the corners of the L's outline, then the two x end faces' outlines
        c = self.chamfer
        side = self.profile.side
        self.edge_front_bottom = Chamfer(c, edges_between=(side["front"], side["stem_bottom"]))
        self.edge_back_bottom = Chamfer(c, edges_between=(side["stem_bottom"], side["stem_back"]))
        self.edge_flange_under = Chamfer(c, edges_between=(side["flange_under"], side["flange_end"]))
        self.edge_flange_end = Chamfer(c, edges_between=(side["flange_end"], side["shelf"]))
        self.edge_flange_top = Chamfer(c, edges_between=(side["shelf"], side["front"]))
        # and each hole's mouth, both ends
        self.mouth_vesa_front = Chamfer(c, edges_between=(side["front"], self.vesa_holes.wall))
        self.mouth_vesa_back = Chamfer(c, edges_between=(side["stem_back"], self.vesa_holes.wall))
        self.mouth_screw_top = Chamfer(c, edges_between=(side["shelf"], self.screw_holes.wall))
        self.mouth_screw_under = Chamfer(c, edges_between=(side["flange_under"], self.screw_holes.wall))
        self.edge_ends = Chamfer(c, edges_of=self.profile.start)
        self.edge_ends_far = Chamfer(c, edges_of=self.profile.end)
        self.port("shelf", self.profile.side["shelf"], load="up")
        self.port("fixings", self.screw_holes, hardware=self.screw)
        self.allow("load-on-brace", on=self.shelf, reason=(
            "a genuine misfire: this bracket hangs from its screws by design (the shelf is above the flange, so the "
            "force the shelf puts on the flange is up, out of its top face); there is no brace above it"))
        self.port("monitor", self.profile.side["front"], load="down")
        self.port("vesa", self.vesa_holes, hardware=self.vesa_bolt)

    def fixing_share(self):
        """Each front wood screw's share of the monitor's weight, in newtons. The flange pivots on its rear edge; only
        the front row is counted as holding (the rear row, near the pivot, adds little): T x (depth - row) =
        W x (depth + com), shared by the row's two screws."""
        w = MONITOR_KG * G
        return w * (self.depth + self.com) / (self.depth - self.front_row) / 2

    def corner_stress(self):
        """The bending stress in the stem at the corner, in MPa: the weight times its lever, over the stem's section."""
        w = MONITOR_KG * G
        return 6 * w * (self.com + self.stem_t / 2) / mm / (self.width / mm * (self.stem_t / mm) ** 2)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("the bar holds the part: its 130 x 80mm section as it is, and its 280mm length (255mm and 2.5mm or more "
                    "each end to face; the rest is the clamping tabs)",
                    self.width <= self.stock_w and self.depth <= self.stock_d and
                    self.drop + 5 * mm <= self.stock_h)
        yield check("the step is under 4 times its narrowest width deep (74mm in 130mm, open)",
                    self.depth - self.stem_t <= 4 * min(self.width, self.drop - self.flange_t))
        yield check("every hole is under 4 times its diameter deep (the VESA holes through the stem, the screw holes "
                    "through the flange)",
                    self.stem_t <= 4 * clearance(self.vesa_bolt) and self.flange_t <= 4 * clearance(self.screw))
        yield check("the inside corner's fillet is the 12mm ball-end mill's radius (floor corner, as the cutter leaves it)",
                    self.fillet >= self.cutter / 2)
        yield check("each front wood screw holds 5 times its share of the monitor's weight (5mm x 12mm deep in plywood: "
                    "250N, assumed)", self.fixing_share() * SAFETY <= WOOD_SCREW_PULLOUT_N)
        yield check("the corner's bending stress is under a fifth of 6061-T6's 240MPa yield",
                    self.corner_stress() * SAFETY <= YIELD_6061_T6)
        yield check("the VESA holes keep 1.5 holes' diameter of metal to every edge (typical)",
                    self.width / 2 - VESA / 2 - clearance(self.vesa_bolt) / 2 >= 1.5 * clearance(self.vesa_bolt) and
                    self.drop - self.vesa_drop - VESA / 2 - clearance(self.vesa_bolt) / 2 >= 1.5 * clearance(self.vesa_bolt))
        yield check("the screw holes keep 1.5 holes' diameter of metal to every flange edge (typical)",
                    self.width / 2 - self.screw_x - clearance(self.screw) / 2 >= 1.5 * clearance(self.screw) and
                    self.depth - self.rear_row - clearance(self.screw) / 2 >= 1.5 * clearance(self.screw))
        yield check("the screw heads clear the inside corner's fillet (head seats on the flat underside)",
                    self.front_row - self.screw.head_d / 2 >= self.stem_t + self.fillet)
        yield check("the M4 screws take 8mm to 10mm of the monitor's thread (M4 x 14 through the stem, 10mm threads: "
                    "2 diameters, and no bottoming; assumed)",
                    8 * mm <= VESA_SCREW_LEN - self.stem_t <= MONITOR_THREAD)


class Monitor(Part):
    """The 24-inch monitor, as a block of its weight: 540 x 50 x 325mm, 4kg, its M4
    threads 10mm deep (assumed, typical) on a 100mm square at the middle of its back."""

    process = "none"  # bought in
    material = "monitor"

    def build(self):
        self.body = Box(540 * mm, 50 * mm, 325 * mm)
        pattern = [(u, v) for u in (-VESA / 2, VESA / 2) for v in (-VESA / 2, VESA / 2)]
        self.threads = Holes(M4.d - 0.7 * mm, MONITOR_THREAD, at=pattern).through(self.body.back)
        self.port("vesa", self.threads, hardware=M4)
        self.port("top", self.body.top)


class Shelf(Part):
    """The 18mm plywood shelf above the desk, 800mm long and 250mm deep: context, where the bracket goes."""

    process = "none"
    material = "plywood"
    thick: Length = 18 * mm  # given
    depth: Length = 250 * mm  # assumed

    def build(self):
        self.body = Box(800 * mm, self.depth, self.thick)
        self.port("underside", self.body.bottom)
        self.port("front", self.body.front)


class UnderShelf(Assembly):
    setback: Length = 20 * mm  # the stem's front face behind the shelf's front edge (assumed)
    top_gap: Length = 20 * mm  # the monitor's top under the shelf (assumed: room to lift it on)
    screw_len: Length = 20 * mm  # the wood screws (bought in)
    tip_wall: Length = 4 * mm  # the plywood left over a screw's tip (typical)

    def bracket_part(self):
        return VesaBracket()

    def build(self):
        self.shelf = Shelf()
        self.bracket = self.bracket_part()
        self.monitor = Monitor()
        # the stem's front face `setback` behind the shelf's front edge, the flange on the underside:
        # the flange's centre is half its depth behind the stem, the shelf's centre half its depth behind the edge
        back = self.setback + self.bracket.depth / 2 - self.shelf.depth / 2
        joint(self.shelf.underside, self.bracket.shelf, offset=(0 * mm, back, 0 * mm))
        joint(self.bracket.vesa, self.monitor.vesa, turn=0 * deg)

    def checks(self):
        yield gap(self.shelf.underside, self.bracket.shelf, at_most=0.01 * mm)  # the flange is against the shelf
        yield gap(self.shelf.front, self.bracket.monitor, at_least=self.setback - 0.5 * mm,
                  at_most=self.setback + 0.5 * mm)  # the stem is set back from the edge
        yield gap(self.monitor.top, self.shelf.underside, at_least=self.top_gap - 0.5 * mm)  # the monitor clears it
        yield no_interference(self.bracket, self.shelf)
        yield no_interference(self.monitor, self.bracket)
        yield check("the wood screws stop 4mm or more short of the shelf's top: 20mm less the flange, in 18mm",
                    self.screw_len - self.bracket.flange_t <= self.shelf.thick - self.tip_wall)
        yield check("the screws take at least 10mm of the plywood (12mm in a 5mm screw is 2.4 diameters)",
                    self.screw_len - self.bracket.flange_t >= 10 * mm)


__main_part__ = UnderShelf
