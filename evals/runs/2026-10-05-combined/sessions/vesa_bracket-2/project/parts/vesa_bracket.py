"""A machined aluminium VESA bracket that hangs a 24-inch monitor under an 18mm
plywood shelf, in place of its stand: one milled piece (a vertical plate that
takes the monitor's four VESA screws, a horizontal flange that bolts up
through the shelf, two edge ribs, the cheeks, that stiffen the plate), the
shelf and the monitor as stand-ins to check how it goes together.

Intake (given = the user said it; assumed = the conventional answer):
- purpose: hang a monitor under a shelf above a desk, instead of its stand
  (given);
- what it carries: a 24-inch monitor of about 4kg, 39N static (given); its
  centre of mass about 25mm in front of the plate's face (assumed from a 45mm
  thick body); it is hung and left, not swung: no arm, no tilt (assumed);
- the monitor's mount: the VESA hole pattern on its back, 100 x 100mm
  (given), four M4 threads (VESA FDMI MIS-D 100: the standard's screw is M4;
  assumed, the user did not say), 8mm deep (assumed: read the monitor's manual,
  the deeper the thread the longer the screw may be), a flat back at the
  holes, no recess (assumed), the holes at the middle of a 540 x 320mm body
  (assumed), so its top edge is 160mm above the pattern's centre;
- the shelf: 18mm plywood (given), at least 250mm deep, 600mm wide (assumed;
  the flange stays 30mm in from every edge), its top face reachable to drive
  the screws (assumed); the monitor's top edge hangs 15mm under it (assumed);
- process and material: machined 6061 aluminium (given);
- plain or fancy: a plain functional part, no engraving, a clear anodised or
  bead-blasted finish (assumed, not modelled);
- safe hanging there every day (given): every load path is sized for at
  least ten times the monitor's weight (assumed, the factor for a heavy
  object hung overhead); the numbers are in checks().

Options considered (aicad compare, run from the project's root, with --root):
  aicad compare parts/vesa_bracket.py --option "bare options/bare_l.py"
      --option "wood options/wood_screws.py"
1. an L of plate and flange with two edge ribs (cheeks), fixed by four M6
   cap screws that go down through the shelf into tapped holes in the flange
   (chosen): a channel the plate cannot bend in, a fixing that clamps the
   plywood between a washer and the flange (a through-fixing, not a pull-out
   from the plywood's face), one person can hang it (the screws drop in from
   above while the other hand holds the bracket up);
2. the same L with no cheeks (a bare L): 0.18kg lighter (889g against
   1073g, aicad compare: the whole set 6507g against 6691g) and no side cuts, but the 8mm plate is then a
   cantilever in bending at its corner; for the monitor's 39N at 25mm (1N*m)
   the stress is small either way (0.7MPa over the plate's 1390mm^3 section
   modulus), but the cheeks give the section 14 times the second moment of
   area (77100 against 5550mm^4), and a monitor that is touched every day
   should not flex on its bracket;
3. wood screws up into the plywood's underside, no hole through the shelf: no
   screw heads on the shelf top, but the load is a pull-out of the plywood's
   face veneers and the screws can only be 14mm long (it must not come
   through the shelf's top face), so the thread is the weak link; rejected
   for a monitor hung every day;
4. an extruded 6061 angle with the VESA holes drilled: the cheapest, but not
   a machined part (the user's words allow it), the section is a fixed
   catalogue size and a 240mm drop needs a profile that does not exist.
The compare sheet (out/compare/compare.md and .png) has the three side by
side: the bracket 1073g (chosen), 889g (bare L), 1072g (wood screws, which
swaps the tapped M6 holes for 5.5mm countersunk holes and leaves the shelf
undrilled: the same bracket, a different fixing).

Load path: the monitor's weight goes down through its four M4 screws (in
shear, and the friction of the clamped faces) into the plate, which is an 8mm
plate with a R3 corner into the 12mm flange, stiffened by the cheeks; the
flange is held up to the shelf by four M6 screws, whose thread in the flange
carries it (the screws' tension is the preload less the weight, so the flange
face stays pressed to the shelf: the port `shelf` is loaded "down", the shelf
pressing on it); the monitor's offset centre of mass puts about 1N*m on the
joint (39N at 25mm), about 20N more on the two rear screws. Hung, the bracket's weight and
the monitor's are about 50N on four screws that each hold 19kN in thread shear.

Stock and setups (machining-parts):
- stock: 6061-T6511 rectangular bar 130 x 60mm, sawn 245mm long (typical
  catalogue sizes); the part is the bar's width (130) and thickness (60) and
  240 of its length, so the front face (the monitor's), the flange's end face
  and the two sides are the bar's own faces, not machined; the part's top
  end (the flange's top, the shelf's face) and its bottom end are cut;
- setup 1, from the rear: the bar lies on its front face (the datum for every
  depth: y = 0, the face the monitor lands on) on parallels set clear of the
  pocket, gripped by its two sides (x = +-65, the bar's own faces, y 0 to 25
  only, in which nothing is cut). Cutters: a 20mm end mill for the step
  below the flange (28mm deep, open at both sides and the bottom); a 12mm
  bull-nose end mill (corner R3) for the pocket between the cheeks (24mm deep
  to the plate's rear face), its top corners cut round at R8, and the four
  M4 holes drilled through the plate (4.5mm drill, ISO 273 medium); the
  rear mouths chamfered;
- setup 2, from the top: the part stands on its bottom end (the face milled
  flat in setup 1 along the bar's end), gripped by its two sides over the
  lowest 60mm (nothing is cut in them); the datum is the flange's top once
  faced to length (z = 240); cut from above: the facing of the flange's top,
  the four M6 tap drills (5.0mm) 12mm deep, through, their entries chamfered
  (0.5mm), and then tapped (M6 x 1, ISO coarse); the front mouths of the M4
  holes and the front face's edges are broken by hand with a deburring tool,
  as the drawing note says (break all sharp edges 0.5mm: this one note covers
  the edges the setups cannot reach, and the model has every one chamfered);
- nothing needs an undercut: every face is open to its setup's cutter (the
  bottom of the pocket is open, the step is open at three sides).

The design for machining (machining-parts), rule by rule:
- the pocket's top corners (where a cheek meets the flange's underside) are
  R8: 1.3 times the 12mm cutter's 6mm radius (7.8mm) and a third of the
  pocket's 24mm depth (8mm), as a check() says; the floor's corners are R3,
  what the 12mm bull-nose cutter leaves (at the plate and flange's corner,
  on the load path, where it also lowers the stress, and along the cheeks'
  roots); the cheeks' own outside corners are the bar's;
- the pocket is 24mm deep and 118mm wide between the cheeks, the step 28mm
  deep: both far under 4 times their width;
- the four M6 holes are tapped 12mm through the flange: the tap drill is the
  screw's diameter less its pitch (5.0mm, ISO coarse), and 12mm of thread is
  2 times the diameter, within the 1.5 to 2 aluminium wants (typical); the
  M6 x 30 screw engages 10.4mm (1.7 diameters) and its tip stops short of the
  flange's underside; aicad has no threads: the thread is named here and on
  the `fixings` port (hardware M6);
- the M4 holes are 4.5mm clearance holes through the 8mm plate (1.8 times
  their diameter deep); the VESA screws are M4 x 16: 8mm in the plate, 8mm
  into the monitor's thread;
- walls: the thinnest is the 6mm cheek, over 0.8mm; min_wall(0.8mm);
- heads: nothing has to sit flush: the M4 heads (7mm across, 4mm tall) stand
  proud behind the plate inside the pocket, 20mm below the cheeks' rear
  faces and 5.5mm from the cheeks' inner faces (2.5mm from their root fillets) for a ball-end hex key; the M6
  heads sit on the shelf's top over a washer; no counterbore;
- tolerances: no fit: every size is the shop's default (about +-0.1mm,
  typical); the VESA pattern's 4.5mm holes take a pattern 0.25mm out in any
  hole, and the M6 holes' 6.6mm take the shelf's holes drilled by hand
  through the flange (the template) to the same tolerance;
- edges: every outside edge and every hole mouth has a 0.5mm chamfer in the
  model (the profile's corners in its sketch, the end faces, the cheeks'
  edges and the hole mouths as features); the pocket's floor corners are as
  the cutter leaves them;
- standard: the VESA hole pattern is VESA FDMI (MIS-D) 100: M4 holes on a
  100 x 100mm square (named here, from `VESA_PITCH`).

Bought in (bill of materials), not modelled:
- 4 x M6 x 30 ISO 4762 cap screws, steel 8.8 or A2-70, with a drop of
  medium thread-locker (the flange is hung overhead, vibration from the desk),
  4 x ISO 7093-1 M6 washers (18mm across, 1.6mm thick) under their heads;
- 4 x M4 x 16 ISO 4762 cap screws (M4 x 0.7), with a drop of thread-locker,
  for the monitor's VESA threads (pick the length again if the monitor's
  threads are not 8mm deep).

Installation (walked through): drill the shelf through the flange's four
M6 holes, using the bracket as the template (6.6mm drill, from the top:
the plywood's top face tears out if drilled from below); hold the bracket up
under the shelf, drop the four M6 screws and washers in from the top, tighten
(about 6N*m, not so hard the washers dent the plywood); rest the monitor on a
box on the desk, offer the plate's front face to the monitor's back, and drive
the four M4 screws from the rear through the plate with a ball-end hex key,
reaching them under the flange. To take it apart: the M4 screws, then the M6.
Orientation: z up as hung. The shelf's top face and the shelf's own strength
(18mm plywood, 600mm wide) are the user's: the flange's edge distance to the
shelf's front and rear edges is checked for a 250mm deep shelf; a shelf
that must also carry load on its top, or a wall-mounted one with no stud,
is the user's to confirm, not the bracket's.

Review (reviewing-a-design), after building, rendering and measuring: the
intake was re-read against the user's words (24-inch monitor, 100 x 100mm
VESA, 4kg, 18mm plywood shelf, machined aluminium, safe every day: each is in
the model or named as assumed above); every size is measured (aicad measure:
the four M4 holes at (+-50, +-50) from the pattern's centre, 4.5mm; the M6
tapped holes 5.0mm and the shelf's 6.6mm; the shelf 18mm; the monitor 3999.8g
and its top 15mm under the shelf; the cheeks 6mm; the nearest wall to a hole
7.6mm for an M4 and 11.5mm for an M6); each check was broken with an -o
override and failed (shelf thickness 22mm, plate 6mm, pocket corner 6mm,
width 140mm, drop 200mm, shelf depth 110mm, monitor height 340mm, pattern
110mm: port-mismatch). Margins kept on purpose (aicad test --strict): the
shelf's edge gaps (the shelf is assumed 250mm deep; they fail at 110mm),
thread shear (the load is 4kg on four M6 threads), and the rules whose
limit is far from the part (a pocket 24mm deep against 472mm, holes 2
diameters deep against 4, an 8mm plate against 6mm). Objections: the
monitor's VESA area may be recessed (then a spacer and a longer screw: the
M4 check names the thread); the monitor's hole centre may not be at its
middle (vesa_drop is a param); it holds one fixed height and tilt (a
monitor arm is another object); screws on the shelf top are visible (blind
inserts or tee-nuts would hide them but do not clamp the veneers). Still
due: a test hang with the real monitor, its manual's thread depth and
VESA screw length, and a torque check of the M6 screws after a week.

    aicad build parts/vesa_bracket.py --root <project>

Follows machining-parts (a plate and flange milled from a bar, the setups,
the holes and the edges) and fitting-parts (every hole sized from its
screw), and departs from mounting-and-bracing's convention in two ways:
the bracket hangs from the shelf's underside (the shelf holds it up through
its screws) instead of carrying a shelf on an arm's top, so its `shelf` port
is a clamped flange face loaded "down" by the shelf and there is no arm,
no arm length (a shelf bracket's 2/3-of-depth rule) and no brace under an arm
(its stiffener is the two cheeks on the plate); and its fixings are four
screws in the flange with no stud to find (the shelf is plywood: the screws
clamp it between washer and flange)."""
from aicad import (M4, Assembly, Bolt, Box, Chamfer, Datum, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance,
                   deg, gap, joint, min_wall, mm, no_interference)

