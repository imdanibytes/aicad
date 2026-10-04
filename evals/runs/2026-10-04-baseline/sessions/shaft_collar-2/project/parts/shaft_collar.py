"""A clamp-on shaft collar for a 12mm steel shaft: a turned aluminium ring, split
on one side, closed onto the shaft by one M4 socket-head cap screw across the
slit. It stops a pulley sliding along the shaft, grips by friction all round
the shaft (not by a screw point), and comes off again when the screw is
slackened.

Intake:
- purpose: stop a pulley sliding along a 12mm steel shaft on a small machine
  being built (given);
- what it carries: the pulley's axial push on one end face, light, about
  100N (assumed: a small belt-driven pulley); the pulley's hub bears on the
  collar's top face (assumed: either end face would do);
- plain or fancy: plain, a functional machined part (assumed);
- constraints: shaft 12mm steel (given); it must grip hard (given), come off
  again (given: a clamp, not glued or pinned), and not mark or chew up the
  shaft (given: no screw point on the shaft); machined aluminium (given: CNC;
  6061 assumed); the shaft's end is reachable, so a one-piece split ring
  slides on (assumed: otherwise a two-piece collar); the clamp screw's head
  sits below the surface so nothing catches a hand or a sleeve (assumed:
  conventional for a collar on a turning shaft);
- sizes not given, assumed: 30mm outside diameter and 11mm wide (2.5 times
  the bore across and 0.9 times it long: the width is inside machining-parts'
  hub range of 0.6 to 1.2 times, the outside a little over its 2 to 2.4,
  because an M4 head's 8mm counterbore needs the radial room between the
  bore and the outside, see the checks), one M4 screw (ISO 4762).

Bill of materials (bought in, not modelled as parts):
- 1 x M4 x 12 ISO 4762 socket-head cap screw, steel grade 12.9 (assumed),
  tightened to about 3Nm (assumed), in the collar's clamp hole;
- the 12mm steel shaft and the pulley it holds are context, not part of this
  object.

Options considered:
1. a one-piece split-ring clamp collar: a turned ring, a sawn slit, one M4
   screw across it (chosen). It grips by friction round the whole bore, so
   the shaft is not marked; slackening the screw lets the collar slide off;
2. a set-screw collar: a plain ring with an M4 grub screw through its wall
   onto the shaft (modelled in options/shaft_collar_setscrew.py and compared
   below). It is simpler and lighter, but the screw's point digs a flat or a
   dent into the shaft, which is what the user said it must not do, and it
   grips at one point, so it works loose under vibration; rejected on what
   was asked, not on cost;
3. a two-piece clamp collar, two halves and two screws: grips well and fits
   over a shaft whose ends are not reachable, but it is two parts and two
   screws for a job a one-piece collar does, and the shaft's end is free;
   not modelled (it differs only by a second part and screw).
The comparison (aicad compare parts/shaft_collar.py --option "setscrew
options/shaft_collar_setscrew.py"): both are one part and build clean; the
clamp collar is 30mm across and 13.4g (15 of 15 checks), the set-screw ring
28mm across and 14.3g (2 of 2 checks); the clamp has three Holes, three
Chamfers and a slit where the set-screw ring has one Hole and one Chamfer, a
few more features for a grip that differs in kind: one screw's point bears on a
few square millimetres of shaft (and marks it), the closed slit bears the
whole bore (about 38mm of its circumference) on it. The clamp costs 2mm more
outside diameter and the extra cuts; the user's three wants decide it.

The design for machining (machining-parts), rule by rule:
- stock: 32mm round bar, 6061 aluminium (a standard bar diameter): the ring's
  30mm outside is turned from it, 1mm a side to clean up (a check());
- setups: three. 1: on a CNC lathe with a sub-spindle, the bar is held in the
  chuck by its 32mm outside, the datum the faced end (the collar's bottom
  face, z = 0); the end is faced, the bore drilled and bored through to its
  H7 size, the outside turned to 30mm, the outside rim and bore mouth
  chamfered 0.5mm, and the collar parted off 11.3mm long; the sub-spindle
  takes the 30mm outside and faces the other end to 11mm, with the same
  chamfers; nothing is cut under an overhang. 2: on a mill, the collar's two
  end faces (faced in 1, flat and parallel) are gripped in a vise, the bottom
  face against the fixed jaw as the datum, the bore axis horizontal and the
  head side up; from the top the cutter mills the screw's flat 9mm in from
  the axis, and drills the tap drill (3.3mm), the clearance hole (4.5mm) and
  the counterbore (8mm) along the screw's axis; every feature is cut from
  the flat, none through the gripped end faces. 3: on a mill with a slitting
  saw, the collar sits on its screw flat (the datum, on parallels) and is
  held by a strap over the outside's apex (not a cut face); the 0.8mm saw
  comes in from the +x side along the collar's whole width, in the plane of
  the screw's axis; the slit's edges are then deburred by hand;
- inside corners: not applicable: the part is turned, and the only milled cuts
  are a flat (one pass across the whole width, no corner), round holes and a
  sawn slit (a saw leaves no vertical corner); there is no pocket, so no
  cutter radius to round to;
- pocket depth: the counterbore is 4.4mm deep and 8mm across, the clearance
  hole 9mm deep at 4.5mm across (2 times), the tap drill 17.5mm deep at 3.3mm
  across, 5.3 times its diameter: over the 4 times recommended and under the
  10 times typical, and it must be, because one drill through both halves from
  the flat holds their holes in line (the tail half is blind, 8.5mm past the
  axis, so no thread breaks out and the screw's end never shows); a check()
  states it;
- walls: min_wall(0.8mm) in checks(), and three radial walls computed from
  the model's numbers (counterbore to bore, counterbore to outside, tapped
  hole's bottom to outside), each 0.8mm or more;
- holes: the clearance hole is ISO 273's normal 4.5mm (clearance(M4) with
  [fits] clearance 0mm); the tap drill is M4's 3.3mm (4mm less its 0.7mm
  pitch, ISO 261); the thread is M4 x 0.7, named on the port and here, with
  8.5mm drilled in the tail half, so 6.7mm of thread after the tap's runout,
  1.5 to 2 times the diameter (aluminium, typical); the bore and the slit
  are not drill sizes: the bore is bored to the fit below, the slit is a
  saw's width;
- heads: the head is counterbored to DIN 974-1's 8mm for an ISO 4762 M4 cap
  screw, 4.4mm deep (the head 4mm and 0.4mm more), over 4.2mm of material
  between its floor and the slit;
- tolerances: the bore is the only fit: H7 on the 12mm shaft, 12.000 to
  12.018mm (ISO 286), the project's [fits] close at +0.01mm, so the bore is
  12.010mm and the shaft slides in; every other size is at the shop's
  default, about +-0.1mm (the outside diameter, the width, the slit, the
  flat), because nothing else mates;
- edges: the outside rims and bore mouths are chamfered 0.5mm in the turned
  profile; the flat's edge (with the counterbore's mouth) and both slit
  faces' edges (with the tapped hole's entry at the slit) are chamfered
  0.3mm (milled, then hand deburred);
- turned: a Revolve of the half-section with its chamfers in the profile; the
  clamp screw's holes are off the axis and drilled after, in setup 2; there
  is no bolt circle, so no polar pattern;
- standard: the bore follows ISO 286's H7 on the given shaft; no published
  standard fixes the collar's outside (collars are made in many sizes), and
  the screw is ISO 4762 M4 (the catalog).

Loads: the pulley's hub presses on the collar's top face, along the shaft,
about 100N; the face is ported with load="down" (the force the pulley puts on
it, pointing into the face, -z). The collar carries it into the shaft by
friction in the bore: the clamp screw's tension closes the ring onto the
shaft. The clamp screw's hole pattern is a port with hardware=M4 (it takes no
load=). The bore, a curved face, is left unported: a load on it has no one
direction to state."""
from math import hypot, pi

