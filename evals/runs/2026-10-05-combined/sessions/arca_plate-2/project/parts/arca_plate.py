"""An Arca-Swiss camera plate: it clicks into a tripod head's Arca-Swiss
clamp, screws into the camera's 1/4-20 tripod socket, and a stop lip at one
end keeps it from twisting on the camera when the lens is tilted up or down.

Intake (given = the user's words, assumed = the conventional answer):
- purpose: a quick-release plate that fits an Arca-Swiss tripod head's clamp
  (given); it screws into the camera's tripod socket (given);
- must not twist on the camera when the lens is tilted up or down (given):
  answered by a stop lip against the camera base's end face (assumed: the
  base's end is flat and square; the user named no camera);
- machined aluminium 6061 (given); process cnc (given: "machined");
- about 90mm long, the length of the camera's base (given): the plate's flat
  camera face is 90mm, the stop lip stands 3mm beyond it (assumed), so the
  plate is 93mm over all;
- camera: 1/4-20 UNC tripod socket, central on the base, about 5.5mm of
  thread deep (assumed: the universal tripod thread; the user named no
  camera, so check the manual's depth); the base carries the camera's
  weight on the plate's flat face (assumed: a camera of about 1 to 2kg);
- plain or fancy: plain, functional (assumed); no rubber pad, no L-bracket;
- the dovetail (assumed from the Arca-Swiss clamp's usual size; aicad's
  catalog has no Arca-Swiss entry and the skills hold no table for it, so
  every value here is typical, not from a drawing): 38mm across at its
  widest, two 45deg bevels each 3.5mm deep and 3.5mm tall above a 1.5mm
  vertical land, so the plate is 31mm across above the bevels; the plate is
  12mm thick; the bevel is the clamp jaws' seat, wide at the clamp's side
  so the jaws' lips overhang it and the plate cannot lift out of the clamp.

Standard: the Arca-Swiss dovetail (a maker's de facto standard, not a
published one; named here, values typical, constants below).

Bill of materials (bought in):
- 1 x 1/4-20 UNC low-head socket cap screw, 12.7mm (1/2in) long, head 9.5mm
  across and 4mm high (assumed; or a captive tripod screw with a D-ring);
  it passes up through the 6.6mm hole into the camera's socket.

Options considered:
1. a stop lip at the end (chosen): a 3mm upstand across the neck at one end;
   the camera's base butts against it, so the plate cannot rotate about the
   screw, whatever camera: it uses nothing but the base's flat end face.
2. an anti-twist dowel pin 25mm from the screw (options/arca_plate_pin.py):
   the same plate with no lip, a 3mm H7 hole for a dowel that enters a
   matching hole in the camera. Only a camera with that hole accepts it (the
   user named no camera), so it is not the answer for an unknown camera.
   aicad compare parts/arca_plate.py --option "pin options/arca_plate_pin.py":
   the lip plate is 93 x 38 x 15mm, 97.9g, 15 checks and no lints; the pin
   plate is 90 x 38 x 12mm, 93.9g, 15 checks and no lints; they differ by
   the lip (a Box and a chamfer) against a third Holes (the dowel's hole).
   The lip costs 3mm of length and 4g and needs a face pocket (a second cut),
   and works on any camera; the pin is the plainer plate but fits only a
   camera with the hole.
3. a slot for the screw instead of a hole (balance adjustment): rejected, the
   lip fixes the plate's place on the base, so there is nothing to adjust
   (aicad cannot give a slot a hardware= port, only a Holes feature, so it is
   also not expressible with the screw named on its port).

Load: the camera sits on the plate's flat top (the camera port, load "down").
The tripod head's jaws grip the two 45deg bevels (jaw_right and jaw_left,
each loaded square into its face, along the bevel's inward normal: the jaw's
lip presses down and in on it). The plate's underside is not a seat: the clamp
holds the plate by its bevels. aicad has no clamp part here, so the loads are
stated on the plate's own faces and the jaws are not modelled.

The design for machining (machining-parts), rule by rule:
- stock: 15 x 40mm 6061 flat bar, sawn 103mm long (a 5mm clamping margin at
  each end of the 93mm plate); the bar's own underside is the plate's
  underside (not machined) and its own top face is the lip's top, so the
  plate's 12mm and the lip's 3mm are the bar's 15mm; width 38mm, so each long
  side is machined 1mm in;
- setup 1, camera face up: the bar lies on parallels in a vice, gripped by its
  two end faces (the 5mm margins, which are cut off in setup 2); datum the
  bar's underside, every depth measured down from the top face. Cut from
  above: the 3mm face pocket that leaves the lip (it runs out through both
  long sides, so it has no vertical inside corner, and its 3mm depth is under
  4 times its width), then the long sides: the 1.5mm land, the 45deg bevel
  (a 45deg chamfer mill, reached from above: the bevel faces up and out, no
  undercut) and the neck, and the top edge breaks. No feature is cut through
  the clamped end faces;
- setup 2, the plate turned over: gripped by soft jaws cut to the dovetail
  (they grip the two bevels and lands, which nothing cuts in this setup); the
  lip hangs in a relief in the jaws' floor; datum the underside, now facing
  up. Cut from above: the 11mm counterbore (DIN 974-1's M6 value, typical:
  the head is 9.5mm), 4.4mm deep, the 6.6mm hole through, the ends cut off
  to 93mm and their edges broken, the mouths and bottom edges broken. Two
  setups, none through a clamped face;
- inside corners: none vertical: the face pocket opens through both sides, the
  lip's base meets the pocket floor at a floor corner (as the end mill leaves
  it), the counterbore and hole are round;
- the hole is the screw's ISO 273 medium clearance (6.6mm, the M6 value for
  the nearest ISO size: standard drill, typical), drilled so [fits] clearance
  is 0mm; the thread is the camera's 1/4-20 UNC (named on the port: aicad has
  no threads), the plate has no tapped hole;
- the screw's head is 4mm tall, counterbored 4.4mm so it sits 0.4mm below the
  underside and the plate seats in the clamp; 7.6mm of plate stays under the
  counterbore (3mm or more); the 12.7mm screw reaches 5.1mm above the top
  face, into the camera's socket (a camera's socket is about 5.5mm deep:
  assumed, check the manual: it must not bottom out and lift the base off
  the plate);
- every outside edge is broken with a 0.4mm chamfer (the lip's too, and the
  hole's mouths); the land is 1.5mm so 1.1mm of it stays flat;
- tolerances: the shop default (about +-0.1mm) everywhere except the
  dovetail's width, a locating face against the clamp: 37.9 to 38.0mm (never
  over 38.0, so it enters any 38mm clamp; typical, assumed), stated in a
  check(); [fits] press and close are the machined values and unused.

Checks that cannot fail under +-10% of any length param (aicad test
--strict) and why their margins are what they are: the face pocket's depth
against 4 times its width, and the counterbore's depth against 4 times its
diameter (3mm against 124mm, 4.4mm against 44mm: the rules are stated, the
bar is 15mm thick so no edit of the sizes reaches them); the stop's height of
2 to 4mm (a stop needs at least 2mm to bear on a base's end face and the
camera's lower edge rounds off past 4mm; 3mm sits mid-band, so +-10% stays
inside it, and a lip of 5mm or 1mm fails it); the lip's width equal to the
neck's (a construction guard: both come from the same width and bevel, so it
fails only if the model's wiring breaks, and no -o can break it).

Review (reviewing-a-design): objections raised and answered in the answer."""
from aicad import Bolt, Box, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, gap, min_wall, mm