# The hardware the catalog lacks: an M6 cap screw (ISO 4762: head 10mm across, 6mm tall; ISO 273 clearance
# holes for M6: fine 6.4, medium 6.6, coarse 7mm).
M6 = Bolt(name="M6", d=6 * mm, head_d=10 * mm, head_h=6 * mm, nut_af=10 * mm, nut_h=5.2 * mm,
          clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7 * mm})

VESA_PITCH = 100 * mm  # VESA FDMI (MIS-D) 100: four M4 holes on a 100 x 100mm square
M6_PITCH = 1 * mm  # ISO 261 coarse pitch of M6
M4_PITCH = 0.7 * mm  # ISO 261 coarse pitch of M4
FLANGE_SCREW_X = 45 * mm  # the flange's M6 holes, each side of the middle
FLANGE_SCREW_Y = (22 * mm, 46 * mm)  # and from the flange's front face
FLANGE_DEPTH = 60 * mm  # the flange's depth: the bar's thickness
SCREW6_L = 30 * mm  # the M6 cap screws' length (ISO 4762 M6 x 30)
WASHER6_T = 1.6 * mm  # ISO 7093-1 M6 washer, 18mm across
SCREW4_L = 16 * mm  # the VESA screws' length (ISO 4762 M4 x 16)
CUTTER = 12 * mm  # the end mill that cuts the pocket
STOCK_W, STOCK_D, STOCK_L = 130 * mm, 60 * mm, 245 * mm  # the 6061 bar, sawn to length
MONITOR_KG = 4.0  # given
THREAD_SHEAR_MPA = 200.0  # 6061-T6, about two thirds of its 300 MPa ultimate (typical)


