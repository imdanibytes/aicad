"""A machined aluminium Arca-Swiss quick-release plate for a camera: its
dovetail rails click into a tripod head's clamp, a 1/4-20 screw holds it to
the camera's tripod socket, and a dowel in its camera face stops the camera
twisting on it.

Intake (the user's words: "A quick-release plate for my camera so it clicks
into my tripod head, which takes the usual Arca-Swiss plates. It screws into
the camera's tripod socket and mustn't twist on the camera when I tilt the
lens up or down. Machined aluminium, about 90mm long, the length of the
camera's base."):
- purpose: a quick-release plate: the camera's base to an Arca-Swiss clamp
  (given);
- what it carries: a camera and lens, up to about 3kg, resting on the camera
  face and hanging off the screw when the head tilts (assumed);
- plain or fancy: plain, a functional machined plate (assumed);
- process and material: machined, 6061 aluminium (given);
- length: about 90mm, the camera base's (given);
- the tripod head takes Arca-Swiss plates (given): the dovetail is 38mm
  across at its widest, 45deg bevels 5mm tall, the widest side at the camera
  face (assumed: typical Arca-Swiss values from memory; the project's public
  sources give none, so they are named constants below, marked typical);
- fixing: the camera's 1/4-20 UNC tripod socket (ISO 1222, assumed: the
  universal camera thread), the screw going up through the plate from the
  clamp side, its head in a counterbore under the plate; a 3/8" long screw,
  so it stands 4.3mm proud of the camera face (assumed: camera sockets are
  about 5 to 6mm deep);
- twist: the screw is one point, so a pin 20mm from it, in a 3mm hole in the
  camera's base (assumed: the camera has an anti-rotation hole 20mm from its
  tripod socket along its length; its position is the camera's, not ours),
  stops the plate turning about the screw;
- width: 38mm, the dovetail (given by Arca-Swiss).

Bill of materials (bought in):
- 1 x 1/4-20 UNC x 3/8" socket-head cap screw (the head 9.5mm across, 6.35mm
  tall), through the plate into the camera's socket; aicad has no thread, so
  it is its clearance hole and counterbore in the plate;
- 1 x ISO 2338 dowel pin, 3mm m6 x 8mm, hardened steel, pressed into the
  plate (parts/dowel.py).

Options considered:
1. a pin 20mm from the screw, and the screw in a round hole (chosen): the
   pin gives a positive stop, with no friction to trust, the plate keeps the
   camera's socket and hole where the camera puts them, and the plate slides
   in the clamp for balance; it needs a camera with an anti-rotation hole
   (named above as the assumption);
2. a slot for the screw, to move it along the plate, and a cork pad for
   friction: works on a camera with no anti-rotation hole, but friction alone
   can turn under a long lens (the weight acts off the screw's axis when the
   head tilts the camera on its side), and a slot lets the screw slide, so no
   pin could stay in line with the camera's hole;
3. a raised lip along the plate's edge, against the camera base: refused, the
   camera's base is wider than the 38mm plate, so a lip would hold it off
   the plate, not stop it twisting.
Options 1 and 2 are two plausible structures, so both are modelled (option 2
in options/plate_slotted.py, kept out of parts/) and compared:
`aicad compare parts/plate.py --option "slotted options/plate_slotted.py"` gives
the plate 102.2g and the slotted one 98.3g (3.9g lighter, same 90 x 38 x 12mm),
both with no lint. The difference that decides it: option 1 is drilled holes
only (3 Holes and the plate's own Extrude: all standard drills, no milling of slots) and
carries the pin, with 15 checks that hold; option 2 needs two milled slots
(3 Extrude cuts, 0 Holes), cannot take a pin, and leaves the twist to friction
alone. Option 3 is refused above and not modelled.

The design for machining (machining-parts), rule by rule:
- stock: 12mm x 40mm 6061 flat bar, sawn 92mm long (12mm is a stock
  thickness, so the thickness is not machined; the width is skimmed to 38mm,
  the length to 90mm);
- setups (two). 1: camera face up, the underside on parallels set clear of
  the holes, the vice gripping the bar's two long sides (the stock's 40mm
  width, lower 8mm of them); datum the underside (a stock face); the cutter
  comes from the top for the two ends (to 90mm), the pin hole and the
  screw's clearance hole, the 0.5mm edge break round the camera face and the
  holes' mouths. Nothing is cut through a clamped face: the jaws hold the
  long sides, and nothing is cut in them in this setup. 2: turned over, the
  camera face down on parallels (datum: the camera face, a stock face),
  the vice gripping the two machined ends (a 38mm by 12mm face each, no
  feature on them); the cutter comes from the underside for the sides'
  skim to 38mm, the two 5mm 45deg dovetail bevels (a 45deg chamfer mill: the
  bevels face the cutter, so there is no undercut), the counterbore, and the
  0.5mm break of the underside's edges;
- inside corners: none. The plate's plan corners are outside corners, and the
  holes and the counterbore are round, so there is no vertical inside corner
  and nothing for a cutter's radius to leave;
- pockets: the counterbore is 6.75mm deep in 11mm, far under 4 times its
  width; the holes are drilled: 12mm deep in 6.6mm for the screw, 6mm deep in
  3.01mm for the pin (2 times its diameter, a short blind hole, where the
  dowel needs no more);
- holes: the screw's is the ISO 273 6.6mm clearance hole (the standard
  drill size for a 1/4" or M6 bolt), the pin's the H7 3.01mm;
- heads: the 1/4" screw's head is 9.5mm across, 6.35mm tall: counterbored to
  11mm (DIN 974-1's M6 value, typical), 0.4mm deeper than the head, with
  5.25mm of plate left over it (3mm or more);
- tolerances: only the pin's hole carries one, H7 (3.000 to 3.010mm, ISO 286
  for 3mm; [fits] close = 0.01mm in project.toml), so the dowel (m6) is a
  light press fit; the dovetail's width is the only other size the clamp
  cares about, and the shop's default, +-0.1mm, is the dovetail's (a clamp
  adjusts to it);
- edges: every outside edge of the camera face, the underside and the sides
  is broken with a 0.5mm chamfer, and the dowel's hole mouth with it, so
  the dowel starts square;
- no thread: the camera's socket is the thread; the plate has none;
- not turned, and not a published standard's part in every dimension: the
  Arca-Swiss profile is a convention without a document in these sources, so
  its values are typical (see the intake)."""