from aicad import M4, Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, check, clearance, fit, min_wall, mm


def dist(x, y):
    """The distance from the shaft's axis of the point (x, y) in the collar's section."""
    return hypot(x / mm, y / mm) * mm


class ShaftCollar(Part):
    shaft: Length = 12 * mm  # the shaft's diameter (given)
    od: Length = 30 * mm  # outside diameter: 2.5 times the bore (assumed; the M4 counterbore's radial room)
    width: Length = 11 * mm  # 0.9 times the bore (assumed, conventional)
    stock_od: Length = 32 * mm  # the round bar it is turned from
    slit: Length = 0.8 * mm  # a slitting saw's thickness
    flat_y: Length = 9 * mm  # the screw's flat, this far from the axis, on the head side
    tail_depth: Length = 8.5 * mm  # the tapped hole's depth past the axis, blind
    turn_break: Length = 0.5 * mm  # the turned rim and bore mouth
    mill_break: Length = 0.3 * mm  # the milled edges (the flat, the counterbore, the slit)
    screw_x: Length = 9.2 * mm  # the clamp screw's axis, this far from the shaft's axis
    cbore_d: Length = 8 * mm  # DIN 974-1's counterbore for an ISO 4762 M4 cap screw (typical shop value)
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    screw_len: Length = 12 * mm  # the clamp screw's length under its head (M4 x 12)
    screw: Bolt = M4

    def build(self):
        rb = fit(self.shaft, "close") / 2  # the bore: H7 on the shaft, +0.01mm from [fits]
        R, h, c = self.od / 2, self.width, self.turn_break
        # the half-section, drawn in (u radius, v height): segments 0 bottom, 1 rim chamfer, 2 outside,
        # 3 rim chamfer, 4 top, 5 bore mouth chamfer, 6 bore, 7 bore mouth chamfer
        section = (Sketch.path(start=(rb + c, 0 * mm)).line_to((R - c, 0 * mm)).line_to((R, c)).line_to((R, h - c))
                   .line_to((R - c, h)).line_to((rb + c, h)).line_to((rb, h - c)).line_to((rb, c)).close())
        self.axial = Datum.axial("+z")
        self.body = Revolve(section.on(self.axial))
        # the slit: a slitting saw from +x, through the whole width, in the plane of the screw's axis
        self.top_plane = Datum.frame(at=(0 * mm, 0 * mm, h), normal="+z")
        # (a 12mm saw path from x = 4, inside the bore, to x = 16, past the outside)
        self.cut_slit = Extrude(Sketch.rect(12 * mm, self.slit).on(self.top_plane, offset=(10 * mm, 0 * mm)), h,
                                cut=True)
        # the screw's flat on the head side: one pass across the whole width, y = -flat_y
        self.head_plane = Datum.frame(at=(0 * mm, -(R + 1 * mm), h / 2), normal="-y")
        self.flat_head = Extrude(Sketch.rect(self.od + 2 * mm, h + 2 * mm).on(self.head_plane), R + 1 * mm - self.flat_y,
                                 cut=True)
        floor = self.flat_head.end
        at = [(self.screw_x, 0 * mm)]
        # the clamp hole, along y from the flat: the tap drill through the head half and blind into the tail half,
        # then the clearance hole to the slit, then the head's counterbore, each at the same at=
        self.tapped = Holes(self.screw.d - self.pitch, self.flat_y + self.tail_depth, at=at).through(floor)
        self.clear = Holes(clearance(self.screw), self.flat_y, at=at).through(floor)
        self.cbore = Holes(self.cbore_d, self.screw.head_h + 0.4 * mm, at=at).through(floor)
        # break the edges: the flat's (with the counterbore's mouth) and the slit's (with the tapped hole's entry)
        self.flat_edge = Chamfer(self.mill_break, edges_of=self.flat_head.end)
        self.slit_edge_head = Chamfer(self.mill_break, edges_of=self.cut_slit.side["+v"])  # the tail half's face
        self.slit_edge_tail = Chamfer(self.mill_break, edges_of=self.cut_slit.side["-v"])  # the head half's face
        self.port("thrust", self.body.side[4], load="down")  # the pulley's hub bears on the top face, along -z
        self.port("clamp", self.tapped, hardware=self.screw)  # M4 x 0.7, tapped in the tail half

    def checks(self):
        bore = fit(self.shaft, "close")
        rb = bore / 2
        R = self.od / 2
        tap = self.screw.d - self.pitch
        cbore_h = self.screw.head_h + 0.4 * mm  # DIN 974-1: the head's height and 0.4mm more
        floor_y = self.flat_y - cbore_h  # the counterbore's floor, this far from the axis on the head side
        thread = self.tail_depth - self.slit / 2 - self.pitch  # drilled past the slit, less the tap's runout
        tip = self.screw_len - floor_y  # the screw's tip, this far from the axis on the tail side
        yield min_wall(0.8 * mm)
        # radial walls: the distance from each hole's edge to the bore or the outside, from the model's own numbers
        yield check("wall between the counterbore and the bore: 0.8mm or more",
                    dist(self.screw_x - self.cbore_d / 2, floor_y) - rb >= 0.8 * mm)
        yield check("wall between the counterbore's far edge and the outside: 0.8mm or more",
                    R - dist(self.screw_x + self.cbore_d / 2, floor_y) >= 0.8 * mm)
        yield check("wall between the tapped hole's blind end and the outside: 0.8mm or more",
                    R - dist(self.screw_x + tap / 2, self.tail_depth) >= 0.8 * mm)
        yield check("the collar fits its stock: 30mm turned from 32mm round bar, 1mm a side to clean up (typical)",
                    self.od <= self.stock_od - 2 * mm and self.width < self.stock_od)
        yield check("outside 2 to 2.6 times the bore (a hub's 2 to 2.4, a little more for the counterbore's room), "
                    "width 0.6 to 1.2 times it (typical)",
                    2 * self.shaft <= self.od <= 2.6 * self.shaft and 0.6 * self.shaft <= self.width <= 1.2 * self.shaft)
        yield check("the bore is H7 on the shaft: 12.000 to 12.018mm (ISO 286)",
                    self.shaft <= bore <= self.shaft + 0.018 * mm)
        yield check("the slit stays open when clamped: it closes the bore's clearance (pi times its diametral gap) "
                    "and 0.3mm or more is left, so the screw clamps rather than bottoms out",
                    self.slit - pi * (bore - self.shaft) >= 0.3 * mm)
        yield check("the head's counterbore is DIN 974-1's 8mm for an M4 cap screw, over the head's 7mm",
                    self.cbore_d == 8 * mm and self.cbore_d > self.screw.head_d)
        yield check("at least 3mm of material under the counterbore, to the slit (typical)",
                    floor_y - self.slit / 2 >= 3 * mm)
        yield check("the tap drill is the screw's diameter less its pitch (ISO coarse, 3.3mm for M4)",
                    abs(tap - 3.3 * mm) < 0.01 * mm)
        yield check("usable thread 1.5 to 2 times the screw's diameter (aluminium, typical), after the tap's runout",
                    1.5 * self.screw.d <= thread <= 2 * self.screw.d)
        yield check("the M4 x 12 screw's tip stays inside the thread, short of the runout",
                    tip <= self.slit / 2 + thread)
        yield check("tap drill depth at most 10 times its diameter (5.3 times: one drill holds both halves in line)",
                    self.flat_y + self.tail_depth <= 10 * tap)
        yield check("the clamp hole is 2.5mm or more across, the smallest drilled feature (typical)",
                    tap >= 2.5 * mm)


__main_part__ = ShaftCollar
