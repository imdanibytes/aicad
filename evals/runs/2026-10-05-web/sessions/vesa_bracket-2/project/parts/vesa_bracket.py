"""A VESA bracket: it hangs a 24-inch monitor under an 18mm plywood shelf.

Intake (given = from the user, assumed = the conventional answer):
- purpose: hang a 24-inch monitor under the shelf above the desk, instead of its stand (given);
- what it carries: the monitor, about 4kg, hanging by its four VESA 100 x 100mm holes on the back (given); its
  weight acts about 50mm in front of the holes (assumed: a 24-inch panel without its stand is about 50mm deep, so the
  centre of mass is taken at its whole depth, the worst case);
- how safe: safe hanging there every day (given); taken as the weight carried at 3 times by the whole joint, as
  mounts are strength-tested (assumed, source in SAFETY below), with the wood screws at one fifth of the plywood's
  average ultimate withdrawal load at that 3 times (assumed, source below);
- the shelf: 18mm plywood (given); sound, fixed to its wall for far more than the monitor, and the monitor's whole
  depth fits under it (assumed); the shelf's underside is reachable to screw to, from below (assumed);
- the monitor: a 24-inch panel about 539 x 314 x 50mm, its VESA MIS-D 100 pattern centred on its back, 20mm of air
  between its top edge and the shelf (assumed; the VESA drop below is sized for that: change `vesa_top` for a
  monitor whose pattern sits elsewhere);
- how it is made: machined aluminium 6061 (given), on a CNC mill (assumed: 3-axis, a vice); one piece;
- plain or fancy: plain and functional, nothing decorative (assumed);
- must it come apart: the bracket stays on the shelf, the monitor comes off by four M4 screws (assumed).

Options considered:
1. a plain L: a vertical plate carrying the VESA holes and a flange along the shelf's underside, the inside corner
   rounded (`options/plain_l.py`);
2. the same L with two cheeks, one at each side of the corner, standing on the flange's underside and against the
   plate's back, with their inside corners rounded (chosen);
3. a flat plate bolted up under the shelf with the monitor hanging from a hook or a French cleat: it comes off with a
   knock, so it is not safe hanging every day (the user), and it is not modelled.
Chosen: 2. `aicad compare parts/vesa_bracket.py --option "plain options/plain_l.py"` puts them side by side: both
build with every check passing (23 of 23 with the cheeks, 21 of 21 plain) and no lint, the same 117 x 50 x 236.5mm; the bracket is 647g with the cheeks and 558g plain
(the whole assembly, with the shelf and monitor stand-ins, 6591g and 6502g). The cheeks cost 89g (16%) and one more pocket
corner, and make the corner, where the monitor's weight and its 50mm lever meet, a boxed section: about 80 times the
plate's stiffness there (a `check()` below). The hand check of `bending at the plate's corner` shows the plain L is already
far under the metal's yield, so the cheeks are for stiffness and for margin on the unknown (a knocked monitor), not for a
stress the numbers need; the limit of this joint is the wood screws in the plywood, and the cheeks do not change that. I
chose the cheeks because the brace is the convention for a bracket under load and 89g is nothing here.

Pieces (each declares its process and material; the Assembly places them):
- `Bracket`: the machined piece, 6061-T651 aluminium, CNC; fixed to the monitor by four M4 screws through its VESA
  holes, and to the shelf by four wood screws up through its flange;
- `Monitor`: a block standing in for the bought-in 24-inch panel (process none, a stand-in material whose density
  makes it the given 4kg), with four tapped M4 holes in the VESA pattern;
- `Shelf`: a plywood board standing in for the user's shelf (process none, plywood), not made by us.

Bill of materials, bought in:
- 4 x M4 x 16 ISO 4762 socket-head cap screws, A2 stainless, with 4 x M4 ISO 7089 washers (9mm across, 0.8mm thick),
  through the bracket into the monitor's M4 holes: 6mm plate + 0.8mm washer + 9.2mm of thread in the monitor, between
  the 7.4mm the VESA MIS-D table gives (screw length excluding the bracket) and the 10mm clearance depth it allows;
  medium-strength thread-locker on them;
- 4 x 5 x 20mm pan-head wood screws (Pozidriv), zinc-plated or A2, up through the bracket's flange into the shelf: 8mm
  of flange + 12mm of thread in the 18mm plywood, 6mm of plywood left above the tips; the shelf is drilled 3.5mm
  (70% of the 5mm screw) by 14mm, from below, through the bracket's holes as a guide;
- the shelf itself and the monitor are the user's.

Why wood screws and not through-bolts: the shelf's top is usually covered, and the load check below shows each screw
is loaded at about a seventeenth of what 12mm of thread holds in plywood. A shelf whose top is clear would take M6
bolts and washers instead, a stronger joint than this one needs.

Machining (machining-parts), rule by rule:
- stock: a block of 6061-T651 plate, 50mm thick, cut 127 x 250mm. The 50mm is the part's depth, so the VESA face (the
  plate's front) and the flange's rear are the plate's own faces and are not machined; 127mm is the part's 117mm plus a
  5mm margin each side for the vice, and the 250mm is the part's 236.5mm plus 13.5mm. A `check()` holds the sizes in it.
- setups, two: the datum is the plate's front face (the VESA face, y = 0), in both.
  1. The block stands on its bottom end on parallels, gripped by its two big faces (front and rear, 50mm apart, both
     the plate's own faces: no feature is cut in them). The cutter comes from the top end, the flange's top face: the
     four 5.5mm wood-screw holes, drilled to 10mm (the flange is 8mm; the 2mm over is in the pocket's air, cut next).
  2. The block lies on its front face (the datum) on parallels, gripped by its two long sides, the 5mm margins; the
     cutter comes from the back: the 44mm pocket that leaves the 6mm plate, the flange and the two cheeks, the four
     5mm VESA holes through the plate, the outline profiled to 117mm last (two 5mm tabs are left on the margin at the
     bottom end and sawn off), and the edges broken. No hole is cut through a clamped face.
  Nothing is cut under an overhang: the flange's underside is the ceiling of the pocket, reached by the cutter from
  the back; the wood screws are pan-head and sit on the underside (no countersink: a cutter cannot reach it).
- inside corners: the pocket is cut with a 12mm end mill (radius 6mm). Its two vertical inside corners (cheek wall to
  the flange's underside) are 15mm round: 2.5 times the cutter radius and more than a third of the pocket's 44mm depth
  (14.7mm). Its floor corners are rounded 6mm with the cutter's full-radius ball end, which leaves them so.
- pocket depth: 44mm against a narrowest width of 101mm (the channel between the cheeks); the drilled holes are 10mm and
  6mm deep against 5.5mm and 5mm (under twice their diameter).
- walls: the thinnest is the 6mm plate and the 8mm cheeks, over 0.8mm in metal.
- holes: the VESA holes are 5mm: the VESA standard's own figure for a bracket hole, to take the +-0.25mm both the monitor
  and the bracket may be off by; the wood screws' holes are the ISO 273 medium 5.5mm for a 5mm screw. No tapped holes
  in the bracket (the monitor's are tapped, M4 x 0.7, ISO 261; its 3.3mm tap drill is in `Monitor`).
- heads: the M4 caps sit on 0.8mm washers on the plate's back, proud (the plate is 6mm thick, a counterbore leaves under
  3mm of plate); the wood screws' heads sit on the flange's underside, proud. Nothing must sit flush.
- tolerances: none tighter than the shop's default (about +-0.1mm). The 117mm is the VESA clearance area, a size, not a
  fit; the VESA pattern is 100 +- 0.1mm and the 5mm holes absorb the standard's +-0.25mm. `[fits]` is set to a machined
  project's (clearance 0mm) and no `fit()` is used.
- edges: the outside edges are broken 0.5mm: the VESA face's four, the flange's top and rear, the plate's sides and bottom
  end, and the screw-head side of the VESA holes. Two short edges (the cheeks' bottom faces against the sides) and the
  VESA holes' mouths on the monitor face are left to the drawing's general note, break all sharp edges: aicad refused
  their chamfers (`feature-failed` / `bad-port`, see the report).
- standard: VESA FDMI MIS-D 100 (the 100 x 100mm pattern, M4 screws, 5mm bracket holes, the 8.5mm clearance beyond the
  holes, the screw length), taken from the sources at each constant.

Where this departs from a skill's convention, and why:
- mounting-and-bracing is written for a shelf bracket whose arm carries a shelf; here the flange hangs from a shelf and
  carries nothing on its top: the load is the monitor's weight pulling the flange's screws out of the plywood. So the
  `arm-under-shelf`, `arm-length`, `hanging` and `print-orientation` items do not apply, and `brace-below` becomes the
  cheeks (answered in the report). The shelf port is the flange's top face loaded `"down"` (the shelf presses down on
  it where the flange clamps up against it); the pull of the screws is on the hole pattern, which takes no load=.
- machining-parts asks for a countersunk head where one must sit flush; none must, and a countersink under the flange
  cannot be cut (see setups), so the wood screws are pan-head.

Sources of the numbers (the page beside each constant below):
- VESA FDMI MIS-D 100: https://en.wikipedia.org/wiki/VESA_mount
- a 24-inch panel without stand, 538.64 x 314.23 x 50.03mm, VESA 100 x 100, 3.12kg (Dell Pro 24 Plus P2425H):
  https://www.dell.com/en-us/shop/dell-pro-24-plus-monitor-p2425h-without-stand/apd/210-bmgj/monitors-monitor-accessories
- APA Technical Note E830, Fastener Loads for Plywood - Screws, Table 3 (average ultimate withdrawal loads, not design
  values) and its traditional factor of safety of 5: https://files.engineering.com/files/3225d882-23a3-409b-a309-bd00274857cf/E830.pdf
- strength-tested at 3 times the rated load, as a shelf/ceiling monitor mount is sold: https://vivo-us.com/products/mount-m-fd27
- 6061-T6 yield strength 276MPa: https://en.wikipedia.org/wiki/6061_aluminium_alloy"""
from aicad import (M4, Assembly, Bolt, Box, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance,
                   deg, gap, joint, min_wall, mm, no_interference)

