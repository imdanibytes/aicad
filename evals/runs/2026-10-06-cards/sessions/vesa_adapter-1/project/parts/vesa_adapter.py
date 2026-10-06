"""A machined aluminium VESA adapter plate: a monitor with the small 75mm
pattern on its back, hung on a monitor arm that only has the 100mm pattern.

Intake (given: from the user; assumed: by the designer):
- purpose: sit between a monitor arm's 100 x 100mm VESA head and an old
  monitor's 75 x 75mm VESA holes, so the old monitor fits the new arm (given);
- what it carries: the monitor, about 3kg (given), hanging on the plate's face:
  its weight pulls down in the plate's plane and the four screws carry it in
  shear (assumed: the monitor's own moment about the arm, its centre of
  gravity standing out from the plate, is a few N.m at most, small against the
  card's limit for these patterns, 8kg for MIS-D 75 and 14kg for MIS-D 100);
- plain or fancy: plain and tidy, since the plate shows from the side (given):
  rounded outline corners, every outside edge broken 0.5mm, the screw heads
  sunk out of sight behind the arm's head, no engraving (assumed: no finish
  beyond the machine's; anodising is the shop's choice, not a size);
- constraints: machined aluminium 6061 (given); a 75mm and a 100mm VESA pattern
  (given), both M4 (assumed: what VESA MIS-D fixes for both); a small CNC mill
  with a 10mm end mill (assumed); the monitor's screws and the arm's own screws
  are bought in (assumed, see the bill of materials).

The standard (working-to-a-standard): VESA FDMI MIS-D, through aicad's spec
card (`aicad card vesa`, `vesa.MIS_D(75)` as MON and `vesa.MIS_D(100)` as ARM).
The plate is the bracket of the 75 pattern (the monitor is its display, so
`follows(MON, ...)` has the build check the card's rules on its pad and holes)
and the display of the 100 pattern (the arm's head is the bracket there: the
plate's holes on that square are tapped). Every size comes from the card, each
with its source on the card (VESA FDMI 2006, per Wikipedia 'VESA mount'):
- monitor side, MIS-D 75: holes on a 75mm square (`MON.pattern()`), 5mm
  clearance holes (`MON.hole`, inside ISO 273's 4.5mm and the card's 5.3mm),
  the pad 90 x 90mm with 6mm corners (`MON.pad_outline()`: the pattern plus
  7.5mm all round), M4 x 10 screws (`MON.screw`, `MON.screw_length`)
  reaching 7 to 8mm into the monitor (`MON.reach_min`, `MON.reach_max`);
- arm side, MIS-D 100: the tapped holes on a 100mm square (`ARM.pattern()`),
  the plate's outline the 100 pattern's pad, 115 x 115mm, 6mm corners
  (`ARM.pad_outline()`), flat, so the arm's head bears all over it;
- the plate is thicker than the card's 2.6mm sheet pad, because the arm's holes
  are tapped into it (2.6mm cannot hold a thread), so the card's 2 to 3mm is
  kept where it counts: 3mm of plate from the pad's face to the screw heads'
  seat. Nothing from the standard is typed in: the only numbers here are the
  machining ones (stock, cutter, counterbore, edge break).

Options considered (aicad compare parts/vesa_adapter.py --option "flat
options/flat_plate.py"):
1. one 8mm plate with a 90 x 90mm pad 2mm proud on the monitor side, the
   monitor's screws counterbored from the arm side, the arm's four M4 holes
   tapped into the plate (chosen): 252.9g, 27/27 checks, two Extrudes;
2. the same plate flat, no pad (options/flat_plate.py): 280.6g (27.7g heavier)
   and one face fewer to machine, but its 115mm face bears on the monitor all
   over, beyond the 92mm flat area the card allows, and its check fails (1/2
   checks), so on a monitor with a recessed back it does not seat;
3. a 2.6mm sheet bracket, the card's own plate: cheaper, but the arm's screws
   need nuts that stand out behind it, and the user asked for a machined part.

Pieces: one part (cnc, aluminium 6061). The arm holds the plate by its flat
back face (port `arm`, `load="up"`: the arm holds it up through four screws,
`arm_screws`); the monitor hangs on the pad's face (port `monitor`,
`load="down"`: its weight pulls down through four screws, `monitor_screws`).

Install order (the card's convention): the plate is screwed to the monitor
first, on a table, the monitor face down, the pad on its back: four M4 x 10
socket-head screws go in from the arm side, through the counterbores (a 3mm
hex key reaches a head down the 5mm counterbore); then the arm's head is put
on the plate's flat face and fixed with the arm's own four M4 screws into the
tapped holes; then the monitor is hung.

Stock: 6061-T651 plate, 8mm thick (a stock size, not machined: both the arm
face and the pad's face are the stock's own faces), a blank 125 x 125mm (5mm
a side beyond the 115mm outline for the vice, typical).

Setups (machining-parts); the datum of each is named:
1. Arm face up, the monitor face (the stock's) down on parallels, the blank
   held by its two long sides in the vice (the 5mm margin); datum the arm
   face, every depth measured down from it. The four 8mm counterbores 5mm deep,
   the four 5mm holes and the four 3.3mm tap drills through, each counterbore's
   mouth and each tap's entry chamfered, the arm face's outline broken, and the
   outline profiled all round except two 5mm tabs. No feature is cut in a
   clamped face: the jaws hold the margin outside the profile.
2. Turned over, the arm face down on two parallels under the plate's outer 5mm
   (clear of the counterbores and the tapped holes), the blank held by its margin
   again; datum the arm face, the pad's face the stock's own, 8mm up from it.
   The 2mm relief round the pad (a 10mm end mill: the ring is 12.5mm wide),
   the pad's top edge and the 5mm holes' mouths and the taps' exits broken, the
   plate's monitor-side outline broken, then the two tabs cut. Nothing is cut
   through a clamped face, and nothing needs a cutter under an overhang: every
   hole and the relief open to the face they are cut from.

The relief leaves the pad's corners outside corners of the part (the cutter
goes round them), so no vertical inside corner is cut; the relief's floor meets
the pad's wall as the end mill leaves it.

Holes: the arm's M4 holes are tapped: the tap drill is 3.3mm (4mm less the
0.7mm pitch, ISO 261), through the 6mm of plate round the pad: 6mm of thread is
1.5 times the screw's diameter, within the 1.5 to 2 times aluminium wants
(typical); aicad has no threads, so the thread, M4 x 0.7, is named here and on
the port `arm_screws` (hardware=M4). The monitor's holes are the card's 5mm
clearance holes (a standard drill, M4 clearance), counterbored 8mm (DIN 974-1,
an ISO 4762 M4 head) 5mm deep: the 4mm head sits 1mm below the arm face, over 3mm
of plate, so an M4 x 10 screw reaches 10 - 3 = 7mm into the monitor, the card's
7 to 8mm. The project's [fits] clearance is 0mm: a drill cuts true.

Tolerances: none tighter than the shop's default (about +-0.1mm); VESA allows
+-0.25mm on each hole's place (`MON.position_tol`), which the default meets, and
the card's `pattern` rule checks the holes on the model. There is no fit
(nothing presses or slides), so [fits] press and close are the machined values
and unused.

Bill of materials (bought in, not part of the part):
- 4 x M4 x 10 ISO 4762 socket-head cap screws, steel class 8.8 (the plate to
  the monitor, one in each 5mm hole), or the monitor maker's own screws;
- 4 x the arm's own M4 screws, 8 to 10mm long for a 2 to 3mm arm head (6mm of
  thread in the plate, the end at most 2mm past its monitor face: no further
  than the pad's own face, so it never reaches the monitor);
- the monitor and the arm's head (not modelled).

Departures from a skill's convention, and why: machining-parts asks the
counterbore to be about 0.4mm deeper than the head; this one is 1mm deeper
(5mm for a 4mm head) because the card fixes 3mm of plate under the seat and the
stock is 8mm. mounting-and-bracing is written for a plate on a wall; the arm
and the monitor are the walls here, and the loads are stated on the faces they
act on, in the faces' plane, the way the hook's back plate does it ("up" on the
face the arm holds, "down" on the face the monitor hangs from). The 8mm plate
is thicker than the card's 2.6mm pad because the arm's screws are tapped into
it. The card's `max_mass` and the screws' shear are checked below with a
typical class 8.8 strength."""
from aicad import M4, Chamfer, Datum, Extrude, Holes, Length, Part, check, min_wall, mm
from aicad.cards import vesa

