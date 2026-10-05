"""A machined aluminium bracket that hangs a 24-inch monitor under a plywood
shelf: a plate screwed up into the shelf's underside, a plate hanging from its
front edge that the monitor bolts to by its 100 x 100mm VESA holes, and a
gusset at each end tying the two together.

Intake (given = from the user, assumed = the designer's, the conventional answer):
- purpose: hold a 24-inch monitor under a shelf above a desk, in place of its
  stand (given);
- what it carries: the monitor, about 4kg, hanging from the shelf every day
  (given). Designed for 5kg (the monitor plus the bracket's own 0.9kg, rounded
  up), with its centre of gravity 40mm in front of the VESA face (assumed: a
  flat panel's depth is 40 to 60mm, its centre half of that and the stand's
  mount a little more) and a dynamic factor of 2 for knocks (assumed);
- the monitor's mount: VESA MIS-D, 100 x 100mm, four M4 holes (given: "100 by
  100mm"; M4 is the standard's screw, assumed). The user's 100mm is used; the
  standard has no table in aicad's skills, so nothing else of VESA's is
  modelled;
- the shelf: 18mm plywood (given); a shelf 250mm deep or more, so the 68mm
  plate sits well in from its front edge (assumed); its underside is flat and
  free of cross-members for the 130 x 68mm footprint (assumed);
- where the monitor hangs: its top edge 20mm under the shelf, and its VESA
  centre 150mm below that top edge (assumed: 24-inch panels run 135 to 170mm),
  so the pattern's centre is 170mm below the shelf's underside (`drop`);
- plain or fancy: a plain functional machined part, no finish specified
  (assumed: bead-blast and clear anodise are the usual finish, not modelled);
- process and material: CNC machined, aluminium 6061 (given: "machined
  aluminium"), a 3-axis mill (assumed);
- fixings: four wood screws up into the shelf; four M4 machine screws into the
  monitor's VESA inserts (assumed, the conventional fixings).

Bill of materials (bought in; nothing here is made by the shop):
- 4 x 5 x 20mm washer-head wood screws (pan head, 10mm across), into the
  shelf: 12mm of thread in the 18mm plywood, 6mm left unbroken above it
  (assumed), in 3.5mm pilot holes drilled through the plate's holes (assumed:
  the usual pilot for a 5mm screw in plywood, drilled on site, not part of
  the bracket). Modelled as the 5.5mm ISO 273 hole they pass through
  (WOOD_SCREW);
- 4 x M4 x 16mm screws with washers, into the monitor's VESA inserts: the 8mm
  plate plus 8mm of thread (assumed: check your monitor's manual for the
  longest screw its inserts take). No thread is modelled; the 4.5mm hole is
  ISO 273's (aicad has no threads, and the monitor holds them).

Options considered:
1. an L bracket milled from one bar, with a gusset at each end (chosen);
2. a bare L, the same two plates with no gussets (`options/bare_l.py`, built
   and compared with `aicad compare parts/vesa_bracket.py --option "bare
   options/bare_l.py"`): both 130 x 68 x 235mm, both build clean; the gusseted
   bracket weighs 915.8g against the bare L's 835.9g (80g, 9.6%, for the two
   ribs), passes 20 checks against 16 (the gusset's four are the difference),
   and differs only in its two ribs and their two trim cuts (compare: 3
   Extrude features against 1).
   aicad has no stiffness analysis, so the numbers show the price of the
   gussets, not what they buy; the choice follows the convention below;
3. a two-piece bracket from 8mm plate, a flat top plate and a flat hanging
   plate bolted at the corner: cheaper to machine (each plate one setup), but
   the corner would be two bolts in bending, the weak spot of a load hung for
   years. Not modelled: the joint carries a moment, and the one-piece corner
   does not have to.
Chosen: 1. The load decides it: the monitor's weight pulls straight down on
the hanging plate (shear in its four screws), and its centre of gravity, in
front of the plate, tries to rotate the bracket forward about the plate's
front edge, so the shelf plate's rear screws are pulled out of the shelf and
the corner is bent. A bare L's corner is a bend with nothing to stop it; the
gussets are the convention for any bracket under load (mounting-and-bracing:
a brace or gusset for a load beyond light decor) and they stiffen the hanging
plate against the monitor rocking. The load goes: screws at the VESA holes
into the plate, down the plate and up through the corner, along the shelf
plate to its screws, into the plywood.

The load (mounting-and-bracing): the shelf plate's top face is the `shelf`
port, `load="down"`: it is the face the shelf pushes on where the plate bears
against it, near the front, as the rear screws pull it away. The hanging
weight itself is carried in tension by the screws (the `fixings` hole pattern,
which takes no `load=`). The hanging plate's front face is the `monitor` port,
`load="down"`: the monitor hangs from its screws, so the force it puts on that
face runs down along it (as a wall plate's `load="up"` runs along the wall).
The bracket is modelled as hung (z up, the shelf's underside at z=0), and
`parts/mounted.py` hangs it from a shelf and a monitor to check the loads.

The design for machining (machining-parts), rule by rule:
- stock: a 130 x 70mm 6061 flat bar, sawn 240mm long (assumed available; a
  stock bar is cheaper than a 130mm block from a billet). The part is 130mm
  wide, the stock's own width, so the end faces are not machined (they are the
  gussets' outer faces); 68mm deep, so the back face is skimmed 2mm; 235mm
  tall, so the top is faced and 5mm is sawn off the bottom. The front face is
  the stock's own face: the monitor's face, and the datum of every depth;
- setups: 2. Setup 1: the bar lies with its front face down on parallels (the
  datum), gripped by its two 70mm end faces, which are the ribs' outer faces
  and carry no cut in this setup; the cutter comes down from the back for the
  back skim, the cavity (60mm deep, leaving the 8mm hanging plate), the
  gussets' diagonals (the end ribs left full by the cavity, their free corner
  taken off in z-level steps, a 45deg slope that faces the cutter, so no
  undercut) and the four M4 holes through the plate. Setup 2: the finished
  front face is bolted flat to an angle plate through the four M4 holes cut
  in setup 1, the top up; datum the front face; the cutter comes down for the
  top's facing and the four 5.5mm holes through the 8mm shelf plate (the
  cavity is empty under them). No feature is cut through a clamped face: in 1
  the jaws hold the ribs' outer faces and every cut is at least 7mm inside
  them (the holes 52.3mm out from the middle, the cavity 57mm); in 2 the
  holes in the front face were cut before the angle plate was fixed to it;
- inside corners: the cavity's two vertical inside corners (parallel to the
  cutter's axis, where its roof meets the ribs) are 20mm round: 1.3 times the
  8mm radius of a 16mm end mill is 10.4mm, and a third of the cavity's 60mm
  depth is 20mm. The corner is the same radius a gusset's root fillet would be;
  the cavity's floor is rounded 4mm all round (`root_r`, a bull-nose 16mm end
  mill's corner), which is also the L's inside root: the corner between the two
  plates that the load bends is rounded, not square;
- pocket depth: the cavity is 60mm deep and 114mm wide, far under 4 times its
  width; every hole is through 8mm of plate, under 2 diameters;
- walls: the thinnest wall is the 8mm hanging plate and the 8mm ribs and shelf
  plate (0.8mm is the metal minimum); 8mm is a stock plate thickness the cutter
  can take in big cuts;
- holes: the four M4 clearance holes are 4.5mm (ISO 273, with `[fits]
  clearance` at 0mm, as a drill cuts true) and the four screw holes 5.5mm
  (ISO 273 for a 5mm screw); both drilled, none tapped. The thread of the M4
  screws is in the monitor, named on the `vesa_pattern` port's hardware;
- heads: no head must sit flush. The M4 heads and the wood screws' washer
  heads stand proud inside the cavity, against nothing; the cavity is open
  at the bottom, so a driver reaches them;
- tolerances: none tighter than the shop's default (about +-0.1mm, typical).
  The M4 pattern's 100mm is a spacing the monitor's inserts must meet: the
  4.5mm clearance holes take +-0.25mm of the pattern, more than the default
  holds. No fit and no locating face, so `[fits]` press and close are unused;
- edges: the edges of the top, front, foot and back faces are broken 0.5mm
  (chamfers, `edge`, each measured: `break_top`, `break_front`, `break_foot`,
  `break_back`). The two ribs' outer faces (the stock's own x faces, trimmed to
  the gusset triangle) keep their edges in the model: aicad's chamfer of them
  failed (`feature-failed`, and again beside the other chamfers), so a
  machinist breaks those edges and the gussets' diagonals by hand in the same
  visit, 0.5mm too. Each hole's mouth is deburred, not chamfered: none is
  tapped. The two gussets' tips taper to a feather where the diagonal meets
  the cavity floor's 4mm bull-nose round (a 1.7mm web at the very tip,
  `aicad review` names it): a shape's point, not a wall that carries a screw,
  deburred by hand;
- turned: not applicable, a milled part; standard: the only standard is the
  VESA pattern, from the user (see the intake).

Departures from a skill's convention, and why:
- mounting-and-bracing is written for a shelf that rests on a bracket; this
  bracket hangs from the shelf. The gusset below the arm and the load on a flat
  face carry over (the shelf plate is the arm, 60mm behind the hanging plate,
  its gussets below it and meeting it 52mm out, past half), but the arm-length
  rule (2/3 to 3/4 of a shelf's depth) and the top-screw-within-15mm rule do not
  apply: the plate is sized to the monitor's pattern and its overturning, not to
  the shelf's depth (a 250mm shelf, 68mm of it under the plate). The shelf plate's
  `load="down"` is the prying contact at its front; the weight itself is in the
  rear screws, in tension, which a hole pattern states without a `load=`;
- machining-parts asks every edge broken in the model: the ribs' end faces are
  left to hand deburring (aicad's chamfer of them fails), named above;
- designing-an-object: the object is one Part (the bracket); `parts/mounted.py`
  is the context (the shelf and the monitor, not made) that checks the loads and
  clearances, and `options/bare_l.py` the option compared.
"""
from aicad import (M4, Bolt, Box, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, min_wall, mm)

