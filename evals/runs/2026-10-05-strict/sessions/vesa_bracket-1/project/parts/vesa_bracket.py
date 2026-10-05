"""A machined aluminium bracket that hangs a 24-inch monitor under a plywood
shelf by its VESA 100 x 100 holes, in place of the monitor's stand.

Intake:
- purpose: hang one 24-inch monitor under the shelf above a desk, instead of
  on its stand (given);
- what it carries: the monitor, about 4kg (given), hanging 50mm in front of
  the bracket's face (its centre of gravity, assumed), with a design load of
  4 times its weight, since it hangs over a desk every day (assumed);
- the monitor's mount: VESA 100 x 100mm holes on its back, M4 screws (given:
  "the usual VESA holes, 100 by 100mm"; M4 is the standard's screw, assumed);
  the holes' centre 160mm below the monitor's top edge, a typical 24-inch
  panel 325mm tall (assumed);
- the shelf: 18mm plywood (given), 300mm deep (assumed); the bracket's face
  30mm behind the shelf's front edge (assumed); the monitor's top 15mm under
  the shelf (assumed); a wood screw into plywood, not a through-bolt (assumed);
- plain or fancy: plain, a functional machined part (assumed);
- process and material: CNC machined, aluminium 6061 (given); an end mill of
  20mm for the pockets (assumed); no finish named (an anodised or bare finish
  is the shop's choice, assumed).

Bill of materials (bought in, not modelled as parts):
- 4 x M4 x 20mm cap or pan head screws, ISO 4762 or 7380, from the bracket's
  back into the monitor's VESA holes (a VESA M4 screw is the plate's 8mm plus
  at least 10mm of thread for the monitor's boss; the monitor's own tapped
  holes);
- 4 x 4 x 20mm pan head wood screws (about #8), up through the flange into the
  plywood, with a flat washer each: 12mm of thread in 18mm ply, 6mm left
  above it (checked below); 4mm wood screw fits a 4.5mm clearance hole;
- the shelf's own support (its brackets or cleats to the wall) is not part of
  this: the shelf must carry the monitor, the bracket (about 1kg) and its own
  weight.

Options considered (aicad compare parts/vesa_bracket.py --option "plain
options/plain_l.py"):
1. a gusseted L: an 8mm leg and flange, with two 8mm gusset webs under the
   flange at its ends (chosen, for the reasons under 2);
2. a plain 12mm L with no gusset (options/plain_l.py, 24mm screws for its
   12mm flange): no gusset features, the same two setups; compare says the
   bracket is 1329g against 941g (41% heavier, 389g more) and passes 15
   checks to the gusseted L's 18 (it has no gusset checks), the lints the
   same (the one allowed load-on-brace); a bare L bends at its corner under
   a load pulling at an offset, which the gussets stiffen in 8mm of metal
   instead of 12mm; the gusseted L is the conventional shape and 29% lighter,
   at two more features and two fillets (chosen: the gusset);
3. (not modelled) a bent 3mm steel angle with slots: much cheaper, but the
   user asked for machined aluminium, and it has no stiff corner.
The compare sheet is out/compare/compare.png (and compare.md).

How it hangs (mounting-and-bracing), the load path:
- the monitor's weight pulls down on the leg's front face (the `monitor` port,
  load="down": along the face, as a wall's face holds a bracket up), through
  the four M4 screws; down the leg, round the corner, into the flange; the
  four wood screws hold the flange up against the shelf's underside
  (the `shelf` port, load="up": the shelf holds the bracket up);
- the monitor hangs from its screws: the force on the flange's top face runs
  away from the face, not into it, so the lint load-on-brace says the bracket
  "hangs from its fixings". That is true here and by design (nothing can rest
  on a face under a shelf), so it is allowed on that one port, narrowly; the
  shelf's four screws are then in tension, which is what the check on their
  pull-out is for;
- the load's offset (the monitor's centre of gravity is 50mm in front of the
  leg) bends the leg at its root: the two gussets stiffen that corner and
  press the flange's front against the shelf, the rear screws pulling.

The design for machining (machining-parts), rule by rule:
- stock: 6061 bar 150 x 75mm, sawn 260mm long (a block; the bracket's
  envelope is 140 x 55 x 250mm), so the part is inside it with 5mm a side in
  x for the vice and 5mm in z for facing; the leg's thickness is not a stock
  size, because the block is milled down to it (the cost of one piece: the
  alternative, an 8mm plate leg and a separate flange, would need a joint
  that carries the whole load through screws);
- setup 1: the block lies on its 150mm face, its 75mm sides gripped in the vice
  (150mm across, 5mm margin each side); datum the block's underside, which
  becomes the leg's front face; the cutter comes down from the back (+y): the
  pocket between the gussets (47mm deep, 124mm wide) and the step down to
  the flange's underside, the gussets' outlines and the 8mm floor round the
  leg's back; the four VESA holes drilled through the leg from the same side;
  the leg's thickness is therefore measured from the datum, the stock's own
  face;
- setup 2: the block stands on its end, gripped across the 150mm faces
  (the vice grips the margins left in setup 1, where nothing is cut); the
  cutter comes down on the flange's top, to the ends: the flange's four
  4.5mm holes and the flange's end; the outline's 5mm margins and the end's
  2mm of facing stock are cut off last; no feature is cut through a clamped
  face; the four chamfers and the hole edges are broken at the same time;
- the gussets' inside corners (where a gusset's inner face meets the flange's
  underside) are 16mm round: 1.3 times the 20mm cutter's 10mm radius is 13mm,
  and a third of the pocket's 47mm depth is 15.7mm; the leg-to-flange corner
  is a floor corner and is 8mm round (a bull-nose cutter leaves it);
- the pocket (between the gussets) is 47mm deep and 124mm wide; each hole is
  8mm deep, under 4 times its diameter;
- walls: the thinnest is 8mm; min_wall(0.8mm) in checks();
- holes: the four M4 clearance holes are 4.5mm (ISO 273 medium), the four
  wood screw holes are 4.5mm too; no threads (the monitor's holes are
  tapped, not these), so there is no tapped hole to chamfer; each hole's
  mouth, on both faces, is chamfered 0.3mm; no heads sit below the surface (the
  M4 heads are on the leg's back, in free air, the wood screws' heads under
  the flange, in free air);
- tolerances: nothing is tighter than the shop's default of about 0.1mm: the
  monitor's pitch is held by the monitor's own screws in 4.5mm holes (0.5mm
  of slack), the wood screws by the plywood; the project's [fits] are the
  machined ones, none used;
- every outside edge is broken with a 0.5mm chamfer (the leg's and flange's
  faces and sides, the gussets' slopes); the leg and flange meet in an 8mm
  round.

The VESA mount follows VESA FDMI (MIS-D, 100 x 100mm pattern, M4 screws),
the sizes in the constants below; the user gave the pattern (100 by 100).
"""
from aicad import (M4, Assembly, Bolt, Box, Chamfer, Datum, Extrude, Fillet, Holes, Length, Part, Sketch, check,
                   clearance, gap, joint, min_wall, mm, no_interference)