class Bracket(Part):
    """The milled bracket: a plate on the monitor's back, a flange against the shelf's underside, two cheeks."""

    cheeks = True  # a bare L (options/bare_l.py) leaves them out
    width: Length = 130 * mm  # across the monitor; the stock's width
    depth: Length = FLANGE_DEPTH  # the flange's depth, front to back; the stock's thickness
    plate_t: Length = 8 * mm  # the plate the monitor's screws go through
    flange_t: Length = 12 * mm  # the flange the M6 screws tap into: 2 times M6's diameter
    vesa_drop: Length = 175 * mm  # the shelf's underside down to the VESA pattern's centre
    vesa_pitch: Length = VESA_PITCH
    foot: Length = 15 * mm  # the plate's edge below the lowest VESA holes
    cheek_t: Length = 6 * mm  # the two edge ribs
    cheek_d: Length = 32 * mm  # their rear faces, measured from the plate's front face
    corner: Length = 3 * mm  # plate to flange: the bull-nose cutter's corner radius
    pocket_corner: Length = 8 * mm  # where a cheek meets the flange's underside: 1.3 times the 12mm cutter's radius
    edge: Length = 0.5 * mm  # every outside edge's chamfer

    def height(self):
        """The plate and flange's total height, from the foot to the flange's top."""
        return self.vesa_drop + self.vesa_pitch / 2 + self.foot

    def build(self):
        h = self.height()
        hp = h - self.flange_t  # the plate's height, up to the flange's underside
        e = self.edge
        # the L: one profile, drawn on a plane square to x (n +x, u +y, v +z), extruded across the width; the
        # front face is at y = 0, the corners carry their 0.5mm chamfers
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, e))
            .line_to((e, 0 * mm), key="front_foot")
            .line_to((self.plate_t - e, 0 * mm), key="plate_bottom")
            .line_to((self.plate_t, e), key="back_foot")
            .line_to((self.plate_t, hp), key="plate_back").fillet(self.corner)
            .line_to((self.depth - e, hp), key="flange_under")
            .line_to((self.depth, hp + e), key="end_under")
            .line_to((self.depth, h - e), key="flange_end")
            .line_to((self.depth - e, h), key="end_top")
            .line_to((e, h), key="flange_top")
            .line_to((0 * mm, h - e), key="front_top")
            .close(key="front")
            .on(self.side_plane), self.width)
        if self.cheeks:
            self.add_cheeks(hp)
        # the monitor's four M4 holes, from the front face's centre (the front is a full rectangle)
        zc = self.foot + self.vesa_pitch / 2
        pitch = self.vesa_pitch / 2
        at = [(sx * pitch, zc + sz * pitch - h / 2) for sx in (-1, 1) for sz in (-1, 1)]
        self.vesa_holes = Holes(clearance(M4), at=at).through(self.profile.side["front"])
        self.mouth_front = Chamfer(e, edges_between=(self.profile.side["front"], self.vesa_holes.wall))
        self.mouth_back = Chamfer(e, edges_between=(self.profile.side["plate_back"], self.vesa_holes.wall))
        self.add_fixings()
        # the end faces' edges (the sides of the plate, the flange and the cheeks)
        self.edge_side_a = Chamfer(e, edges_of=self.profile.start)
        self.edge_side_b = Chamfer(e, edges_of=self.profile.end)
        self.port("vesa_pattern", self.vesa_holes, hardware=M4)  # M4 x 0.7, screwed into the monitor's threads
        # the flange's top is pressed to the shelf's underside by the screws: the shelf pushes down on it
        self.port("shelf", self.profile.side["flange_top"], load="down")
        # the monitor hangs on the plate's front face, by the screws' clamp and friction
        self.port("monitor", self.profile.side["front"], load="down")
        self.port("flange_rear", self.profile.side["flange_end"])

    def add_fixings(self):
        """The flange's four M6 tapped holes: the tap drill, M6 less its pitch, the entries chamfered."""
        at6 = [(sx * FLANGE_SCREW_X, y - FLANGE_DEPTH / 2) for sx in (-1, 1) for y in FLANGE_SCREW_Y]
        self.screw_holes = Holes(M6.d - M6_PITCH, at=at6).through(self.profile.side["flange_top"])
        self.screw_entry = Chamfer(self.edge, edges_between=(self.profile.side["flange_top"], self.screw_holes.wall))
        self.port("fixings", self.screw_holes, hardware=M6)  # M6 x 1 tapped, 12mm deep

    def add_cheeks(self, hp):
        """The two edge ribs on the plate's rear face, and their top corners rounded to the cutter."""
        self.back_plane = Datum.frame(at=(0 * mm, self.plate_t, 0 * mm), normal="+y")  # n +y, u -x, v +z
        off = (self.width - self.cheek_t) / 2
        rise = self.cheek_d - self.plate_t
        self.cheek_a = Box(self.cheek_t, hp, rise).on(self.back_plane, offset=(off, hp / 2))  # at -x
        self.cheek_b = Box(self.cheek_t, hp, rise).on(self.back_plane, offset=(-off, hp / 2))  # at +x
        for name, cheek, inner_face in (("a", self.cheek_a, "+x"), ("b", self.cheek_b, "-x")):
            self.add(f"root_{name}", Fillet(self.corner, edges_between=(cheek.face(inner_face), self.profile.side["plate_back"])))
        # a filler for each top corner, where a cheek meets the flange's underside: a square less a quarter circle,
        # overlapping the cheek and the flange by m so the union is solid
        r, inner, m = self.pocket_corner, off - self.cheek_t / 2, 3 * mm
        self.pocket_a = Extrude(Sketch.path(start=(m, -r)).line_to((0 * mm, -r))
                                .arc_to((-r, 0 * mm), center=(-r, -r)).line_to((-r, m)).line_to((m, m)).close()
                                .on(self.back_plane, offset=(inner, hp)), rise)
        self.pocket_b = Extrude(Sketch.path(start=(-m, -r)).line_to((0 * mm, -r))
                                .arc_to((r, 0 * mm), center=(r, -r), ccw=False).line_to((r, m)).line_to((-m, m)).close()
                                .on(self.back_plane, offset=(-inner, hp)), rise)
        for name, cheek, inner_face in (("a", self.cheek_a, "+x"), ("b", self.cheek_b, "-x")):
            self.add(f"edge_cheek_{name}", Chamfer(self.edge, edges_between=(cheek.top, cheek.face(inner_face))))
            self.add(f"edge_cheek_{name}_rear", Chamfer(self.edge, edges_between=(cheek.front, cheek.top)))
            self.add(f"edge_cheek_{name}_foot", Chamfer(self.edge, edges_between=(cheek.front, cheek.face(inner_face))))

    def checks(self):
        pocket_w = self.width - 2 * self.cheek_t
        pocket_d = self.cheek_d - self.plate_t
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("the part fits its stock: a 130 x 60mm 6061 bar sawn 245mm long (typical)",
                    self.width <= STOCK_W and self.depth <= STOCK_D and self.height() <= STOCK_L)
        yield check("the pocket's top corners: 1.3 times the 12mm cutter's radius and a third of its depth (typical)",
                    self.pocket_corner >= 1.3 * CUTTER / 2 and self.pocket_corner >= pocket_d / 3)
        yield check("the pocket is no deeper than 4 times its width (typical)", pocket_d <= 4 * pocket_w)
        yield check("the M4 holes (the plate's thickness) and the tapped M6 holes (the flange's) are no deeper "
                    "than 4 times their diameter (typical)",
                    self.plate_t <= 4 * clearance(M4) and self.flange_t <= 4 * (M6.d - M6_PITCH))
        yield check("the tapped M6 holes get 1.5 to 2 times the screw's diameter of thread (aluminium, typical)",
                    1.5 * M6.d <= self.flange_t <= 2 * M6.d)
        yield check("every M6 hole is 1.5 diameters (9mm) or more from every edge of the flange and from the plate",
                    min(self.width / 2 - FLANGE_SCREW_X, self.depth - FLANGE_SCREW_Y[1],
                        FLANGE_SCREW_Y[0] - self.plate_t - M6.d / 2) >= 1.5 * M6.d)
        yield check("the M4 heads clear the cheeks' root fillets by 2mm for a hex key",
                    self.width / 2 - self.cheek_t - self.corner - (self.vesa_pitch / 2 + M4.head_d / 2) >= 2 * mm)
        yield check("the VESA plate is 1.5 times M4's diameter or more thick for the screws' hold, and the plate's "
                    "foot below the holes at least 2 diameters (typical)",
                    self.plate_t >= 1.5 * M4.d and self.foot >= 2 * M4.d)
        yield check("the cheeks reach half the flange's depth or more (the brace meets the arm half way out, typical)",
                    self.cheek_d >= self.depth / 2)


