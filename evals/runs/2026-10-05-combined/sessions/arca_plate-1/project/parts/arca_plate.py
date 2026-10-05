"""An Arca-Swiss camera plate, machined from 6061 aluminium bar: a 38mm
dovetail rail that clicks into a tripod head's clamp, a 1/4-20 screw through
it into the camera's tripod socket, and an anti-twist dowel pin beside the
screw.

Intake:
- purpose: a quick-release plate: the camera screws to its top face, its
  dovetail rail clicks into an Arca-Swiss clamp on the tripod head (given);
- what it carries: the camera and a lens, up to about 2kg, pressing down on
  the top face, the clamp's floor holding the plate up (assumed);
- must not twist on the camera when the lens is tilted up or down (given):
  the single screw cannot stop that alone, so a dowel pin beside it keys the
  plate to the camera (assumed: the camera has an anti-rotation hole 20mm
  from its socket along the base; the pin position is the param `pin_pos`);
- plain or fancy: plain, a functional machined part (assumed);
- constraints: machined aluminium 6061 (given); about 90mm long, the length
  of the camera's base (given); the usual Arca-Swiss rail, so 38mm wide at
  the base of the dovetail with 45deg bevels (assumed: the convention, the
  user named only the standard); the camera's socket is the standard 1/4-20
  UNC (assumed, ISO 1222) at the middle of the base (assumed).

Bill of materials (bought in, named not modelled):
- 1 x 1/4-20 UNC socket head cap screw, 3/8in (9.5mm) long, stainless: its head
  sits in the counterbore, its thread goes into the camera's socket (ASME
  B18.3: head 3/8in (9.525mm) across, 1/4in (6.35mm) tall);
- 1 x 3 x 8mm hardened dowel pin, ISO 8734 (m6), pressed into the pin hole,
  2mm of it standing proud into the camera's anti-rotation hole.

Options considered (compared with `aicad compare parts/arca_plate.py --option
"cork options/cork_pad.py"`, both built):
1. screw plus a dowel pin that keys into the camera's anti-rotation hole
   (chosen): a positive stop, so twisting needs the pin to shear; 94.66g, 20
   of 20 checks pass;
2. screw alone with a 1mm cork pad bonded in a shallow recess on the camera
   face (options/cork_pad.py): works on any camera, but only friction holds it
   (the screw's preload times the cork's friction), and it creeps under a heavy
   lens; 91.27g (3.4g lighter); 15 of 16 checks pass, the one that fails is the
   screw's reach: the recess lowers the seat under the head by 0.8mm, so the
   same 3/8in screw would stand about 5.1mm into a 5mm socket and needs a
   shorter one. A lip or ridge cannot be the stop either: the plate is as long
   as the camera's base, so a lip would stand under the camera's body, not
   beside it.
The pin wins because the user said the plate mustn't twist; its price is a
camera with an anti-rotation hole (assumed above), and the cork pad is the
fallback for a camera without one.

The Arca-Swiss dovetail (the convention, assumed): the rail is widest at
its base, 38mm, a 3mm vertical band, then a 45deg bevel 4mm tall, then a
vertical land up to the camera face; the clamp's jaws overhang the bevel from
above and the clamp's floor holds the plate up. The bevel faces up and out,
so a chamfer cutter reaches it from above: no undercut.

Machining (machining-parts), rule by rule:
- stock: 40 x 15mm 6061 flat bar, cut 92mm long: the plate is 38 wide (2mm
  to spare), 12 thick (3mm skimmed off the camera face) and 90 long (1mm a
  side to face);
- setup 1, bottom up: the bar lies on parallels on its top (stock) face and
  is gripped across its 40mm width by the vice (the 15mm long edges); datum
  the bar's bottom (the stock's own face), every depth measured down from
  it; cutter down: the 11mm counterbore, the 6.6mm through hole, and the two
  ends faced to 90mm. Nothing is cut through a clamped face: the jaws hold
  the long edges, none of these features is there;
- setup 2, camera face up: the plate lies on its bottom (the datum, the stock's
  face) on parallels set clear of the counterbore, and is gripped by its two finished end faces in soft jaws; cutter
  down: the top skimmed to 12mm, then the dovetail's bevels and flats along
  both long sides with a 45deg chamfer cutter (the bevels face up and out), and
  the 3mm pin hole drilled and reamed to H7 at 6mm deep; the jaws hold the
  ends, and the features of this setup lie along the long sides and the top,
  never in the ends;
- no pocket and no slot: the part has no vertical inside corner, so no
  corner radius is needed; its one round feature is a hole;
- holes: 6.6mm is ISO 273's medium clearance for M6 (the nearest to 1/4in
  (6.35mm)), the counterbore is 11mm, DIN 974-1's for an M6 cap screw (the
  nearest to the 9.525mm head), 0.4mm deeper than the head is tall, and 5.25mm of
  plate is left under it (3mm or more); the pin hole is a 3mm dowel hole, H7
  (3.000 to 3.010mm), the only fit in the part: [fits] close = +0.010mm;
  the camera's thread is in the camera, so the plate has no thread;
- edges: every outside edge and each hole's mouth is broken with a 0.5mm
  chamfer, except the dovetail's bevel edges, 0.3mm: a larger break would
  shave the jaws' contact;
- tolerances: the shop's default (about +-0.1mm) everywhere except the pin
  hole (H7); the 38mm rail width is the clamp's fit: its jaws adjust, so it
  is held at the default."""
