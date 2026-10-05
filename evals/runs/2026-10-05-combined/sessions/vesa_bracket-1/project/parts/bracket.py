"""The VESA bracket itself: one machined piece of 6061 aluminium. A vertical
web carries the monitor on a VESA 100 x 100 pattern; a horizontal flange is
screwed up into the shelf. (The whole object, its intake and its options, is
in parts/vesa_bracket.py; this file is the part, for machining.)

Standard it mates with: VESA FDMI (MIS-D), 100 x 100mm, four M4 holes. The
skills and the catalog hold no VESA table, so the values are typical, from the
VESA FDMI standard as the maker's datasheets repeat it: the 100mm pitch and M4
are the standard's; the screw length (plate plus about 8 to 10mm of thread in
the monitor) is typical.

Stock (machining-parts, stock): 6061 flat bar 127 x 63.5mm (5 x 2.5in, a
stock size, typical), sawn 285mm long. The bar's width is the part's width and
its 63.5mm is the flange's depth plus 3.5mm to face off; 20mm of the length is
a foot to clamp, 5mm is faced off the flange top. The part's front face (the
monitor face) and its two side faces are the bar's own faces, not machined.
`parts/in_stock.py` puts the bracket in the bar and checks each face's gap to the bar's.

Setups (machining-parts, setups), two, from the +y side and the +z side only;
nothing is cut under an overhang:
1. The bar lies on its front face (the web's monitor face, the bar's own face,
   the datum for every depth in y) on parallels, held by toe clamps on the
   20mm foot, which is waste. Cutter down from +y: face the +y end to 60mm,
   mill the big pocket (everything behind the web and below the flange: the
   web is left 8mm, measured from the datum) with a 12mm ball-nose finishing
   pass, which leaves the 6mm corner radius where the web meets the flange;
   drill the four M4 clearance holes through the web. The flat web lies on the
   table over its whole face, so it does not chatter. No feature is cut in
   the foot the clamps hold.
2. The bar stands on its foot (its 127 x 63.5mm end, the datum for z) in a vice
   gripping the foot's two side faces (stock faces, no feature there); cutter
   down from +z: face the flange's top, drill the four 4.2mm tap drills
   through it, chamfer their entries, and break the top's edges. Then the foot
   is sawn off. The remaining edges are broken 0.5mm with a chamfer mill or a
   deburring tool.
- The pocket has no vertical inside corner: it is open at both sides and the
  bottom, so the only inside corner is the floor's (web to flange), the
  cutter's own radius, 6mm, and it is the corner the load bends at.
- Walls: web 8mm, flange 10mm, both far over 0.8mm.
- Holes: the M4 holes are ISO 273's clearance (4.5mm, [fits] clearance 0), the
  M5 holes the tap drill (5.0 less the 0.8mm pitch, 4.2mm), M5 x 0.8 named on
  the port; 10mm of thread is 2 times the screw's diameter, in the 1.5 to 2
  times aluminium wants. aicad has no threads: the thread is named here.
- Heads: no head must sit flush. The M4 heads sit on the web's back (the
  pocket floor), the M5 heads on washers on the shelf's top; no counterbore.
- Tolerances: everything at the shop's default, about +-0.1mm. The 100mm VESA
  pitch is held by the default too: an M4 screw in a 4.5mm hole floats 0.5mm,
  more than the shop's tolerance, so no tighter tolerance is needed. No fits.
- No brace (mounting-and-bracing, brace-below): the monitor's weight hangs
  along the web, in tension, not across an arm; the load that bends the corner
  is the monitor's weight times its centre's distance from the web, small
  (checked below at 5 times the weight), and the 6mm corner radius and the
  8mm web take it."""
from aicad import M4, M5, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm

# VESA FDMI (MIS-D): the pattern is 100 x 100mm, the screws M4 (typical source: the maker's datasheets, see above)
VESA_PITCH = 100 * mm
VESA_SCREW = M4
# the flange's four M5 holes: x either side of the middle, y from the web's front face (the shelf's screws)
FIX_X = 45 * mm
FIX_Y = (20 * mm, 48 * mm)
# loads (assumed): the monitor's 4kg (given) at 5 times (overhead, and bumped), its centre 50mm in front of the web
WEIGHT_N = 4 * 9.81
SAFETY = 5
CG_OFFSET = 50 * mm
KT = 2  # stress concentration at the corner fillet (typical)
FATIGUE_MPA = 95  # 6061-T6 fatigue limit, about 5e8 cycles (typical)
M5_PROOF_N = 8200  # M5 grade 8.8: 14.2mm2 stress area x 580MPa proof (ISO 898-1)
THREAD_PITCH = 0.8 * mm  # M5 coarse (ISO 261)
WASHER_T = 1.6 * mm  # ISO 7093 large washer for M5 (typical)