G = 9.81  # m/s^2
MONITOR_KG = 4.0  # the user's monitor (given)
# Safety, from two sources: a ceiling/shelf mount is strength-tested at 3 times its rated load (VIVO, the page in the
# docstring), and APA E830 gives average ultimate loads, not design values, and a traditional factor of safety of 5.
TEST_FACTOR = 3
WOOD_FACTOR = 5
LEVER = 50.0  # mm: the monitor's centre of mass in front of the VESA plane; a 24-inch panel is 50.03mm deep (Dell page)
YIELD_6061_T6 = 276.0  # MPa (Wikipedia, 6061 aluminium alloy)

# VESA FDMI MIS-D 100 (https://en.wikipedia.org/wiki/VESA_mount): M4 screws, a 100 x 100mm pattern, bracket holes 5mm
# across, the clearance area's sides at least 8.5mm beyond the hole centres, screw length 7.4mm plus the bracket.
VESA_PITCH = 100 * mm
VESA_EDGE = 8.5 * mm
VESA_SCREW_MIN = 7.4 * mm
VESA_DEPTH_MAX = 10 * mm  # the standard's maximum clearance depth
VESA_M4 = Bolt(name="M4_VESA", d=4 * mm, head_d=7 * mm, head_h=4 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
               clearances={"close": 5 * mm, "normal": 5 * mm, "loose": 5 * mm})  # the standard's 5mm bracket hole