# A 5mm wood screw for a clearance hole of the ISO 273 sizes (M5: 5.3, 5.5, 5.8mm);
# not in the catalog, so a custom Bolt with the 5mm washer-head screw's numbers (assumed, typical).
WOOD_SCREW = Bolt(name="5x20 wood screw", d=5 * mm, head_d=10 * mm, head_h=4 * mm, nut_af=8 * mm, nut_h=4.7 * mm,
                  clearances={"close": 5.3 * mm, "normal": 5.5 * mm, "loose": 5.8 * mm})

SHELF_T = 18 * mm  # the plywood shelf (given)
SCREW_LENGTH = 20 * mm  # the wood screws, 5 x 20 (assumed)
VESA_SCREW_LENGTH = 16 * mm  # the M4 screws, with their washers (assumed)
TOP_TO_PATTERN = 150 * mm  # the monitor's top edge to its VESA centre (assumed: 24-inch panels run 135 to 170mm)
UNDER_SHELF = 20 * mm  # the monitor's top edge under the shelf's underside (assumed)
MONITOR_KG = 4.0  # given
HANGING_KG = 5.0  # the monitor plus the bracket's 0.9kg, rounded up
CG_OFFSET = 40 * mm  # the monitor's centre of gravity in front of the VESA face (assumed)
DYNAMIC = 2.0  # the knocks of daily use (assumed)
SCREW_PULLOUT_N = 250.0  # a 5x20mm wood screw's pull-out in 18mm plywood, 12mm of thread (assumed, a conservative
#                          typical: not from a table; take the maker's)
SAFETY = 4.0  # the rating over the worst screw's load (assumed)
G = 9.81  # m/s2


