"""The VESA bracket itself: one piece of 6061 aluminium milled from a plate,
an L in section: a flange that screws up under the shelf and a hanging plate
that the monitor's VESA holes bolt to. The intake, the options, the loads and
the bill of materials are in `vesa_bracket.py`, the assembly; this file is the
machined part, rule by rule (machining-parts).

It is modelled as it hangs (z up, the flange's top face at z = 0 against the
shelf's underside, x along the shelf's width, y front to back: the plate's
front face is y = 0, the monitor is at y < 0, the flange runs back from the
plate to y = depth). Its ports are the flange's top face `shelf` (the shelf
carries it, `load="up"`), the plate's front face `monitor_face` (the monitor
hangs on it, `load="down"`), and the two hole patterns, `monitor_screws`
(four M4, VESA MIS-D 100 x 100) and `shelf_screws` (four 5mm wood screws).

Machining (machining-parts):
- stock: 6061 cast tooling plate, 3in (76.2mm) thick, sawn to 125 x 275mm. The
  flange's depth is the stock's own thickness (3in), so the plate's front face
  and the flange's tip are the stock's ground faces and are not machined; the
  width is faced 2.5mm a side (125 to 120mm), and the height is the part's
  245mm plus a 30mm margin (the vice's grip) sawn off at the end. Check
  `fits its stock`.
- setup 1, the spindle along y, from the back: the plate lies on parallels on
  its front face (the datum: the stock's ground face, which becomes the face the
  monitor sits against); the vice grips the 30mm margin above the flange (its
  two x faces), so nothing is cut through a clamped face. Cut: the pocket
  behind the plate and under the flange (down to y = 8mm, the plate's back, open at
  both x ends and the bottom: a step, so it has no vertical inside corner), the
  profile of the plate's outline and of the flange's ends, and the four 4.5mm
  VESA holes, drilled through the 8mm plate from the back. The one inside
  corner, the bend's, runs along x: it is the pocket floor's own corner, left
  by a 12mm bull-nose end mill with a 4mm corner radius (`corner`), as the end
  mill leaves it.
- setup 2, the spindle along z, from the shelf face: the part stands on its
  bottom edge on parallels, gripped across its thickness by soft jaws (the plate's
  front face against the fixed jaw, the back against the moving one) on the
  plate between the two rows of VESA holes (z -175 to -195mm), clear of every
  hole; datum the plate's front face (y = 0) and its bottom edge. Cut: the
  flange's top face (faced: the datum for the shelf), and the four 5.5mm screw
  holes through it. No feature is cut through a clamped face: the jaws hold
  the plate's face between the hole rows, and the screw holes are in the
  flange, 120mm above. The margin is sawn off after.
- the pocket is 68.2mm deep (the flange's 76.2 less the plate's 8) against a
  120mm narrowest width: far under 4 times its width (check `pocket`).
- walls: the plate and the flange are 8mm, ten times the 0.8mm minimum
  (min_wall(0.8mm)).
- holes: all four VESA holes and all four screw holes are ISO 273 medium
  clearance holes, M4 4.5mm and M5 5.5mm (`clearance()` with `[fits] clearance =
  "0mm"`, a drill comes out at its size): standard drills, no threads cut in
  this part. The monitor's own M4 threads are in the monitor. The 5.5mm hole
  takes a 5mm wood screw's thread, with the screw's own pilot hole in the
  plywood (3.5mm, 14mm deep, drilled through the flange as a template).
- heads: nothing needs to sit flush. The M4 cap screws' heads (7mm) stand in the
  open space behind the plate, where a key reaches them from the back; the wood
  screws' pan heads (10mm) stand on the flange's underside, in the open. So
  there are no counterbores or countersinks (a countersink would need the
  flange's underside, the face the cutter cannot reach in setup 2 without a
  third setup).
- tolerances: none tighter than the shop's default (about +-0.1mm, typical).
  The VESA pattern's 100mm is a pattern, not a fit: the 4.5mm clearance holes
  float 0.5mm over M4 screws, which takes the +-0.1mm. No bearing, no dowel, no
  locating face: `[fits] press` and `close` are the machined values and unused.
- edges: every outside edge is broken with a 0.5mm chamfer (the two end
  profiles and the five convex long edges), and each hole's mouth with 0.3mm.
"""
from aicad import (M4, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, inch, min_wall,
                   mm)