MON = vesa.MIS_D(75)   # the monitor's pattern: the plate is its bracket
ARM = vesa.MIS_D(100)  # the arm's pattern: the plate is its display

MONITOR_G = 3000  # the monitor's mass in grams (given: "about 3kg")
M4_SHEAR_N = 0.6 * 800 * 8.78  # an M4 class 8.8 screw's shear: 0.6 x 800MPa x 8.78mm2 stress area (ISO 898-1, ISO 262; typical)


class VesaAdapter(Part):
    process = "cnc"
    material = "aluminium_6061"

    stock: Length = 8 * mm  # 6061 plate, a stock thickness: the arm face is the stock's own face
    blank: Length = 125 * mm  # the blank's side: the 115mm outline plus 5mm a side for the vice (typical)
    pad_h: Length = 2 * mm  # the monitor pad's height above the plate round it
    seat: Length = 3 * mm  # the pad's face to the screw heads' seat: the card's 2 to 3mm and machining's 3mm
    cutter: Length = 10 * mm  # the end mill for the relief round the pad
    cbore_d: Length = 8 * mm  # DIN 974-1, ISO 4762 M4 (typical shop value)
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    edge: Length = 0.5 * mm  # the edge break (0.2 to 0.5mm, typical)

    def build(self):
        self.body_t = self.stock - self.pad_h  # the plate round the pad
        self.cbore_depth = self.stock - self.seat  # from the arm face
        # the plate stands as it is used: the arm on its back (x = 0, facing -x), the monitor on the pad (+x), z up
        self.plane = Datum.frame(normal="+x")
        self.body = Extrude(ARM.pad_outline().on(self.plane), self.body_t)
        self.pad = Extrude(MON.pad_outline().on(self.body.end), self.pad_h)
        # the outside edges, broken before the holes are drilled, so only the outlines are meant
        self.arm_edge = Chamfer(self.edge, edges_of=self.body.start)
        self.plate_edge = Chamfer(self.edge, edges_between=(self.body.end, self.body.side))
        self.pad_edge = Chamfer(self.edge, edges_of=self.pad.end)
        self.monitor_holes = Holes(MON.hole, at=MON.pattern()).through(self.body.start)
        self.counterbores = Holes(self.cbore_d, self.cbore_depth, at=MON.pattern()).through(self.body.start)
        self.tapped_holes = Holes(M4.d - self.pitch, at=ARM.pattern()).through(self.body.start)
        self.tap_entry = Chamfer(self.edge, edges_between=(self.body.start, self.tapped_holes.wall))
        self.tap_exit = Chamfer(self.edge, edges_between=(self.body.end, self.tapped_holes.wall))
        self.cbore_mouth = Chamfer(self.edge, edges_between=(self.body.start, self.counterbores.wall))
        self.pad_mouth = Chamfer(self.edge, edges_between=(self.pad.end, self.monitor_holes.wall))
        self.port("arm", self.body.start, load="up")
        self.port("monitor", self.pad.end, load="down")
        self.port("arm_screws", self.tapped_holes, hardware=M4)
        self.port("monitor_screws", self.monitor_holes, hardware=MON.screw)
        self.follows(MON, pad=self.pad.end, holes=self.monitor_holes, screw_seat=self.counterbores.bottom)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        ring = (ARM.pad_w - MON.pad_w) / 2  # the relief's width round the pad
        yield check("stock: the 115mm outline and the clamping margin (5mm a side, typical) fit the 125mm blank",
                    ARM.pad_w + 2 * 5 * mm <= self.blank)
        yield check("stock: the thickness is a stock plate size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.stock == t * mm for t in (6, 8, 10, 12, 15, 20)))
        yield check("stock: the pad stands proud of the plate by less than the stock, so it is left by the relief",
                    0 * mm < self.pad_h < self.stock)
        yield check("the relief ring is wide enough for the 10mm end mill (it leaves no inside corner: the pad's corners are outside ones)",
                    ring >= self.cutter)
        yield check("relief no deeper than 4 times its width (typical)", self.pad_h <= 4 * ring)
        yield check("the counterbores are no deeper than 4 times their diameter (typical)",
                    self.cbore_depth <= 4 * self.cbore_d)
        yield check("the 5mm holes are no deeper than 4 times their diameter (typical)",
                    self.stock <= 4 * MON.hole)
        yield check("the tapped holes are no deeper than 4 times the tap drill (typical)",
                    self.body_t <= 4 * (M4.d - self.pitch))
        yield check("the tap drill is the screw's diameter less its pitch, 3.3mm (ISO 261, typical)",
                    M4.d - self.pitch == 3.3 * mm)
        yield check("thread: 1.5 to 2 times the screw's diameter of aluminium (typical)",
                    1.5 * M4.d <= self.body_t <= 2 * M4.d)
        yield check("the 8mm counterbore takes the M4 head (DIN 974-1) and sinks it at least 0.4mm below the arm face",
                    self.cbore_d >= 8 * mm > M4.head_d and self.cbore_depth >= M4.head_h + 0.4 * mm)
        yield check("3mm or more of plate under the counterbore (typical), and the card's 2 to 3mm at the holes",
                    2 * mm <= self.seat <= 3 * mm and self.seat >= 3 * mm)
        yield check("the M4 x 10 screw reaches the card's 7 to 8mm into the monitor",
                    MON.reach_min <= MON.screw_length - self.seat <= MON.reach_max)
        yield check("the holes clear the M4 screw: the card's 4.5 to 5.3mm",
                    MON.hole_min <= MON.hole <= MON.hole_max)
        yield check("beyond the pad the plate stands 1mm or more off the monitor's back (the card's pad-only convention)",
                    self.pad_h >= 1 * mm)
        yield check("the pad lies within the monitor's 92mm flat area (the card's flat-area convention)",
                    MON.pad_w <= MON.flat_w)
        yield check("the tapped holes' mouths clear the pad's edge by 2mm or more (the arm's screws sit on the plate round it)",
                    ARM.width / 2 - 3.3 * mm / 2 - self.edge - MON.pad_w / 2 >= 2 * mm)
        yield check("the monitor's counterbores keep 3mm or more of plate from the arm's tapped holes (centres 17.7mm apart)",
                    (ARM.width - MON.width) / 2 * 2 ** 0.5 - self.cbore_d / 2 - M4.d / 2 >= 3 * mm)
        yield check("the 3kg monitor is within the card's limit for MIS-D 75 and for MIS-D 100",
                    MONITOR_G <= MON.max_mass.value and MONITOR_G <= ARM.max_mass.value)
        yield check("each of four M4 screws carries a quarter of 3kg, 7.4N: at least 100 times under its shear strength",
                    M4_SHEAR_N >= 100 * MONITOR_G / 1000 * 9.81 / 4)
        yield check("every outside edge is broken 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)


__main_part__ = VesaAdapter