class Shelf(Part):
    """The user's shelf, a stand-in: 18mm plywood, drilled where the M6 screws pass (6.6mm)."""

    process = "none"
    material = "plywood"
    through = True  # options/wood_screws.py leaves it undrilled
    width: Length = 600 * mm
    depth: Length = 250 * mm
    thickness: Length = 18 * mm  # given

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        if self.through:
            at = [(sx * FLANGE_SCREW_X, y - FLANGE_DEPTH / 2) for sx in (-1, 1) for y in FLANGE_SCREW_Y]
            self.screw_holes = Holes(clearance(M6), at=at).through(self.board.top)
            self.port("fixings", self.screw_holes, hardware=M6)
        self.port("underside", self.board.bottom, load="up")  # the flange presses up on it
        self.port("front_edge", self.board.front)
        self.port("back_edge", self.board.back)


class Monitor(Part):
    """The 24-inch monitor, a stand-in block of 4kg: a flat back with its four M4 VESA threads at its middle."""

    process = "none"
    material = "monitor_standin"
    width: Length = 540 * mm
    thick: Length = 45 * mm
    height: Length = 320 * mm
    thread_depth: Length = 8 * mm  # assumed: the monitor's manual says

    def build(self):
        self.body = Box(self.width, self.thick, self.height)
        at = [(sx * VESA_PITCH / 2, sz * VESA_PITCH / 2) for sx in (-1, 1) for sz in (-1, 1)]
        self.threads = Holes(M4.d - M4_PITCH, self.thread_depth, at=at).through(self.body.back)  # M4 tap drill
        self.port("vesa_pattern", self.threads, hardware=M4)
        self.port("back", self.body.back, load="up")  # the plate holds it up, by its screws and friction
        self.port("top", self.body.top)