# VESA FDMI (MIS-D): 100mm pitch square, M4 screws (the user gave the 100 x 100)
VESA_PITCH = 100 * mm
VESA_SCREW = M4
# a 4mm wood screw (pan head, about #8): catalog has none, so its holes come from a custom Bolt
WOOD_SCREW = Bolt(name="WOOD_4x20", d=4 * mm, head_d=8 * mm, head_h=3.1 * mm, nut_af=7 * mm, nut_h=3.2 * mm,
                  clearances={"close": 4.3 * mm, "normal": 4.5 * mm, "loose": 5.0 * mm})
PLY = 18 * mm  # the shelf (given)
# the loads: assumed, to a design load of four times the weight (a person is under it every day)
MONITOR_KG = 4.0  # given
G = 9.81  # m/s2
SAFETY = 4.0  # assumed
COG_OFFSET = 50 * mm  # the monitor's centre of gravity in front of the leg's face (assumed)
YIELD_MPA = 240.0  # 6061-T6 minimum yield (typical)
PLY_HOLD_N_PER_MM = 20.0  # wood screw pull-out, per mm of thread in plywood (assumed, conservative typical)
CUTTER = 20 * mm  # the end mill for the pockets (assumed)


class VesaBracket(Part):
    process = "cnc"
    material = "aluminium_6061"
    ribbed = True  # two gusset webs under the flange; the plain option (options/plain_l.py) has none
    width: Length = 140 * mm  # across (x): the pattern's 100mm and a 20mm margin each side (assumed)
    thick: Length = 8 * mm  # the leg, along y (a stock size would be 8mm plate; it is milled from a block)
    flange: Length = 8 * mm  # the flange
    depth: Length = 55 * mm  # the flange, front to back (y)
    height: Length = 250 * mm  # leg and flange, bottom to the flange's top
    corner: Length = 8 * mm  # the leg-to-flange inside corner, a floor corner (a bull-nose cutter)
    vesa_drop: Length = 175 * mm  # the VESA centre below the flange's top: 15mm clear + 160mm of monitor top
    rib_t: Length = 8 * mm  # a gusset web
    rib_run: Length = 36 * mm  # the gusset along the flange, from the leg
    rib_drop: Length = 36 * mm  # the gusset down the leg
    rib_corner: Length = 16 * mm  # the gusset's vertical inside corners: 1.3 x the cutter's radius, a third of the pocket
    screw_x: Length = 38 * mm  # the flange's screws, each side of the centre
    screw_y1: Length = 24 * mm  # and from the leg's front face (rows)
    screw_y2: Length = 44 * mm
    screw_len: Length = 20 * mm  # the wood screws' length (4 x 20mm)
    stock_x: Length = 150 * mm  # the bar
    stock_y: Length = 75 * mm
    stock_z: Length = 260 * mm
    break_d: Length = 0.5 * mm  # edge break
    hole_break: Length = 0.3 * mm
    screw: Bolt = M4

    def build(self):
        H, t, f, D = self.height, self.thick, self.flange, self.depth
        # drawn on a plane square to x (n +x, u +y, v +z), at the left side, extruded along +x across the width
        self.side_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
        self.profile = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((t, 0 * mm), key="foot")
            .line_to((t, H - f), key="back").fillet(self.corner)
            .line_to((D, H - f), key="under")
            .line_to((D, H), key="end")
            .line_to((0 * mm, H), key="shelf")
            .close(key="front")
            .on(self.side_plane),
            self.width)
        s = self.profile.side
        # breaks on the outside edges (the side chamfers first, then each edge pair: a whole face at once fails)
        d = self.break_d
        self.break_start = Chamfer(d, edges_of=self.profile.start)
        self.break_end_ = Chamfer(d, edges_of=self.profile.end)
        self.break_front_foot = Chamfer(d, edges_between=(s["front"], s["foot"]))
        self.break_front_shelf = Chamfer(d, edges_between=(s["front"], s["shelf"]))
        self.break_shelf_end = Chamfer(d, edges_between=(s["shelf"], s["end"]))
        self.break_end_under = Chamfer(d, edges_between=(s["end"], s["under"]))
        self.break_foot_back = Chamfer(d, edges_between=(s["foot"], s["back"]))
        if self.ribbed:
            self.rib_l_plane = Datum.frame(at=(-self.width / 2, 0 * mm, 0 * mm), normal="+x")
            self.rib_r_plane = Datum.frame(at=(self.width / 2 - self.rib_t, 0 * mm, 0 * mm), normal="+x")
            tri = [(t, H - f), (t, H - f - self.rib_drop), (t + self.rib_run, H - f)]
            self.rib_l = Extrude(Sketch.polygon(points=tri).on(self.rib_l_plane), self.rib_t)
            self.rib_r = Extrude(Sketch.polygon(points=tri).on(self.rib_r_plane), self.rib_t)
            self.break_rib_l = Chamfer(d, edges_between=(self.rib_l.side[1], self.rib_l.end))
            self.break_rib_r = Chamfer(d, edges_between=(self.rib_r.side[1], self.rib_r.start))
            self.break_rib_l_out = Chamfer(d, edges_between=(self.rib_l.side[1], self.rib_l.start))
            self.break_rib_r_out = Chamfer(d, edges_between=(self.rib_r.side[1], self.rib_r.end))
            self.rib_corner_l = Fillet(self.rib_corner, edges_between=(self.rib_l.end, s["under"]))
            self.rib_corner_r = Fillet(self.rib_corner, edges_between=(self.rib_r.start, s["under"]))
        # the front face (n -y, u +x, v +z), centred at the middle of the leg's height: the VESA square
        vz = H - self.vesa_drop - H / 2  # the pattern's centre, from the face's centre
        half = VESA_PITCH / 2
        at = [(x, vz + v) for x in (-half, half) for v in (-half, half)]
        self.vesa_holes = Holes(clearance(VESA_SCREW), at=at).through(s["front"])
        self.break_vesa = Chamfer(self.hole_break, edges_between=(s["front"], self.vesa_holes.wall))
        self.break_vesa_back = Chamfer(self.hole_break, edges_between=(s["back"], self.vesa_holes.wall))
        # the flange's top (n +z, u +x, v +y), centred at y = depth / 2: wood screws up through it
        sy = [self.screw_y1 - D / 2, self.screw_y2 - D / 2]
        sat = [(x, y) for x in (-self.screw_x, self.screw_x) for y in sy]
        self.shelf_holes = Holes(clearance(WOOD_SCREW), at=sat).through(s["shelf"])
        self.break_shelf_holes = Chamfer(self.hole_break, edges_between=(s["shelf"], self.shelf_holes.wall))
        self.break_shelf_holes_under = Chamfer(self.hole_break, edges_between=(s["under"], self.shelf_holes.wall))
        self.port("monitor", s["front"], load="down")  # the monitor hangs on the face, along it
        self.port("shelf", s["shelf"], load="up")  # the shelf holds the flange up, through its screws
        self.allow("load-on-brace", on=self.shelf,
                   reason="the flange hangs from its wood screws under the shelf: the load runs away from the face, "
                          "by design (nothing can rest on a face under a shelf); the screws' pull-out is checked")
        self.port("vesa", self.vesa_holes, hardware=VESA_SCREW)  # M4 x 20, into the monitor's tapped holes
        self.port("shelf_screws", self.shelf_holes, hardware=WOOD_SCREW)  # 4 x 20 wood screws into the plywood

    # the load path, in newtons and millimetres
    def design_force(self):
        return SAFETY * MONITOR_KG * G

    def leg_stress(self):
        """Bending plus tension at the leg's root, N/mm2, at the design load."""
        F, e, w, t = self.design_force(), (COG_OFFSET + self.thick / 2) / mm, self.width / mm, self.thick / mm
        return F / (w * t) + 6 * F * e / (w * t * t)

    def screw_pull(self):
        """The worst shelf screw's tension, N, at the design load: the weight shared by four, plus the moment of the
        monitor's offset about the flange's front edge, shared by the rows in proportion to their distance."""
        F, e = self.design_force(), COG_OFFSET / mm
        y1, y2 = self.screw_y1 / mm, self.screw_y2 / mm
        extra = F * e * max(y1, y2) / (2 * (y1 * y1 + y2 * y2))
        return F / 4 + extra

    def thread_in_ply(self):
        return self.screw_len - self.flange

    def checks(self):
        t, f, D, H, W = self.thick, self.flange, self.depth, self.height, self.width
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical); the thinnest is the 8mm leg
        yield check("stock 150 x 75 x 260mm: the part's width keeps 5mm a side for the vice, its depth and height "
                    "are inside with 5mm to face",
                    W <= self.stock_x - 10 * mm and D <= self.stock_y - 5 * mm and H <= self.stock_z - 5 * mm)
        yield check("VESA MIS-D: 100mm square of M4 holes, centred across, at least 2 hole diameters from every edge "
                    "of the leg and below the flange",
                    (W - VESA_PITCH) / 2 >= 2 * clearance(VESA_SCREW)
                    and (H - self.vesa_drop) - VESA_PITCH / 2 >= 2 * clearance(VESA_SCREW)
                    and self.vesa_drop - VESA_PITCH / 2 >= f)
        yield check("the flange's wood screws are at least 2 hole diameters from its end, and their heads 3mm "
                    "from the gussets' corner rounds",
                    D - self.screw_y2 >= 2 * clearance(WOOD_SCREW)
                    and W / 2 - self.rib_t - self.rib_corner - self.screw_x - WOOD_SCREW.head_d / 2 >= 3 * mm)
        yield check("wood screw thread in the plywood: 10mm or more, and at most 2/3 of the 18mm ply, so its point "
                    "stays well short of the shelf's top face (typical)",
                    10 * mm <= self.thread_in_ply() <= PLY * 2 / 3 + 0.001 * mm)
        yield check("the worst shelf screw's pull at 4 times the monitor's weight is within half of 20N per mm of "
                    "thread in plywood (the holding is assumed, so half of it is used)",
                    self.screw_pull() <= PLY_HOLD_N_PER_MM * (self.thread_in_ply() / mm) / 2)
        yield check("the leg's bending plus tension at its root at 4 times the weight stays under the 6061-T6 yield "
                    "(240 MPa, typical)",
                    self.leg_stress() <= YIELD_MPA)
        if self.ribbed:
            yield check("the gussets are below the flange and meet it at half its length or more from the leg "
                        "(typical)",
                        t + self.rib_run >= (D - t) / 2 and self.rib_drop > 0 * mm)
            yield check("gusset corners: at least 1.3 times the 20mm cutter's radius and a third of the 47mm "
                        "pocket's depth (typical)",
                        self.rib_corner >= 1.3 * CUTTER / 2 and self.rib_corner >= (D - t) / 3)
            yield check("the pocket between the gussets is no deeper than 4 times its width (typical)",
                        D - t <= 4 * (W - 2 * self.rib_t))
        yield check("each hole is under 4 times its diameter deep (typical), and the leg and flange thick enough "
                    "to hold it",
                    max(t, f) <= 4 * min(clearance(VESA_SCREW), clearance(WOOD_SCREW)))
        yield check("holes are ISO 273 medium clearances, M4 4.5mm (a 4mm wood screw takes 4.5mm too)",
                    clearance(VESA_SCREW) == 4.5 * mm and clearance(WOOD_SCREW) == 4.5 * mm)
        yield check("the corner between leg and flange is a round of at least 8mm (a bull-nose cutter's floor "
                    "corner), not sharp",
                    self.corner >= 8 * mm)