# The wood screw: 5mm, pan head about 9.5mm across (a 5 x 20mm Pozidriv pan-head), clearance hole ISO 273 medium 5.5mm.
WOOD5 = Bolt(name="WOOD5", d=5 * mm, head_d=9.5 * mm, head_h=3.5 * mm, nut_af=8 * mm, nut_h=4 * mm,
             clearances={"close": 5.5 * mm, "normal": 5.5 * mm, "loose": 5.5 * mm})
WOOD_SCREW_LENGTH = 20 * mm
# APA E830 Table 3: a #10 screw (4.8mm, a 5mm metric one) 1/2 inch (12.7mm) deep in plywood: 275 lbf average ultimate.
WOOD_ULTIMATE_N_PER_12_7MM = 275 * 4.448
PLY = 18 * mm  # the shelf (given)
TAP_DRILL_M4 = M4.d - 0.7 * mm  # ISO 261 coarse pitch 0.7mm


class Bracket(Part):
    """The machined piece, modelled as it hangs: z up, the plate in x-z with its front face (the VESA face, the datum)
    at y = -depth/2, the flange along y at the top, x across."""

    process = "cnc"
    material = "aluminium_6061"

    width: Length = 117 * mm  # the VESA clearance area: 100 + 2 x 8.5mm
    depth: Length = 50 * mm  # the plate stock's thickness; the flange's reach from the VESA face
    plate: Length = 6 * mm
    flange: Length = 8 * mm
    cheek_t: Length = 8 * mm
    cheek_h: Length = 40 * mm  # down the plate from the flange's underside
    vesa_top: Length = 120 * mm  # the flange's underside to the VESA pattern's top row (assumed monitor, see above)
    pocket_corner: Length = 15 * mm  # the cheeks' vertical inside corners
    floor_corner: Length = 6 * mm  # the pocket floor's rounding: the 12mm cutter's full-radius ball end
    cutter: Length = 12 * mm  # the end mill for the pocket
    row_front: Length = 26 * mm  # the wood screws' rows, measured from the VESA face
    row_rear: Length = 38 * mm
    screw_x: Length = 30 * mm  # the screws' distance from the middle, each side
    driver: Length = 12 * mm  # the radius a screwdriver's handle needs round a screw: a 24mm handle
    edge_break: Length = 0.5 * mm
    hole_depth: Length = 10 * mm  # the wood-screw holes, drilled in stock before the pocket is cut
    cheeks = True  # the option `options/plain_l.py` turns this off

    @property
    def height(self):
        return self.flange + self.vesa_top + VESA_PITCH + VESA_EDGE

    def build(self):
        h, d, w = self.height, self.depth, self.width
        self.block = Box(w, d, h)  # the stock, cut to the part's outline
        self.edge_front = Chamfer(self.edge_break, edges_of=self.block.front)  # the VESA face's four edges
        # setup 1: the wood-screw holes, from the flange's top (top face: n +z, u +x, v +y, from its centre)
        rows = [self.row_front - d / 2, self.row_rear - d / 2]
        self.wood_holes = Holes(clearance(WOOD5), self.hole_depth, at=[(sx, y) for y in rows
                                                                       for sx in (-self.screw_x, self.screw_x)]
                                ).through(self.block.top)
        # setup 2: the pocket from the back (back face: n +y, u -x, v +z, from its centre)
        a = w / 2 + 5 * mm  # the pocket runs out past the part's sides, into the margin
        vf = h / 2 - self.flange  # the flange's underside, from the face's centre
        vb = -h / 2 - 5 * mm
        if self.cheeks:
            ci = w / 2 - self.cheek_t
            vc = vf - self.cheek_h
            outline = (Sketch.path(start=(-a, vb)).line_to((a, vb), key="open_bottom")
                       .line_to((a, vc), key="open_right").line_to((ci, vc), key="cheek_r_bottom")
                       .line_to((ci, vf), key="cheek_r").fillet(self.pocket_corner)
                       .line_to((-ci, vf), key="under").fillet(self.pocket_corner)
                       .line_to((-ci, vc), key="cheek_l").line_to((-a, vc), key="cheek_l_bottom")
                       .close(key="open_left"))
        else:
            outline = (Sketch.path(start=(-a, vb)).line_to((a, vb), key="open_bottom")
                       .line_to((a, vf), key="open_right").line_to((-a, vf), key="under")
                       .close(key="open_left"))
        self.pocket = Extrude(outline.on(self.block.back), d - self.plate, cut=True)
        self.corner = Fillet(self.floor_corner, edges_between=(self.pocket.end, self.pocket.side))
        # the four VESA holes through the plate (front face: n -y, u +x, v +z, from its centre)
        centre = VESA_EDGE + VESA_PITCH / 2 - h / 2
        half = VESA_PITCH / 2
        self.vesa_holes = Holes(clearance(VESA_M4), at=[(sx, centre + sz) for sx in (-half, half)
                                                         for sz in (-half, half)]).through(self.block.front)
        self.vesa_mouths = Chamfer(self.edge_break, edges_between=(self.pocket.end, self.vesa_holes.wall))  # the screw-head side
        # break every other outside edge 0.5mm
        self.edge_top = Chamfer(self.edge_break, edges_of=self.block.top)
        self.edge_back = Chamfer(self.edge_break, edges_of=self.block.back)
        self.edge_left_end = Chamfer(self.edge_break, edges_between=(self.block.left, self.block.bottom))
        self.edge_right_end = Chamfer(self.edge_break, edges_between=(self.block.right, self.block.bottom))
        self.edge_left_back = Chamfer(self.edge_break, edges_between=(self.block.left, self.pocket.end))
        self.edge_right_back = Chamfer(self.edge_break, edges_between=(self.block.right, self.pocket.end))
        self.edge_end_back = Chamfer(self.edge_break, edges_between=(self.block.bottom, self.pocket.end))
        self.port("vesa", self.vesa_holes, face=self.block.front, hardware=M4)  # the monitor's screws
        self.port("vesa_face", self.block.front, load="down")  # the monitor hangs from this face, along it
        self.port("fixings", self.wood_holes, face=self.block.top, hardware=WOOD5)  # the shelf's screws
        self.port("shelf", self.block.top, load="down")  # the shelf presses down on the flange where it clamps up

    # --- the hand calculations the checks use ---
    def screw_tensions(self, factor=1):
        """The tension in one wood screw of the front row and of the rear row, N, for the monitor's weight times
        `factor`: the flange turns about its rear edge (it presses on the plywood there), so each screw's pull is in
        proportion to its distance from that edge, and the weight's moment about the edge, W x (depth + lever), is
        shared by the four."""
        d = self.depth / mm
        arms = [d - self.row_front / mm, d - self.row_rear / mm]
        weight = MONITOR_KG * G * factor
        moment = weight * (d + LEVER)
        k = moment / (2 * sum(a * a for a in arms))
        return [k * a for a in arms]

    def corner_stress(self, factor=1):
        """The bending stress at the plate's corner, MPa, ignoring the cheeks and the fillet: the weight times
        `factor`, acting LEVER + half the plate in front of the plate's middle, on the plate's section."""
        weight = MONITOR_KG * G * factor
        moment = weight * (LEVER + self.plate / mm / 2)
        return 6 * moment / (self.width / mm * (self.plate / mm) ** 2) + weight / (self.width / mm * self.plate / mm)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        penetration = WOOD_SCREW_LENGTH - self.flange
        capacity = WOOD_ULTIMATE_N_PER_12_7MM * (penetration / mm) / 12.7
        worst = max(self.screw_tensions())
        yield check("the VESA pattern is MIS-D 100: the holes 100 x 100mm, the plate no wider than the clearance area",
                    self.width >= VESA_PITCH + 2 * VESA_EDGE and self.width <= VESA_PITCH + 2 * VESA_EDGE + 0.5 * mm)
        yield check("each VESA hole is 1.5 hole diameters or more from the plate's side (typical)",
                    (self.width - VESA_PITCH) / 2 >= 1.5 * clearance(VESA_M4))
        yield check("M4 x 16 screw: the bracket, a 0.8mm washer and 7.4mm to 10mm of thread in the monitor (VESA MIS-D)",
                    VESA_SCREW_MIN <= 16 * mm - self.plate - 0.8 * mm <= VESA_DEPTH_MAX)
        yield check("the wood screws take 10mm or more of thread and leave 3mm or more of the 18mm shelf unpierced",
                    10 * mm <= penetration <= PLY - 3 * mm)
        yield check("the 3 x weight, shared by the screws by their lever on the flange's rear edge, is 1/5 of the "
                    "plywood's average ultimate withdrawal (APA E830) or less, at the worst screw",
                    worst * TEST_FACTOR * WOOD_FACTOR <= capacity)
        yield check("the flange presses on the shelf at its rear edge (the screws together carry more than the weight)",
                    2 * sum(self.screw_tensions()) > MONITOR_KG * G)
        yield check("bending at the plate's corner at 3 x weight, without the cheeks or the fillet, is under a third of "
                    "6061-T6 yield (276MPa)", self.corner_stress(TEST_FACTOR) <= YIELD_6061_T6 / 3)
        if self.cheeks:
            yield check("the cheeks stiffen the corner: the section's second moment about x there is 10 times the plate's "
                        "alone or more",
                        2 * self.cheek_t / mm * (self.depth / mm) ** 3 / 12
                        >= 10 * self.width / mm * (self.plate / mm) ** 3 / 12)
            yield check("the cheeks are below the flange and meet it along more than half its depth (brace-below, typical)",
                        self.depth - self.plate >= self.depth / 2)
        yield check("the front screws clear the plate and its corner fillet for a screwdriver's handle",
                    self.row_front - self.driver >= self.plate + self.floor_corner)
        yield check("the wood screws are 1.5 hole diameters or more from the flange's rear edge, and in from the cheeks",
                    self.depth - self.row_rear >= 1.5 * clearance(WOOD5)
                    and self.width / 2 - self.cheek_t - self.screw_x >= self.driver)
        yield check("the pocket's vertical inside corners are 1.3 times the cutter's radius or more, and a third of the "
                    "pocket's depth or more (typical)",
                    self.pocket_corner >= 1.3 * self.cutter / 2 and self.pocket_corner >= (self.depth - self.plate) / 3)
        yield check("the pocket's floor corners are the cutter's radius (a full-radius ball end)",
                    self.floor_corner <= self.cutter / 2)
        yield check("the pocket is 4 times its narrowest width deep or less (typical)",
                    (self.depth - self.plate) <= 4 * (self.width - 2 * self.cheek_t))
        yield check("every drilled hole is 4 diameters deep or less (typical)",
                    self.hole_depth <= 4 * clearance(WOOD5) and self.plate <= 4 * clearance(VESA_M4))
        yield check("the part is cut from a 50mm plate block 127 x 250mm, 5mm of margin a side in the vice",
                    self.depth == 50 * mm and self.width + 10 * mm <= 127 * mm and self.height <= 250 * mm)