class Mounted(Assembly):
    """The bracket under the shelf, the monitor on its plate."""

    bracket_cls = Bracket
    shelf_cls = Shelf

    def build(self):
        self.bracket = self.bracket_cls()
        self.shelf = self.shelf_cls()
        self.monitor = Monitor()
        joint(self.bracket.shelf, self.shelf.underside)  # the flange's top to the shelf's underside, centres together
        joint(self.bracket.vesa_pattern, self.monitor.vesa_pattern, turn=0 * deg)

    def checks(self):
        yield from self.placement_checks()
        yield from self.fixing_checks()
        yield from self.vesa_checks()

    def placement_checks(self):
        bracket, shelf = self.bracket, self.shelf
        yield gap(self.monitor.top, shelf.underside, at_least=10 * mm, at_most=20 * mm)  # the monitor under the shelf
        yield no_interference(bracket, self.monitor)
        yield no_interference(bracket, shelf)
        yield gap(shelf.front_edge, bracket.monitor, at_least=30 * mm)  # 5 diameters of plywood to the front edge
        yield gap(bracket.flange_rear, shelf.back_edge, at_least=30 * mm)  # and to the back edge

    def fixing_checks(self):
        engagement = SCREW6_L - self.shelf.thickness - WASHER6_T  # the M6 screw's thread in the flange
        shear = 0.5 * 3.14159 * (M6.d / mm) * (engagement / mm) * THREAD_SHEAR_MPA  # N, one screw alone
        yield check("M6 x 30 under a 1.6mm washer through the shelf: 1.5 to 2 diameters of thread in the flange, "
                    "its tip short of the flange's underside",
                    1.5 * M6.d <= engagement <= 2 * M6.d and engagement < self.bracket.flange_t)
        yield check("each M6 thread alone holds 10 times the monitor's weight (6061-T6 thread shear, typical)",
                    shear >= 10 * MONITOR_KG * 9.81)

    def vesa_checks(self):
        vesa_engagement = SCREW4_L - self.bracket.plate_t  # the M4 screw's thread in the monitor
        yield check("M4 x 16 through the plate: 1.5 diameters or more of thread in the monitor, and not past "
                    "the monitor's thread (it would bottom out and not clamp)",
                    1.5 * M4.d <= vesa_engagement <= self.monitor.thread_depth)


__main_part__ = Mounted