# The Arca-Swiss dovetail: no published drawing in aicad's sources; typical values.
ARCA_WIDTH = 38 * mm  # across the dovetail at its widest, typical of Arca-Swiss clamps (maker's listings)
ARCA_BEVEL = 3.5 * mm  # each bevel's depth and height: 45deg, typical
ARCA_LAND = 1.5 * mm  # the vertical land under the bevel, typical
STOCK_T = 15 * mm  # 6061 flat bar, a common thickness
STOCK_W = 40 * mm  # flat bar width, a common size
STOCK_L = 103 * mm  # sawn from the bar: the plate's 93mm and a 5mm margin each end
CAMERA_SOCKET = 5.5 * mm  # a tripod socket's usable thread depth, typical (assumed; check the manual)

# 1/4-20 UNC: not in aicad's catalog. d = 1/4in; 6.6mm is the ISO 273 medium clearance drill (M6's), typical.
UNC_QUARTER = Bolt(name="1/4-20 UNC", d=6.35 * mm, head_d=9.5 * mm, head_h=4 * mm, nut_af=11 * mm, nut_h=5.5 * mm,
                   clearances={"close": 6.5 * mm, "normal": 6.6 * mm, "loose": 7 * mm})


class ArcaPlate(Part):
    length: Length = 90 * mm  # the camera face: the length of the camera's base (given)
    width: Length = ARCA_WIDTH
    thick: Length = 12 * mm
    land: Length = ARCA_LAND
    bevel: Length = ARCA_BEVEL
    lip_t: Length = 3 * mm  # the stop lip's thickness along the plate, typical
    lip_h: Length = 3 * mm  # how far it stands above the camera face, typical
    cbore_d: Length = 11 * mm  # DIN 974-1's counterbore for an M6 cap screw, typical shop value
    cbore_h: Length = 4.4 * mm  # the counterbore's depth: the head's 4mm and 0.4mm more
    edge: Length = 0.4 * mm  # the edge break
    screw_len: Length = 12.7 * mm  # 1/2in screw, under the head
    screw: Bolt = UNC_QUARTER

    @property
    def tail(self):
        """How far the plate runs beyond the 90mm camera face: the stop lip's thickness."""
        return self.lip_t

    def build(self):
        w2, n2 = self.width / 2, self.width / 2 - self.bevel
        prof = (Sketch.path(start=(-w2, 0 * mm)).line_to((w2, 0 * mm), key="bottom").line_to((w2, self.land), key="land_r")
                .line_to((n2, self.land + self.bevel), key="bevel_r").line_to((n2, self.thick), key="neck_r")
                .line_to((-n2, self.thick), key="top").line_to((-n2, self.land + self.bevel), key="neck_l")
                .line_to((-w2, self.land), key="bevel_l").close(key="land_l"))
        self.frame = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.plate = Extrude(prof.on(self.frame), self.length + self.tail)
        p = self.plate
        top, bottom = p.side["top"], p.side["bottom"]
        self.build_stop(top, 2 * n2)
        self.break_ends = Chamfer(self.edge, edges_of=p.end)
        self.break_start = Chamfer(self.edge, edges_of=p.start)
        self.break_top = Chamfer(self.edge, edges_of=top)
        self.break_bottom = Chamfer(self.edge, edges_of=bottom)
        if hasattr(self, "lip"):
            self.break_lip = Chamfer(self.edge, edges_of=self.lip.top)
        at = [(self.tail / 2, 0 * mm)]  # the screw: central on the 90mm camera face; the underside's u runs -x and its centre is tail/2 +x of that
        self.cbore = Holes(self.cbore_d, self.cbore_h, at=at).through(bottom)
        self.hole = Holes(clearance(self.screw), at=at).through(bottom)
        self.break_cbore = Chamfer(self.edge, edges_between=(bottom, self.cbore.wall))
        self.break_hole = Chamfer(self.edge, edges_between=(top, self.hole.wall))
        self.seat = Datum.offset(self.origin, self.thick)
        self.port("camera", self.seat, load="down")  # the camera sits on the flat top
        self.port("jaw_right", p.side["bevel_r"], load=(0, -1, -1))  # the jaw's lip presses down and in
        self.port("jaw_left", p.side["bevel_l"], load=(0, 1, -1))
        self.port("tripod_screw", self.hole, hardware=self.screw)  # 1/4-20 UNC, into the camera's socket

    def build_stop(self, top, neck_width):
        """The anti-twist stop: a lip across the neck at the +x end, 3mm beyond the camera face."""
        self.lip = Box(self.lip_t, neck_width, self.lip_h).on(top, offset=((self.length + self.tail) / 2 - self.lip_t / 2, 0 * mm))

    def stock_top(self):
        """The highest face of the plate: the bar's own top face, left unmachined on the lip."""
        return self.lip.top

    def checks(self):
        p = self.plate
        yield min_wall(0.8 * mm)
        # stock: 15 x 40mm flat bar, sawn 103mm
        yield gap(p.side["bottom"], self.stock_top(), at_least=self.thick, at_most=STOCK_T + 0.01 * mm)
        yield gap(p.side["land_r"], p.side["land_l"], at_most=STOCK_W - 2 * mm)
        yield gap(p.start, p.end, at_most=STOCK_L - 10 * mm)
        # the dovetail: a locating face against the clamp, 37.9 to 38.0mm across
        yield gap(p.side["land_r"], p.side["land_l"], at_least=37.9 * mm, at_most=38.0 * mm + 0.001 * mm)
        yield gap(p.side["neck_r"], p.side["neck_l"], at_least=ARCA_WIDTH - 2 * ARCA_BEVEL - 0.2 * mm,
                  at_most=ARCA_WIDTH - 2 * ARCA_BEVEL + 0.2 * mm)  # the neck above the bevels: 31mm, 45deg bevels 3.5mm deep
        yield gap(p.side["top"], p.side["bottom"], at_least=self.thick - 0.01 * mm, at_most=self.thick + 0.01 * mm)
        # the screw, end to end: head, plate under it, reach into the camera's socket
        yield gap(self.cbore.bottom, p.side["bottom"], at_least=self.screw.head_h + 0.3 * mm,
                  at_most=self.screw.head_h + 0.5 * mm)  # the head sits 0.3 to 0.5mm below the underside
        yield gap(self.cbore.bottom, p.side["top"], at_least=self.screw_len - CAMERA_SOCKET,
                  at_most=self.screw_len - 4.5 * mm)  # the screw stands 4.5 to 5.5mm above the plate: engages, never bottoms
        yield check("the counterbore clears the head: DIN 974-1 M6, 11mm for a 9.5mm head (typical)",
                    self.cbore_d >= self.screw.head_d + 1 * mm)
        # pockets and holes (machining-parts); the rules' margins are wide on a 15mm bar
        yield check("face pocket: depth at most 4 times its width (typical)", self.lip_h <= 4 * (self.width - 2 * self.bevel))
        yield check("counterbore: depth at most 4 times its diameter (typical)",
                    self.cbore_h <= 4 * self.cbore_d)
        yield check("hole: depth at most 4 times its diameter (typical)",
                    self.thick - self.cbore_h <= 4 * clearance(self.screw))
        yield from self.stop_checks()

    def stop_checks(self):
        p = self.plate
        yield gap(self.lip.top, p.side["top"], at_least=2 * mm, at_most=4 * mm)  # the stop stands 2 to 4mm proud (typical)
        # no vertical inside corner: the lip is the neck's full width, so the face pocket runs out through both sides
        yield gap(self.lip.side["+v"], self.lip.side["-v"], at_least=self.width - 2 * self.bevel - 0.01 * mm,
                  at_most=self.width - 2 * self.bevel + 0.01 * mm)


__main_part__ = ArcaPlate