class Monitor(Part):
    """A 24-inch panel without its stand, as a block: what the bracket carries. Its VESA pattern is centred on its
    back (the VESA 'C' interface). Bought in."""

    process = "none"
    material = "monitor"  # a stand-in whose density makes the block the given 4kg (project.toml)
    width: Length = 538.64 * mm  # Dell Pro 24 Plus P2425H without stand (the page in the docstring)
    height: Length = 314.23 * mm
    depth: Length = 50.03 * mm

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        half = VESA_PITCH / 2  # M4 x 0.7, tapped 10mm deep (the standard's depth): 3.3mm tap drill
        self.holes = Holes(TAP_DRILL_M4, VESA_DEPTH_MAX, at=[(sx, sz) for sx in (-half, half) for sz in (-half, half)]
                           ).through(self.body.back)
        self.port("vesa", self.holes, face=self.body.back, hardware=M4)
        self.port("back", self.body.back, load="up")  # the bracket holds it up, along the face
        self.port("top", self.body.top)


class Shelf(Part):
    """The user's 18mm plywood shelf, as a board: what the bracket hangs from. Not made by us."""

    process = "none"
    material = "plywood"
    width: Length = 600 * mm
    depth: Length = 300 * mm
    thickness: Length = PLY  # given

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.port("underside", self.board.bottom, load="up")  # the flange pushes up on it, where it clamps