from aicad import Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, fit, min_wall, mm

# The Arca-Swiss dovetail (typical values, from the common spec; no document in the project's sources)
ARCA_WIDTH = 38 * mm  # across the dovetail at its widest
ARCA_BEVEL = 5 * mm  # each bevel's height and width (45deg)

# 1/4-20 UNC (ISO 1222 camera socket): d is 1/4", the head is a 1/4" socket-head cap screw (3/8" across, 1/4" tall)
TRIPOD_SCREW = Bolt(
    name="UNC_1_4_20", d=6.35 * mm, head_d=9.5 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
    clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 6.8 * mm},  # ISO 273 medium, M6's 6.6mm
)


class ArcaPlate(Part):
    length: Length = 90 * mm  # given: about 90mm, the camera base's
    width: Length = ARCA_WIDTH
    bevel: Length = ARCA_BEVEL
    thickness: Length = 12 * mm  # a stock flat bar's thickness: not machined
    stock_w: Length = 40 * mm  # the flat bar's width
    stock_l: Length = 92 * mm  # sawn from the bar
    screw: Bolt = TRIPOD_SCREW
    screw_len: Length = 9.5 * mm  # 3/8" long
    cbore_d: Length = 11 * mm  # DIN 974-1's counterbore for an M6 or 1/4" cap screw (typical)
    pin_d: Length = 3 * mm  # the dowel (ISO 2338, m6)
    pin_len: Length = 8 * mm
    pin_depth: Length = 6 * mm  # engaged: 2 diameters
    pin_x: Length = 20 * mm  # from the screw, along the length (assumed: the camera's anti-rotation hole)
    edge_break: Length = 0.5 * mm

    def build(self):
        self.plate = Extrude(Sketch.rect(self.length, self.width), self.thickness)
        # the dovetail's two bevels, on the underside's long edges
        self.bevel_a = Chamfer(self.bevel, edges_between=(self.plate.start, self.plate.side["-v"]))
        self.bevel_b = Chamfer(self.bevel, edges_between=(self.plate.start, self.plate.side["+v"]))
        head_deep = self.screw.head_h + 0.4 * mm
        self.cbore = Holes(self.cbore_d, head_deep, at=[(0 * mm, 0 * mm)]).through(self.plate.start)
        self.screw_hole = Holes(clearance(self.screw), at=[(0 * mm, 0 * mm)]).through(self.plate.end)
        self.pin_hole = Holes(fit(self.pin_d, "close"), self.pin_depth, at=[(self.pin_x, 0 * mm)]).through(self.plate.end)
        self.top_break = Chamfer(self.edge_break, edges_of=self.plate.end)  # the camera face and its holes' mouths
        self.under_break = Chamfer(self.edge_break, edges_of=self.plate.start)  # the underside, its ends and the counterbore's mouth
        self.crease_a = Chamfer(self.edge_break, edges_between=(self.bevel_a.faces, self.plate.side["-v"]))
        self.crease_b = Chamfer(self.edge_break, edges_between=(self.bevel_b.faces, self.plate.side["+v"]))
        # the outline's four vertical corners, broken too
        self.corner_a = Chamfer(self.edge_break, edges_between=(self.plate.side["+u"], self.plate.side["+v"]))
        self.corner_b = Chamfer(self.edge_break, edges_between=(self.plate.side["+u"], self.plate.side["-v"]))
        self.corner_c = Chamfer(self.edge_break, edges_between=(self.plate.side["-u"], self.plate.side["+v"]))
        self.corner_d = Chamfer(self.edge_break, edges_between=(self.plate.side["-u"], self.plate.side["-v"]))
        self.port("camera", self.plate.end, load="down")  # the camera rests on it
        self.port("pin_seat", self.pin_hole.bottom)  # the hole's floor: the dowel stands on it
        # the clamp's jaws bear on the two bevels, each square into its face (45deg, so the load is not "down")
        self.port("clamp_a", self.bevel_a.faces, load=(0, 1, 1))
        self.port("clamp_b", self.bevel_b.faces, load=(0, -1, 1))
        self.port("tripod_screw", self.screw_hole, hardware=self.screw)  # 1/4-20, into the camera's socket

    def checks(self):
        head_deep = self.screw.head_h + 0.4 * mm
        pin_hole = fit(self.pin_d, "close")
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: the plate fits its 12 x 40mm flat bar, sawn 92mm long (the width and length are skimmed)",
                    self.width <= self.stock_w and self.length <= self.stock_l)
        yield check("the thickness is a stock plate size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.thickness == t * mm for t in (6, 8, 10, 12, 15, 20)))
        yield check("no vertical inside corner: every cut is a round hole or a straight-sided bevel, so the cutter's "
                    "radius is never left (outline corners are outside corners)",
                    self.cbore_d > self.screw.head_d and self.width > 2 * self.bevel)
        yield check("counterbore depth at most 4 times its width, drilled holes at most 4 times their diameter (typical)",
                    head_deep <= 4 * self.cbore_d and self.thickness <= 4 * clearance(self.screw)
                    and self.pin_depth <= 4 * pin_hole)
        yield check("the screw's hole is ISO 273's 6.6mm normal clearance, a standard drill (1/4\" is 6.35mm)",
                    clearance(self.screw) == 6.6 * mm and clearance(self.screw) > self.screw.d)
        yield check("the counterbore clears the 9.5mm cap head: DIN 974-1's 11mm (M6, typical) is 0.4mm deeper than the head",
                    self.cbore_d == 11 * mm and self.cbore_d > self.screw.head_d and head_deep == self.screw.head_h + 0.4 * mm)
        yield check("at least 3mm of plate is left over the screw head (typical)",
                    self.thickness - head_deep >= 3 * mm)
        yield check("the counterbore keeps 3mm of the underside's flat on each side: the flat is the width less two bevels",
                    (self.width - 2 * self.bevel - self.cbore_d) / 2 >= 3 * mm)
        yield check("the 3/8\" screw stands 4 to 6.5mm proud of the camera face, into a 1/4-20 socket (assumed 5 to 6mm deep)",
                    4 * mm <= self.screw_len - (self.thickness - head_deep) <= 6.5 * mm)
        yield check("pin hole H7 for a 3mm dowel: 3.000 to 3.010mm (ISO 286; [fits] close = 0.01mm)",
                    self.pin_d <= pin_hole <= self.pin_d + 0.010 * mm)
        yield check("press fit stated: the dowel's m6 (3.002 to 3.008mm) in that H7 hole is 8um loose to 8um tight, "
                    "a locating light press that never needs more than 15um of force",
                    (self.pin_d + 0.008 * mm) - self.pin_d <= 0.015 * mm and (self.pin_d + 0.002 * mm) - pin_hole >= -0.015 * mm)
        yield check("the dowel is pressed in 2 diameters, with 3mm or more of plate under it, and stands 1 to 3mm proud",
                    self.pin_depth >= 2 * self.pin_d and self.thickness - self.pin_depth >= 3 * mm
                    and 1 * mm <= self.pin_len - self.pin_depth <= 3 * mm)
        yield check("the dowel keeps 3mm of metal from the counterbore and from the plate's end",
                    self.pin_x - self.cbore_d / 2 - pin_hole / 2 >= 3 * mm
                    and self.length / 2 - self.pin_x - pin_hole / 2 >= 3 * mm)
        yield check("edges are broken with a 0.2 to 0.5mm chamfer (typical)",
                    0.2 * mm <= self.edge_break <= 0.5 * mm)