from aicad import Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, fit, gap, min_wall, mm

# 1/4-20 UNC socket head cap screw, ASME B18.3: the thread's diameter, the head's
# diameter and height; 6.6mm is ISO 273's medium clearance for M6, the nearest
# drill to 1/4in (so clearance() gives 6.6mm with [fits] clearance = 0mm).
UNC_1_4 = Bolt(name="UNC_1_4", d=6.35 * mm, head_d=9.525 * mm, head_h=6.35 * mm,
               nut_af=11.11 * mm, nut_h=5.56 * mm,
               clearances={"close": 6.6 * mm, "normal": 6.6 * mm, "loose": 6.6 * mm})

# facts about the stock and the bought-in hardware (constants, not params: the design does not vary them)
STOCK_W, STOCK_T, STOCK_L = 40 * mm, 15 * mm, 92 * mm  # the 40 x 15mm flat bar, cut 92mm long
SCREW_LEN = 9.525 * mm  # the 3/8in screw
SOCKET_DEPTH = 5 * mm  # a camera's 1/4-20 socket (ISO 1222), assumed
PIN_LEN = 8 * mm  # the 3 x 8mm dowel
MIN_ARM = 15 * mm  # least clear web between the pin hole and the screw hole


class ArcaPlate(Part):
    length: Length = 90 * mm  # the camera base's length (given)
    width: Length = 38 * mm  # Arca-Swiss: the rail's widest, at its base (convention)
    thick: Length = 12 * mm  # the plate's thickness, from 15mm bar
    foot: Length = 3 * mm  # the vertical band at the base of the dovetail
    bevel: Length = 4 * mm  # the 45deg bevel's height, and its inset on each side
    cbore_d: Length = 11 * mm  # DIN 974-1 counterbore for an M6 cap screw (nearest to the 1/4in head)
    cbore_depth: Length = 6.75 * mm  # the head's 6.35mm and 0.4mm more (DIN 974-1)
    pin_d: Length = 3 * mm  # the dowel's size
    pin_pos: Length = 20 * mm  # the pin's distance from the screw, along the length (assumed)
    pin_hole_depth: Length = 6 * mm
    edge: Length = 0.5 * mm
    bevel_edge: Length = 0.3 * mm
    screw: Bolt = UNC_1_4

    def anti_twist(self, p):
        """What stops the plate turning on the camera: a dowel pin in the camera's
        anti-rotation hole (setup 2, from the top). Its hole is H7, blind, its mouth
        broken."""
        self.pin_hole = Holes(fit(self.pin_d, "close"), self.pin_hole_depth, at=[(0 * mm, self.pin_pos)]).through(p.side["top"])
        self.break_pin_top = Chamfer(self.edge, edges_between=(p.side["top"], self.pin_hole.wall))

    def screw_exit(self, p):
        """The face the screw's hole leaves by, on the camera side."""
        return p.side["top"]

    def anti_twist_checks(self):
        p = self.plate
        top, bottom = p.side["top"], p.side["bottom"]
        # the pin: a dowel hole, H7, 1.5 to 2.1 diameters deep, the pin standing 1.5 to 3mm proud, off the screw by 15mm of web or more
        yield check("the dowel's hole is H7: 0 to +21um (ISO 286, up to 18mm), so [fits] close is 0 to 0.021mm",
                    0 * mm <= fit(self.pin_d, "close") - self.pin_d <= 0.021 * mm)
        yield gap(self.pin_hole.bottom, top, at_least=1.5 * self.pin_d, at_most=2.1 * self.pin_d)
        yield gap(self.pin_hole.bottom, top, at_least=PIN_LEN - 3 * mm, at_most=PIN_LEN - 1.5 * mm)
        yield gap(self.pin_hole.bottom, bottom, at_least=self.thick / 2)  # blind: half the plate or more is left under the hole
        yield gap(self.pin_hole.wall, self.screw_hole.wall, at_least=MIN_ARM)

    def build(self):
        half = self.width / 2
        inset = half - self.bevel  # half-width of the rail above the bevel
        t = self.thick
        z1 = self.foot
        z2 = self.foot + self.bevel
        # the cross-section, bottom up, on a plane whose u is -x and v is up (+z); it is
        # symmetric, so the mirroring does not matter. Each segment is keyed.
        sec = (Sketch.path(start=(half, 0 * mm))
               .line_to((-half, 0 * mm), key="bottom")
               .line_to((-half, z1), key="foot_a")
               .line_to((-inset, z2), key="bevel_a")
               .line_to((-inset, t), key="land_a")
               .line_to((inset, t), key="top")
               .line_to((inset, z2), key="land_b")
               .line_to((half, z1), key="bevel_b")
               .close(key="foot_b"))
        self.section = Datum.frame(at=(0 * mm, -self.length / 2, 0 * mm), normal="+y")
        self.plate = Extrude(sec.on(self.section), self.length)
        p = self.plate
        # setup 1, from the bottom: the head's counterbore, then the clearance hole through
        self.counterbore = Holes(self.cbore_d, self.cbore_depth, at=[(0 * mm, 0 * mm)]).through(p.side["bottom"])
        self.screw_hole = Holes(clearance(self.screw), at=[(0 * mm, 0 * mm)]).through(p.side["bottom"])
        self.anti_twist(p)
        # break every outside edge: the ends all round, then the long edges (the bevel's, a little less)
        self.break_start = Chamfer(self.edge, edges_of=p.start)
        self.break_end = Chamfer(self.edge, edges_of=p.end)
        for name, a, b, d in [("bottom_a", "bottom", "foot_a", self.edge), ("foot_a", "foot_a", "bevel_a", self.bevel_edge),
                              ("bevel_a", "bevel_a", "land_a", self.bevel_edge), ("land_a", "land_a", "top", self.edge),
                              ("top_b", "top", "land_b", self.edge), ("land_b", "land_b", "bevel_b", self.bevel_edge),
                              ("bevel_b", "bevel_b", "foot_b", self.bevel_edge), ("foot_b", "foot_b", "bottom", self.edge)]:
            self.add("break_" + name, Chamfer(d, edges_between=(p.side[a], p.side[b])))
        self.add("break_cbore", Chamfer(self.edge, edges_between=(p.side["bottom"], self.counterbore.wall)))
        self.add("break_screw_top", Chamfer(self.edge, edges_between=(self.screw_exit(p), self.screw_hole.wall)))
        self.port("camera_seat", p.side["top"], load="down")  # the camera's base rests on the top face
        self.port("clamp_seat", p.side["bottom"], load="up")  # the clamp's floor holds the plate up
        self.port("camera_screw", self.screw_hole, hardware=self.screw)  # 1/4-20 UNC, into the camera's socket

    def checks(self):
        p = self.plate
        top, bottom = p.side["top"], p.side["bottom"]
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        # the sizes the user gave and the standard fixes, read off the built model
        yield gap(p.start, p.end, at_least=89.9 * mm, at_most=90.1 * mm)  # about 90mm long, the camera base's length (given)
        yield gap(p.side["foot_a"], p.side["foot_b"], at_least=37.9 * mm, at_most=38.1 * mm)  # the Arca-Swiss rail, 38mm at its base
        # the dovetail: a 30mm land above the bevel, which starts 7mm up (3mm band, 4mm at 45deg)
        yield gap(p.side["land_a"], p.side["land_b"], at_least=29.9 * mm, at_most=30.1 * mm)
        yield gap(bottom, p.side["land_a"], at_least=6.9 * mm, at_most=7.5 * mm)
        # stock: 40 x 15 x 92mm bar; a face to be machined flat keeps 1 to 2mm a side, the thickness is skimmed 1 to 3.5mm
        yield gap(p.start, p.end, at_least=STOCK_L - 3 * mm, at_most=STOCK_L - 1 * mm)
        yield gap(p.side["foot_a"], p.side["foot_b"], at_least=STOCK_W - 4 * mm, at_most=STOCK_W - 1 * mm)
        yield gap(top, bottom, at_least=STOCK_T - 3.5 * mm, at_most=STOCK_T - 1 * mm)
        # the screw: head below the clamp face, the plate under it 3mm or more, the tip standing 4 to 5mm proud (a camera socket's depth)
        yield gap(self.counterbore.bottom, bottom, at_least=self.screw.head_h, at_most=self.screw.head_h + 0.6 * mm)
        yield gap(self.counterbore.bottom, self.screw_exit(p), at_least=SCREW_LEN - SOCKET_DEPTH, at_most=SCREW_LEN - 4 * mm)
        yield check("the counterbore clears the 1/4in cap screw's head by 1mm or more (DIN 974-1 M6: 11mm)",
                    self.cbore_d >= self.screw.head_d + 1 * mm)
        yield gap(self.counterbore.wall, p.side["foot_a"], at_least=3 * mm)  # wall from the counterbore to the nearest outside face
        # the hole is ISO 273's medium clearance for M6, the nearest standard drill to 1/4in
        yield check("the screw hole is the 6.6mm drill (ISO 273 medium, M6), the nearest to 1/4in", clearance(self.screw) == 6.6 * mm)
        yield from self.anti_twist_checks()
        # edges
        yield check("edges broken 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)
        yield check("the dovetail's bevel edges are broken less, 0.2 to 0.32mm, so the jaws' contact stays",
                    0.2 * mm <= self.bevel_edge <= 0.32 * mm)