class Bracket(Part):
    process = "cnc"  # milled from bar
    material = "aluminium_6061"
    width: Length = 127 * mm  # across: the bar's width
    height: Length = 260 * mm  # the flange's top (the shelf) to the web's foot
    web: Length = 8 * mm  # the web's thickness, from the datum
    flange: Length = 10 * mm  # the flange's thickness
    depth: Length = 60 * mm  # the flange's length, from the web's front face
    corner: Length = 6 * mm  # the inside corner: the 12mm ball-nose's radius
    drop: Length = 195 * mm  # the flange's top (the shelf) to the VESA centre
    edge: Length = 0.5 * mm  # the edge breaks
    screw_len: Length = 30 * mm  # the M5 x 30 cap screws from the shelf's top
    shelf_t: Length = 18 * mm  # the plywood shelf (given)
    pocket_cutter: Length = 12 * mm  # the finishing pass's ball-nose
    screw: Bolt = M5  # into the flange, from the shelf's top
    monitor_screw: Bolt = VESA_SCREW  # into the monitor's tapped holes

    def build(self):
        # the profile is drawn in y (u) and z (v) on a plane square to x, then extruded along +x
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        under = self.height - self.flange
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.web, 0 * mm), key="foot")
            .line_to((self.web, under), key="back").fillet(self.corner)
            .line_to((self.depth, under), key="under")
            .line_to((self.depth, self.height), key="tip")
            .line_to((0 * mm, self.height), key="top")
            .close(key="front")
            .on(self.side_plane),
            self.width)
        front, top = self.profile.side["front"], self.profile.side["top"]
        # the monitor's four M4 holes: the front face's centre is at x 0, z height/2; u is +x, v is +z
        vc = self.height - self.drop - self.height / 2
        half = VESA_PITCH / 2
        vesa = [(u, vc + v) for u in (-half, half) for v in (-half, half)]
        self.vesa_holes = Holes(clearance(self.monitor_screw), at=vesa).through(front)
        # the flange's four tapped M5 holes: the top face's centre is at x 0, y depth/2; u is +x, v is +y
        fix = [(u, y - self.depth / 2) for u in (-FIX_X, FIX_X) for y in FIX_Y]
        self.fix_holes = Holes(self.screw.d - THREAD_PITCH, at=fix).through(top)  # the tap drill
        # edges broken: the hole mouths, the tapped entries, then the outside edges
        self.vesa_mouth = Chamfer(0.3 * mm, edges_between=(front, self.vesa_holes.wall))
        self.vesa_back = Chamfer(0.3 * mm, edges_between=(self.profile.side["back"], self.vesa_holes.wall))
        self.tap_entry = Chamfer(0.5 * mm, edges_between=(top, self.fix_holes.wall))
        self.break_start = Chamfer(self.edge, edges_of=self.profile.start)
        self.break_end = Chamfer(self.edge, edges_of=self.profile.end)
        self.break_top = Chamfer(self.edge, edges_of=top)
        self.break_foot = Chamfer(self.edge, edges_between=(self.profile.side["foot"], front))
        self.break_foot_back = Chamfer(self.edge, edges_between=(self.profile.side["foot"], self.profile.side["back"]))
        self.break_tip = Chamfer(self.edge, edges_between=(self.profile.side["tip"], self.profile.side["under"]))
        # the monitor hangs from the web (its weight along the face: down); the flange presses on the shelf
        self.port("monitor", front, load="down")
        self.port("monitor_screws", self.vesa_holes, hardware=self.monitor_screw)
        self.port("shelf", top, load="down")  # the shelf's underside presses down on the flange (the prying contact)
        self.port("shelf_screws", self.fix_holes, hardware=self.screw)  # M5 x 0.8, tapped

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        d4 = clearance(self.monitor_screw)
        d5 = self.screw.d - THREAD_PITCH  # the tap drill
        # holes: standard sizes, depths, edges
        yield check("no hole is deeper than 4 times its diameter (the web's M4s, the flange's tapped M5s)",
                    self.web <= 4 * d4 and self.flange <= 4 * d5)
        yield check("the M4 holes are 2 diameters or more from every edge of the web (VESA 100: the sides and the foot)",
                    min(self.width / 2 - VESA_PITCH / 2, self.height - self.drop - VESA_PITCH / 2) >= 2 * d4)
        yield check("the M5 holes are 2 diameters or more from every edge of the flange",
                    min(FIX_Y[0], self.depth - FIX_Y[1], self.width / 2 - FIX_X) >= 2 * self.screw.d)
        engaged = min(self.screw_len - WASHER_T - self.shelf_t, self.flange)
        yield check("the M5 screws (M5 x 30, a 1.6mm washer, the 18mm shelf) engage 1.5 to 2 times their diameter of "
                    "thread in the flange (aluminium, typical)", 1.5 * self.screw.d <= engaged <= 2 * self.screw.d + 0.01 * mm)
        yield check("the M5 screws come through the flange by no more than 1mm (nothing under it to meet)",
                    self.screw_len - WASHER_T - self.shelf_t - self.flange <= 1 * mm)
        # the pocket behind the web (machined from +y): open at both sides and the foot, so no vertical inside corner
        yield check("the pocket behind the web is at most 4 times its narrowest width deep (typical)",
                    self.depth - self.web <= 4 * min(self.width, self.height - self.flange))
        yield check("the floor corner (web to flange) is at least the 12mm ball-nose's 6mm radius, and 1mm or more",
                    self.corner >= self.pocket_cutter / 2 and self.corner >= 1 * mm)
        # statics: the monitor's weight at 5 times, its centre CG_OFFSET in front of the web
        w = WEIGHT_N * SAFETY
        bending = KT * w * (CG_OFFSET / mm) / ((self.width / mm) * (self.web / mm) ** 2 / 6)
        yield check("the web's corner stays under 6061-T6's fatigue limit (95MPa, typical) at 5 times the 4kg, "
                    "with a stress concentration of 2", bending <= FATIGUE_MPA)
        # the flange pivots on its rear edge; each M5 pulls in proportion to its distance from it
        lever = [(self.depth - y) / mm for y in FIX_Y]
        k = w * ((self.depth + CG_OFFSET) / mm) / (2 * sum(x * x for x in lever))
        yield check("the most loaded M5 screw pulls under a tenth of grade 8.8's proof load (8.2kN, ISO 898-1) at "
                    "5 times the 4kg", k * max(lever) <= M5_PROOF_N / 10)


__main_part__ = Bracket
