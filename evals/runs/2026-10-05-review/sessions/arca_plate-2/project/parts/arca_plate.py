"""A machined Arca-Swiss camera plate: a quick-release plate that screws into
a camera's 1/4-20 tripod socket and clicks into a tripod head's Arca-Swiss
clamp. Milled from 15mm 6061 flat bar, in two setups.

Intake (each marked given, by the user, or assumed, by the designer):
- purpose: attach one camera to a tripod head whose clamp takes Arca-Swiss
  dovetail plates, so the camera slides in and out (given);
- what it carries: the camera and a lens, about 2kg, resting on the plate's top
  face and hanging from the clamp's two jaws (assumed: a mirrorless or DSLR
  body with a long lens); tilting the lens up and down makes the camera try to
  turn on the plate about its one screw, and the plate must not let it (given);
- plain or fancy: plain, a functional machined part, no logo (assumed);
- process and material: CNC machined, aluminium 6061 (given);
- length: about 90mm, the length of the camera's base (given); the plate is
  90.0mm (assumed: "about" read as exactly 90);
- fixing: one 1/4-20 UNC screw into the camera's tripod socket (given by "screws
  into the camera's tripod socket"; the thread is assumed to be the usual
  1/4-20 UNC, 3/8-16 being the big-camera exception);
- the dovetail: the usual Arca-Swiss, 38mm across its widest, 45 degree
  flanks (given: "the usual Arca-Swiss plates"; the sizes are typical, from
  the plate makers' drawings and not from aicad's sources: check them against
  your own clamp); its depth, 12mm of rail, the flank's 4mm and the 30mm
  bottom flat are typical, assumed;
- the camera's base is flat, with a raised edge or body side the plate's lip
  bears against (assumed: the user gave no model; a camera without one needs
  an anti-twist pin in a second hole, or a cork pad: see the options);
- how the screw is held: a socket cap screw loose in the plate's slot, its
  head below the underside so the plate sits flat in the clamp (assumed).

Options considered:
1. a plate with a lip: a 3 x 3mm ridge along one long edge of the top face,
   against the camera's side, so the plate cannot turn about the screw
   (chosen); 15mm flat bar;
2. a flat plate, 12mm bar, with only a cork pad on its top for friction: the
   cheapest and no feature the camera must match, but friction alone is what
   twists under a long lens (options/flat_plate.py, run with `aicad compare
   parts/arca_plate.py --option "flat options/flat_plate.py"`);
3. an anti-twist pin: a dowel pressed into a second hole (H7) 30 to 40mm
   from the screw, into a matching hole in the camera: it works only on a
   body with that hole, and few have one, so it is not built.
Chosen: 1, because it stops the twist by form and needs nothing from the
camera but a flat edge. aicad compare of 1 and 2: 1 is 90 x 38 x 15mm and
101.3g with 13 checks passing, 2 is 90 x 38 x 12mm and 99.1g with 12; the lip
costs 3mm of stock and 2.2g, one chamfered edge more, and nothing else differs.

Bill of materials (bought in):
- 1 x 1/4-20 UNC socket head cap screw, 9.5mm (3/8in) long, standing 4.25mm above the plate's top face into
  the camera's socket (assumed 5.5mm deep or more: a camera's socket is shallow);
  its thread is the camera's, aicad has no threads: it is the port's hardware=;
- (option 2 only) a 38 x 60mm cork pad, 1mm.

The design for machining (machining-parts), rule by rule:
- stock: 40 x 15mm 6061 flat bar, cut 95mm long: the 15mm thickness is stock
  (lip and rail in one), so the underside is not machined; the 38mm width and
  the length are milled from the bar;
- setups: 2.
  Setup 1: the bar lies on its stock underside on parallels (datum: that
  underside, which every depth is measured from), gripped by its two long
  sides in the vice (the stock's own faces, uncut at this point); the cutter
  comes down from the top: the top face is milled down to 12mm across all
  but the 3mm lip, and the two end faces are faced to 90mm and their top edges
  broken; no feature is cut through a clamped face, the jaws grip the sides
  that setup 2 cuts.
  Setup 2: the plate is turned over onto its top face (on the relief, with a
  3mm parallel under the lip; datum the relief face), held by two strap
  clamps across the underside's two ends, 25mm or more from the slot's ends;
  the cutter comes down from the underside: the counterbore slot, the screw
  slot through the floor, the 38mm width's two sides, the two 45 degree
  flanks (a 45 degree chamfer mill, reaching them from the open side: no undercut)
  and the edge breaks. The clamped faces are not cut in this setup: the
  straps hold the bottom's end strips, away from the slots;
- inside corners: the screw slot is 6.6mm wide with 3.3mm round ends, the
  corner of a 5mm end mill's 2.5mm radius (1.3 times that is 3.25mm), over
  the 5.25mm of floor under the counterbore (a third of it is 1.75mm); the
  counterbore slot is 11mm wide with 5.5mm round ends, for a 6mm end mill
  (1.3 times its radius, 3.9mm), 6.75mm deep (a third of it is 2.25mm); the
  lip's root and the relief's floor are floor corners, as the end mill leaves
  them; the lip runs off both ends, so it has no vertical inside corner;
- pockets: the counterbore slot is 6.75mm deep in 11mm width and the screw slot
  5.25mm in 6.6mm: both under 4 times their width;
- walls: no wall under 0.8mm; the thinnest section is the 5.25mm floor under
  the counterbore;
- holes: the screw slot is 6.6mm, ISO 273's medium clearance for a 6mm bolt, which a
  1/4in (6.35mm) screw passes with 0.25mm to spare; the counterbore is 11mm,
  DIN 974-1's for an M6 cap screw (typical shop value) and 1.5mm over the
  1/4-20 head's 9.5mm; no tapped hole: the thread is the camera's;
- heads: the head is 6.35mm high in a 6.75mm counterbore, 0.4mm below the
  underside (the clamp then sits on the plate's flanks and bottom, not the
  head), over 5.25mm of plate (more than 3mm);
- tolerances: the dovetail's 38mm width and 45 degree flanks are the locating
  faces against the clamp, held to 0 to -0.1mm (typical: a plate over 38mm
  will not enter a clamp set at 38); everything else at the shop's default,
  +-0.1mm, no fit: the screw is loose in its slot; [fits] is set to the
  machined values and none is used;
- edges: every outside edge is broken 0.4mm: the ends all round, the long edges
  of the profile, the slot's mouths at the top and the counterbore, and the
  counterbore's floor edge; the lip's root is an inside corner.

The sizes the user gave, measured: length 90mm (aicad measure parts/arca_plate.py
"bbox(arca_plate)"); the dovetail 38mm.

Departures from a skill's convention, and why: machining-parts would hold a
plate by its vice; the flank cuts need the vice's jaws free, so setup 2 uses
strap clamps. working-to-a-standard's tables have no Arca-Swiss entry, so its
sizes are marked typical, not taken from a table. The lip is the one feature
beyond the standard dovetail."""
from aicad import Bolt, Chamfer, Datum, Extrude, Length, Part, Sketch, check, clearance, min_wall, mm