class VesaBracket(Part):
    process = "cnc"
    material = "aluminium_6061"

    gussets = True  # a subclass sets False for the bare L (options/bare_l.py)

    width: Length = 130 * mm  # the stock's own width; 100mm of VESA pattern and 15mm either side
    depth: Length = 68 * mm  # front of the hanging plate to the rear of the shelf plate
    height: Length = 235 * mm  # the shelf plate's top to the hanging plate's foot
    plate: Length = 8 * mm  # the hanging plate, along y (a stock plate size)
    top_t: Length = 8 * mm  # the shelf plate, along z
    rib: Length = 8 * mm  # each end gusset's thickness
    corner: Length = 20 * mm  # the cavity's inside corners
    cutter: Length = 16 * mm  # the end mill that cuts the cavity
    root_r: Length = 4 * mm  # its corner radius: the L's inside root
    gusset_y: Length = 52 * mm  # each gusset along the shelf plate, from the hanging plate
    gusset_z: Length = 52 * mm  # and down the hanging plate, from the shelf plate: 45deg
    drop: Length = 170 * mm  # the shelf's underside to the VESA pattern's centre
    pattern: Length = 100 * mm  # the VESA hole spacing (given)
    screw_x: Length = 30 * mm  # the wood screws, either side of the middle
    screw_y_front: Length = 20 * mm  # and from the front, two rows
    screw_y_rear: Length = 56 * mm
    edge: Length = 0.5 * mm  # the edge break
    stock_w: Length = 130 * mm  # the bar: 130 x 70, sawn 240 long
    stock_d: Length = 70 * mm
    stock_l: Length = 240 * mm
    vesa_bolt: Bolt = M4
    wood_screw: Bolt = WOOD_SCREW

    def build(self):
        w, d, h, t, ts, r = self.width, self.depth, self.height, self.plate, self.top_t, self.rib
        # the bar, in the bracket's frame: x across the middle, y from the front (the monitor's face) to the back,
        # z from the foot to the shelf's underside at 0
        self.block = Box(w, d, h).at(0 * mm, d / 2, -h)

        # setup 1, from the back: the cavity between the end ribs, under the shelf plate, open at the foot.
        # Drawn on the back face (n +y, u -x, v +z, at its centre); the roof's two corners are rounded.
        half = w / 2 - r if self.gussets else w / 2 + 5 * mm
        roof = h / 2 - ts
        foot = -h / 2 - 5 * mm
        outline = (Sketch.path(start=(-half, foot)).line_to((-half, roof), key="rib_a").fillet(self.corner)
                   .line_to((half, roof), key="roof").fillet(self.corner).line_to((half, foot), key="rib_b").close())
        self.cavity = Extrude(outline.on(self.block.back), d - t, cut=True)
        # the root of the L, where the cavity's floor (the hanging plate's back) meets its roof: the bull-nose cutter's corner
        self.root = Fillet(self.root_r, edges_between=(self.cavity.end, self.cavity.side["roof"]))

        if self.gussets:
            # each end rib trimmed to a triangle: the diagonal runs from the shelf plate's underside, gusset_y out from
            # the hanging plate, to the hanging plate's back, gusset_z down. Points are (u, v) on the end face,
            # u along y (the left face's u is -y), v up; counterclockwise as drawn on each face.
            def trim(face, sign):
                pts = [(t - d / 2, -ts - self.gusset_z + h / 2), (t + self.gusset_y - d / 2, -ts + h / 2),
                       (d / 2 + 5 * mm, -ts + h / 2), (d / 2 + 5 * mm, -h / 2 - 5 * mm), (t - d / 2, -h / 2 - 5 * mm)]
                pts = [(sign * u, v) for u, v in pts]
                if sign > 0:
                    pts.reverse()
                return Extrude(Sketch.polygon(points=pts).on(face), r, cut=True)

            self.trim_right = trim(self.block.right, 1)
            self.trim_left = trim(self.block.left, -1)

        # the four M4 holes through the hanging plate, on the front face (n -y, u +x, v +z, at its centre)
        centre = -self.drop + h / 2
        s = self.pattern / 2
        self.vesa_holes = Holes(clearance(self.vesa_bolt), at=[(-s, centre - s), (s, centre - s), (-s, centre + s),
                                                              (s, centre + s)]).through(self.block.front)

        # the four wood-screw holes through the shelf plate, on the top face (n +z, u +x, v +y, at its centre)
        rows = (self.screw_y_front - d / 2, self.screw_y_rear - d / 2)
        self.screw_holes = Holes(clearance(self.wood_screw),
                                 at=[(x, v) for v in rows for x in (-self.screw_x, self.screw_x)]).through(self.block.top)

        # setup 2 and the shop's bench: the faces the monitor and the shelf see have their edges broken
        self.break_top = Chamfer(self.edge, edges_of=self.block.top)
        self.break_front = Chamfer(self.edge, edges_of=self.block.front)
        self.break_foot = Chamfer(self.edge, edges_of=self.block.bottom)
        self.break_back = Chamfer(self.edge, edges_of=self.block.back)

        self.port("shelf", self.block.top, load="down")  # the shelf pushes down on the plate where it bears, at the front
        self.port("monitor", self.block.front, load="down")  # the monitor hangs from its screws: down along this face
        self.port("vesa_pattern", self.vesa_holes, hardware=self.vesa_bolt)  # M4 x 0.7, tapped in the monitor
        self.port("fixings", self.screw_holes, hardware=self.wood_screw)  # 5 x 20 wood screws into the shelf

    def checks(self):
        t, d = self.plate, self.depth
        arm = d - t  # the shelf plate's length behind the hanging plate
        cavity_w = self.width - 2 * self.rib
        yield min_wall(0.8 * mm)
        yield check("stock: a 130 x 70 x 240mm bar holds the part, the back skimmed 2mm (typical flat bar)",
                    self.width <= self.stock_w and self.depth <= self.stock_d and self.height <= self.stock_l
                    and self.stock_d - self.depth >= 1 * mm)
        yield check("the cavity's corners: 1.3 times the cutter's radius and a third of its depth or more (typical)",
                    self.corner >= 1.3 * self.cutter / 2 and self.corner >= arm / 3)
        yield check("the cavity is no deeper than 4 times its width, and a hole no deeper than 4 times its diameter (typical)",
                    arm <= 4 * cavity_w and max(self.top_t, t) <= 4 * min(clearance(self.vesa_bolt),
                                                                           clearance(self.wood_screw)))
        yield check("the holes are ISO 273 clearances, a drill's own size: M4 4.5mm, a 5mm screw 5.5mm",
                    clearance(self.vesa_bolt) == 4.5 * mm and clearance(self.wood_screw) == 5.5 * mm)
        yield check("every hole lies inside the cavity's width, clear of the clamped ribs (the VESA pattern and the screws)",
                    self.pattern / 2 + clearance(self.vesa_bolt) / 2 <= cavity_w / 2
                    and self.screw_x + clearance(self.wood_screw) / 2 <= cavity_w / 2)
        yield check("the pattern is centred on the plate's width, with 15mm or more of plate outside each hole",
                    self.width / 2 - self.pattern / 2 >= 15 * mm)
        yield check("the VESA pattern's top holes sit below the shelf plate by their head's room (4mm head, 7mm across)",
                    self.drop - self.pattern / 2 - self.top_t >= self.vesa_bolt.head_d / 2 + 1 * mm)
        yield check("the monitor's top edge hangs clear of the shelf: the pattern's centre is `drop` below the shelf, "
                    "its top edge 150mm above that (assumed), so 20mm or more under the shelf",
                    self.drop - TOP_TO_PATTERN >= UNDER_SHELF)
        yield check("the hanging plate reaches 15mm below the lowest holes (typical edge distance, 3 diameters)",
                    self.height - self.drop - self.pattern / 2 >= 15 * mm)
        yield check("two or more screws up through the shelf plate, 12mm or more from its edges (2 diameters of edge)",
                    self.screw_y_rear + 2 * self.wood_screw.d <= d and self.screw_y_front - t >= 2 * self.wood_screw.d)
        # the rear screws: the weight shared by four, and the monitor's overturning moment about the plate's front
        # edge taken by the two rear screws alone (conservative: the front row and the bracket's own weight help)
        weight = HANGING_KG * G
        tipping = MONITOR_KG * G * CG_OFFSET / (2 * self.screw_y_rear)
        rear = DYNAMIC * (weight / 4 + tipping)
        yield check(f"the rear screws: {rear:.0f}N each (5kg, tipping about the front edge, factor 2) is a quarter or less "
                    f"of an assumed {SCREW_PULLOUT_N:.0f}N pull-out (5x20mm in 18mm plywood)",
                    rear * SAFETY <= SCREW_PULLOUT_N)
        if self.gussets:
            yield check("the gusset meets the shelf plate half its length or more from the hanging plate (typical)",
                        self.gusset_y >= arm / 2)
            yield check("the gusset's diagonal is 45deg (typical)", abs(self.gusset_y - self.gusset_z) < 1 * mm)
            yield check("the gusset is under the shelf plate and stays above the lowest VESA hole's head",
                        self.top_t + self.gusset_z <= self.drop - self.pattern / 2 - self.vesa_bolt.head_d / 2)
            yield check("the end ribs are at least 0.8mm of metal and leave the cavity 100mm wide for the VESA heads",
                        self.rib >= 0.8 * mm and self.width - 2 * self.rib >= self.pattern + 10 * mm)
        yield check("the edge break is 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)
        yield check("M4 x 16: the plate and 6 to 10mm of thread in the monitor (typical VESA inserts)",
                    6 * mm <= VESA_SCREW_LENGTH - t <= 10 * mm)
        yield check("the wood screws: 2 diameters (10mm) or more of thread in the shelf, and 5mm or more of plywood left above them",
                    2 * self.wood_screw.d <= SCREW_LENGTH - self.top_t <= SHELF_T - 5 * mm)
        yield check("the wood screws sit on the roof's flat, clear of its 20mm corner round (no web under 2mm)",
                    self.screw_x + clearance(self.wood_screw) / 2 + 2 * mm <= cavity_w / 2 - self.corner)


__main_part__ = VesaBracket