class Shelf(Part):
    """The plywood shelf, as a context piece: its underside is where the bracket hangs."""

    process = "none"
    material = "plywood"
    width: Length = 700 * mm
    depth: Length = 300 * mm
    thick: Length = PLY

    def build(self):
        self.board = Box(self.width, self.depth, self.thick)
        self.port("underside", self.board.bottom)  # no load stated: a context part, its supports are not modelled


class Monitor(Part):
    """A 24-inch monitor as a block: 540 x 50 x 325mm, 4kg, its VESA centre 160mm below the top."""

    process = "none"  # bought in
    material = "monitor_24in"  # the project's density: 4kg for this block
    width: Length = 540 * mm
    depth: Length = 50 * mm
    height: Length = 325 * mm
    vesa_drop: Length = 160 * mm  # the VESA centre below the top edge

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        self.port("back", self.body.back, load="up")  # the bracket holds it up, along its back
        self.port("top", self.body.top)


class Hung(Assembly):
    """The bracket screwed under the shelf with the monitor on its VESA face, to check the clearances and the load."""

    setback = 30 * mm  # the bracket's face behind the shelf's front edge (assumed)
    bracket_kind = VesaBracket  # the option file swaps it

    def build(self):
        self.shelf = Shelf()
        self.bracket = self.bracket_kind()
        self.monitor = Monitor()
        b, m, sh = self.bracket, self.monitor, self.shelf
        # the flange's top centre is depth/2 behind the face: the shelf's underside has v along +y from its centre
        joint(self.shelf.underside, self.bracket.shelf,
              offset=(0 * mm, -sh.depth / 2 + self.setback + b.depth / 2, 0 * mm))
        # the leg's face centre is H/2 up; the pattern's centre H - vesa_drop up; the monitor's face centre sits
        # (m.vesa_drop - m.height/2) above its own pattern's centre
        joint(self.bracket.monitor, self.monitor.back,
              offset=(0 * mm, (b.height - b.vesa_drop - b.height / 2) + (m.vesa_drop - m.height / 2), 0 * mm))

    def checks(self):
        yield gap(self.shelf.underside, self.bracket.shelf, at_most=0.01 * mm)
        yield gap(self.shelf.underside, self.monitor.top, at_least=10 * mm, at_most=20 * mm)
        yield no_interference(self.monitor, self.bracket)
        yield no_interference(self.monitor, self.shelf)
        yield no_interference(self.bracket, self.shelf)


__main_part__ = Hung