class VesaShelfMount(Assembly):
    """The bracket under the shelf, the monitor on it."""

    bracket_part = Bracket
    shelf_back: Length = 100 * mm  # the shelf's rear edge behind the flange's rear face (the wall is there)

    def build(self):
        self.bracket = self.bracket_part()
        self.monitor = Monitor()
        self.shelf = Shelf()
        joint(self.bracket.vesa, self.monitor.vesa, turn=0 * deg)  # the square pattern fits at 0 or 90deg: upright
        # the shelf's underside on the flange's top; the shelf's middle lies (depth/2 - shelf_back - depth_flange/2)
        # in front of the flange's middle
        joint(self.bracket.shelf, self.shelf.underside,
              offset=(0 * mm, self.bracket.depth / 2 + self.shelf_back - self.shelf.depth / 2, 0 * mm))
        # the loads as mounted, in the assembly's axes (the bracket is upright, as modelled)
        self.port("hung_from_shelf", self.bracket.shelf, load="down")
        self.port("monitor_hangs", self.bracket.vesa_face, load="down")

    def checks(self):
        yield gap(self.bracket.vesa_face, self.monitor.back, at_most=0.01 * mm,
                  name="the monitor's back sits on the VESA face")
        yield gap(self.bracket.shelf, self.shelf.underside, at_most=0.01 * mm,
                  name="the flange's top sits against the shelf's underside")
        yield no_interference(self.monitor, self.bracket)
        yield no_interference(self.shelf, self.bracket)
        yield no_interference(self.monitor, self.shelf)
        yield gap(self.shelf.underside, self.monitor.top, at_least=15 * mm, at_most=30 * mm,
                  name="the monitor's top is 15 to 30mm under the shelf (assumed 20mm)")


__main_part__ = VesaShelfMount