# ASME B1.1 1/4-20 UNC: 6.35mm major diameter; a 1/4in socket head cap screw has a 9.5mm head, 6.35mm high (ASME B18.3)
UNC_1_4 = Bolt(name="UNC_1_4", d=6.35 * mm, head_d=9.5 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
               clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 6.8 * mm})  # normal: ISO 273's M6 hole

ARCA_WIDTH = 38 * mm  # the Arca-Swiss dovetail across its widest (typical: the plate makers' drawings)
ARCA_FLANK = 4 * mm  # the 45 degree flank's height and run (typical: the plate makers' drawings)


class ArcaPlate(Part):
    lip = True  # the anti-twist lip along the +y edge of the top face (option 1); the flat plate has none
    length: Length = 90 * mm  # given
    width: Length = ARCA_WIDTH
    rail: Length = 12 * mm  # the dovetail's thickness under the top face (assumed)
    lip_h: Length = 3 * mm  # the lip stands this far above the top face
    lip_w: Length = 3 * mm
    flank: Length = ARCA_FLANK
    slot_l: Length = 25 * mm  # the screw slot, end to end: the camera's position slides by about 19mm
    cb_w: Length = 11 * mm  # DIN 974-1's counterbore for an M6 cap screw (typical shop value)
    bar_w: Length = 40 * mm  # the stock flat bar's width
    cutter: Length = 5 * mm  # the end mill for the screw slot
    cb_cutter: Length = 6 * mm  # the end mill for the counterbore slot
    screw: Bolt = UNC_1_4
    screw_len: Length = 9.5 * mm  # the bought-in screw's length under its head: 3/8in
    edge: Length = 0.4 * mm  # the edge break
    margin: Length = 25 * mm  # the straps' reach from the counterbore's end to the plate's end, setup 2

    def build(self):
        w = self.width / 2
        t = self.rail
        self.plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        path = (Sketch.path(start=(-(w - self.flank), 0 * mm))
                .line_to((w - self.flank, 0 * mm), key="bottom")
                .line_to((w, self.flank), key="flank_r"))
        if self.lip:
            path = (path.line_to((w, t + self.lip_h), key="side_r")
                    .line_to((w - self.lip_w, t + self.lip_h), key="lip_top")
                    .line_to((w - self.lip_w, t), key="lip_in")
                    .line_to((-w, t), key="top"))
        else:
            path = path.line_to((w, t), key="side_r").line_to((-w, t), key="top")
        self.body = Extrude(path.line_to((-w, self.flank), key="side_l").close(key="flank_l").on(self.plane),
                            self.length)
        bottom = self.body.side["bottom"]
        sw = clearance(self.screw)  # the slot's width: ISO 273's hole for the screw
        cbd = self.screw.head_h + 0.4 * mm  # the counterbore's depth: 0.4mm deeper than the head is tall
        self.cbore = Extrude(Sketch.slot(self.slot_l + self.cb_w - sw, self.cb_w).on(bottom), cbd, cut=True)
        self.slot = Extrude(Sketch.slot(self.slot_l, sw).on(self.cbore.end), t - cbd + 1 * mm, cut=True)
        # edges broken: the plate's two ends all round, every long edge of the profile, the slots' mouths
        self.start_break = Chamfer(self.edge, edges_of=self.body.start)
        self.end_break = Chamfer(self.edge, edges_of=self.body.end)
        sides = (["bottom", "flank_r", "side_r", "lip_top", "lip_in", "top", "side_l", "flank_l"] if self.lip
                 else ["bottom", "flank_r", "side_r", "top", "side_l", "flank_l"])
        for a, b in zip(sides, sides[1:] + sides[:1]):
            if (a, b) != ("lip_in", "top"):  # the lip's root is an inside corner: it stays as the cutter leaves it
                self.add(f"break_{a}_{b}", Chamfer(self.edge, edges_between=(self.body.side[a], self.body.side[b])))
        self.mouth_break = Chamfer(self.edge, edges_between=(bottom, self.cbore.side))
        self.floor_break = Chamfer(self.edge, edges_between=(self.cbore.end, self.slot.side))
        self.top_break = Chamfer(self.edge, edges_between=(self.body.side["top"], self.slot.side))
        self.port("camera", self.body.side["top"], load="down")  # the camera rests on the top face
        self.port("clamp_r", self.body.side["flank_r"], load=(0, -1, 1))  # the clamp's jaws press up and in
        self.port("clamp_l", self.body.side["flank_l"], load=(0, 1, 1))
        self.port("socket", self.slot.side, hardware=self.screw)  # 1/4-20 UNC into the camera's tripod socket

    def checks(self):
        sw = clearance(self.screw)
        cbd = self.screw.head_h + 0.4 * mm
        cb_len = self.slot_l + self.cb_w - sw
        floor = self.rail - cbd
        stock_t = self.rail + (self.lip_h if self.lip else 0 * mm)
        yield min_wall(0.8 * mm)
        yield check("the plate's width, length and thickness are within the 40 x 15 (12 flat) x 95mm stock",
                    self.width <= self.bar_w and stock_t in (12 * mm, 15 * mm) and self.length <= 95 * mm)
        yield check("the dovetail's bottom flat is wide enough for the counterbore and a 3mm rim each side",
                    self.width - 2 * self.flank >= self.cb_w + 6 * mm)
        yield check("screw slot ends: 1.3 times the 5mm cutter's radius, and a third of the floor's depth (typical)",
                    sw / 2 >= 1.3 * self.cutter / 2 and sw / 2 >= floor / 3)
        yield check("counterbore ends: 1.3 times the 6mm cutter's radius, and a third of its depth (typical)",
                    self.cb_w / 2 >= 1.3 * self.cb_cutter / 2 and self.cb_w / 2 >= cbd / 3)
        yield check("counterbore no deeper than 4 times its width, slot no deeper than 4 times its (typical)",
                    cbd <= 4 * self.cb_w and floor <= 4 * sw)
        yield check("the counterbore clears the screw's head by 1mm or more across",
                    self.cb_w - self.screw.head_d >= 1 * mm)
        yield check("the screw stands 4 to 5.5mm above the top face: it grips the camera's thread without bottoming "
                    "in its shallow socket (typical, assumed 5.5mm)", 4 * mm <= self.screw_len - floor <= 5.5 * mm)
        yield check("3mm or more of plate under the counterbore (typical)", floor >= 3 * mm)
        yield check("the screw passes its slot with 0.1mm or more to spare (ISO 273)", sw - self.screw.d >= 0.1 * mm)
        yield check("the straps' end strips: the counterbore ends 25mm or more from the plate's ends (setup 2)",
                    (self.length - cb_len) / 2 >= self.margin)
        yield check("the screw slot is 1.5 times as long as wide, so the camera can slide along it (typical)",
                    self.slot_l >= 1.5 * sw)
        if self.lip:
            yield check("anti-twist lip: 2mm or more proud, 15mm or more from the screw's axis (its lever arm)",
                        self.lip_h >= 2 * mm and self.width / 2 - self.lip_w >= 15 * mm)
__main_part__ = ArcaPlate