VESA_PITCH = 100 * mm  # VESA FDMI (MIS-D) 100 x 100, the user's "usual VESA holes" (given)
E_6061 = 69000.0  # N/mm2, Young's modulus of aluminium 6061 (typical, matweb)
YIELD_6061_T6 = 240.0  # N/mm2, 6061-T6 yield (typical minimum, ASTM B221)
WITHDRAWAL = 25.0  # N per mm of thread in plywood, one wood screw (typical, conservative)
G = 9.81

# a 5mm pan-head wood screw: not in the catalog, so modelled as its holes (a 5.5mm clearance hole)
WOOD_SCREW = Bolt(name="5x20 pan-head wood screw", d=5 * mm, head_d=10 * mm, head_h=3.5 * mm, nut_af=8 * mm,
                  nut_h=4 * mm, clearances={"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})


class VesaBracket(Part):
    process = "cnc"  # milled from plate
    material = "aluminium_6061"
    width: Length = 120 * mm  # across the shelf: the plate's width, VESA's 100 plus 10mm a side
    depth: Length = 3 * inch  # the flange, front to back: the stock's own thickness
    thick: Length = 8 * mm  # the plate and the flange
    height: Length = 245 * mm  # the plate's, from the shelf's underside down
    drop: Length = 185 * mm  # the shelf's underside to the VESA pattern's centre
    corner: Length = 4 * mm  # the bend's inside radius: a bull-nose cutter's corner radius
    vesa: Length = VESA_PITCH
    screw_x: Length = 80 * mm  # the wood screws, across
    screw_y1: Length = 24 * mm  # the front pair, from the plate's front face
    screw_y2: Length = 62 * mm  # the back pair
    screw_len: Length = 20 * mm  # 5 x 20 wood screws (assumed)
    shelf_thick: Length = 18 * mm  # given
    cg_offset: Length = 50 * mm  # the monitor's centre of mass in front of the plate (assumed)
    edge: Length = 0.5 * mm
    stock_x: Length = 125 * mm
    stock_z: Length = 275 * mm
    monitor_bolt: Bolt = M4
    wood_bolt: Bolt = WOOD_SCREW

    def build(self):
        # the profile is drawn on a plane square to x (n +x, u +y, v +z: `aicad help frames`), extruded the width
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((self.depth, 0 * mm), key="shelf")
            .line_to((self.depth, -self.thick), key="tip")
            .line_to((self.thick, -self.thick), key="under").fillet(self.corner)
            .line_to((self.thick, -self.height), key="back")
            .line_to((0 * mm, -self.height), key="bottom")
            .close(key="front")
            .on(self.side_plane),
            self.width)
        sides = self.profile.side
        # edges: the two end profiles, then the five convex long edges (the bend's inside is the cutter's radius)
        self.break_start = Chamfer(self.edge, edges_of=self.profile.start)
        self.break_end = Chamfer(self.edge, edges_of=self.profile.end)
        for name, (a, b) in {"shelf_tip": ("shelf", "tip"), "tip_under": ("tip", "under"),
                             "back_bottom": ("back", "bottom"), "bottom_front": ("bottom", "front"),
                             "front_shelf": ("front", "shelf")}.items():
            self.add("break_" + name, Chamfer(self.edge, edges_between=(sides[a], sides[b])))
        # the VESA holes, on the plate's front face (its centre is at mid-height; the pattern's is `drop` below the top)
        h = self.vesa / 2
        zc = self.height / 2 - self.drop
        self.vesa_holes = Holes(clearance(self.monitor_bolt),
                                at=[(u, zc + v) for u in (-h, h) for v in (-h, h)]).through(sides["front"])
        # the wood screws, on the flange's top face (its centre is mid-depth)
        self.screw_holes = Holes(clearance(self.wood_bolt), at=[
            (x, y - self.depth / 2) for x in (-self.screw_x / 2, self.screw_x / 2)
            for y in (self.screw_y1, self.screw_y2)]).through(sides["shelf"])
        self.mouth_front = Chamfer(0.3 * mm, edges_between=(sides["front"], self.vesa_holes.wall))
        self.mouth_back = Chamfer(0.3 * mm, edges_between=(sides["back"], self.vesa_holes.wall))
        self.mouth_top = Chamfer(0.3 * mm, edges_between=(sides["shelf"], self.screw_holes.wall))
        self.mouth_under = Chamfer(0.3 * mm, edges_between=(sides["under"], self.screw_holes.wall))
        # the shelf holds the bracket up through its screws; the monitor hangs on the plate's front face
        shelf = self.port("shelf", sides["shelf"], load="up")
        self.allow("load-on-brace", on=shelf, reason=(
            "the bracket hangs from its wood screws, in tension: the shelf's force on the flange's top face is up, "
            "away from the face (+z), by design, as a ceiling hook's is; the bracket is not upside down. The face "
            "itself only bears (down) at the back edge, where the monitor's moment presses the flange's tip up "
            "against the shelf"))
        self.port("monitor_face", sides["front"], load="down")
        self.port("monitor_screws", self.vesa_holes, hardware=self.monitor_bolt)  # M4, VESA MIS-D, through
        self.port("shelf_screws", self.screw_holes, hardware=self.wood_bolt)  # 5mm wood screws into 18mm plywood

    # the design load: 3 times the monitor's 4kg (knocks, a hand on the screen)
    def design_load(self):
        return 4.0 * G * 3  # N

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("fits its stock: 125 x 275mm of 3in plate, 2mm or more of width to face, the depth the stock's own, "
                    "30mm of margin above the flange (typical)",
                    self.width + 4 * mm <= self.stock_x and self.depth == 3 * inch
                    and self.stock_z - self.height >= 30 * mm)
        yield check("pocket behind the plate and under the flange: no deeper than 4 times its narrowest width (typical)",
                    self.depth - self.thick <= 4 * min(self.width, self.height - self.thick))
        yield check("drilled holes no deeper than 4 times their diameter (typical): the VESA and the screw holes are "
                    "8mm through",
                    self.thick <= 4 * clearance(self.monitor_bolt) and self.thick <= 4 * clearance(self.wood_bolt))
        yield check("the bend's inside radius is the end mill's 4mm corner radius, a floor corner as the cutter "
                    "leaves it (no vertical inside corner: the pocket is open at both ends)",
                    self.corner >= 3 * mm and self.corner <= self.thick)
        yield check("clearance holes are ISO 273 medium drills: M4 4.5mm, M5 5.5mm",
                    clearance(self.monitor_bolt) == 4.5 * mm and clearance(self.wood_bolt) == 5.5 * mm)
        yield check("hole edges: every hole centre at least 2 hole diameters from an edge (typical)",
                    (self.width - self.screw_x) / 2 >= 2 * clearance(self.wood_bolt)
                    and self.depth - self.screw_y2 >= 2 * clearance(self.wood_bolt)
                    and (self.width - self.vesa) / 2 >= 2 * clearance(self.monitor_bolt)
                    and self.height - self.drop - self.vesa / 2 >= 2 * clearance(self.monitor_bolt))
        # the wood screws: penetration, and the front pair's pull-out under the design load
        pen = (self.screw_len - self.thick) / mm
        w = self.design_load()
        d1, d2 = (self.depth - self.screw_y1) / mm, (self.depth - self.screw_y2) / mm
        k = w * (self.depth + self.cg_offset) / mm / (2 * (d1 ** 2 + d2 ** 2))  # the plate turns about the tip
        t_front = k * d1
        yield check(f"a 5 x 20 screw is {pen:.0f}mm into the plywood and leaves {self.shelf_thick / mm - pen:.0f}mm "
                    f"unpierced: at least 4mm of the {self.shelf_thick / mm:.0f}mm shelf (typical)",
                    self.shelf_thick - (self.screw_len - self.thick) >= 4 * mm and pen >= 10)
        yield check(f"the front screws' pull-out under 3 x 4kg is {t_front:.0f}N each, within half of "
                    f"{WITHDRAWAL:.0f}N/mm x {pen:.0f}mm of thread in plywood (typical)",
                    t_front <= WITHDRAWAL * pen / 2)
        yield check("the wood screws' pan heads clear the bend's fillet",
                    self.screw_y1 - self.wood_bolt.head_d / 2 > self.thick + self.corner)
        # the plate and its bend, in bending under the design load at the centre of mass's offset
        moment = w * self.cg_offset / mm  # N.mm
        section = (self.width / mm) * (self.thick / mm) ** 2 / 6  # mm3
        stress = 2 * (moment / section + w / ((self.width / mm) * (self.thick / mm)))  # 2: a stress concentration at the fillet (typical)
        yield check(f"the bend's peak stress under 3 x 4kg is {stress:.0f}N/mm2, under a third of 6061-T6's "
                    f"{YIELD_6061_T6:.0f}N/mm2 yield (typical)", stress <= YIELD_6061_T6 / 3)
        inertia = (self.width / mm) * (self.thick / mm) ** 3 / 12
        tilt = moment / 3 * (self.height / mm - self.thick / mm) / (E_6061 * inertia) * 57.2958  # degrees, at the real 4kg
        yield check(f"the plate leans forward {tilt:.2f}deg under the monitor's real 4kg weight, under 0.5deg (typical)",
                    tilt <= 0.5)


__main_part__ = VesaBracket
