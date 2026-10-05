"""An Arca-Swiss quick-release camera plate, machined from 6061 aluminium: a
90mm plate whose two long edges are the 45deg dovetail of an Arca-Swiss clamp,
with one slot for the camera's 1/4-20 tripod screw and a stop lip at its rear
end that the camera's base butts against, so the camera cannot twist on the
screw.

Intake:
- purpose: a plate fixed under a camera that clicks into a tripod head's
  Arca-Swiss clamp (given);
- what it carries: the camera and lens, up to about 3kg, resting on the top
  face (assumed); the clamp's jaws hold the plate on its two bevels (assumed,
  how an Arca clamp works);
- must not twist about the tripod screw when the lens is tilted up or down
  (given): a stop lip across the rear end, the camera base's edge against it
  (assumed, one of the conventional ways: a lip, an anti-twist pin, a ridge);
- length about 90mm, the length of the camera's base (given); width 38mm, the
  dovetail's (assumed, Arca-Swiss);
- process and material: machined, 6061 aluminium (given); plain, no anodising
  or rubber pad drawn (assumed);
- the screw: the camera's tripod socket is 1/4-20 UNC (assumed, the
  conventional camera thread; ISO 1222 also allows 3/8-16, not modelled), a
  1/4-20 socket-head cap screw 7/16in long, head down in a counterbore on the
  clamp side, so the clamp's jaws never touch it (assumed);
- the camera's socket is not at a known place along its base, so the screw
  runs in a slot with 20mm of travel (assumed).

Bill of materials (bought in, not modelled):
- 1 x 1/4-20 UNC socket-head cap screw, 7/16in (11.1mm) long (3/8in head 9.525mm across, 1/4in tall);
- 1 x 40 x 15mm 6061-T6 flat bar, 95mm long, the stock.

The standard (working-to-a-standard, not listed by the build): the Arca-Swiss
dovetail is a de facto standard of the Arca-Swiss company, with no public
drawing. The widths and height are the common makers' values (the
afximages.com cross-reference, via a web search: Really Right Stuff 38.0mm
wide, 32.8mm narrowest, 5.0mm high; Kirk 38.1 / 32.8 / 5.2), the angle is
45deg (Wikipedia, Tripod head; Arca-Swiss's own pages say only "38 mm"). What
could not be found: the profile's vertical land heights (the same cross
reference mentions 1.905mm for traditional Arca and 1.5mm for RRS) and a
tolerance on the width. So the dovetail below is the 45deg bevel from 32.8mm
up to 38.0mm and a straight 38.0mm side above it, which is what a clamp's jaws
touch; it is typical, from those makers, not Arca's drawing.

Options considered (aicad compare parts/arca_plate.py --option "pin
options/arca_plate_pin.py" --root <project> builds both):
1. one slot for the screw, a stop lip across the rear end (chosen, 90 x 38 x
   15mm, 85.16g, 15 of 15 checks): the camera base's rear edge butts against
   the lip, which is as wide as the plate, so it holds both senses of twist
   about the screw; nothing on the camera but its edge is needed; it is milled
   from the 15mm bar, the lip being the bar's own 5mm above the 10mm plate.
   Cost: the plate's flat top is 87mm, 3mm less than the 90mm overall, and 1.6g
   more than option 2;
2. one slot for the screw, an anti-twist pin: a 3mm dowel pressed into the top
   face near the front (options/arca_plate_pin.py; 90 x 38 x 10mm, 83.57g):
   the full 90mm of flat top and 5mm less stock, but the pin needs a hole in
   the camera's base to enter, which many cameras lack, and a lone pin in a
   hole is a weaker stop than a lip 38mm wide. Not chosen for that;
3. two screws: the camera has one tripod socket, so not possible.

The design for machining (machining-parts), rule by rule:
- stock: 40 x 15mm 6061 flat bar, cut 95mm long (a stock thickness; the lip is
  the bar's own face, not machined); the width is trimmed 1mm a side to the
  dovetail's 38.0mm, the length 2.5mm at each end to 90mm, and the camera face
  is taken down 5mm over the 87mm that is not the lip;
- setup 1, clamp face up: the bar lies with its lip-end stock face (the
  datum, a stock face) on parallels, gripped by its two 40mm long sides low
  down, the clamp-side 6mm of the 15mm standing proud of the jaws; cutter down
  from the clamp face: the two 45deg dovetail bevels (a 45deg chamfer or
  dovetail mill, no undercut: they face up and out as the bar lies) and the
  side wall above them, trimmed to 38.0mm for those 6mm; the 6.6mm slot and
  its 10.5mm counterbore (5mm end mill); the ends cut to length; the 0.5mm
  edge break on the clamp face;
- setup 2, camera face up: flipped onto the clamp face (the datum, now the
  parallels' face), the vice gripping the 38.0mm side the first setup left
  (the bevels and 3.4mm of side, below the jaws' line); cutter down from the
  camera face: the rest of the side wall trimmed to 38.0mm, the 5mm step across
  the 87mm that leaves the lip, and the 0.5mm edge break round the top. Nothing
  is cut through a clamped face: each half of the side wall is trimmed from
  the setup in which the jaws hold the other half; the slot and counterbore
  were cut in 1 and lie 8mm or more in from the jaws' faces;
- the slot's vertical inside corners are its round ends: the through slot's
  3.3mm radius is 1.3 times a 5mm end mill's 2.5mm radius, and more than a
  third of its 3.25mm depth; the counterbore's 5.25mm radius is more still;
  the lip's step runs off both sides of the plate, so it has no vertical
  inside corner, and its floor's corner stays as the end mill leaves it;
- the counterbore is 6.75mm deep and 10.5mm wide, far under 4 times its
  width; the through slot is 3.25mm deep, under 4 times its 6.6mm width;
- the screw goes through, no tapped hole here: the camera is tapped (1/4-20
  UNC); the plate's hole is the clearance slot for it, 6.6mm, the ISO 273
  medium hole for M6 and a standard drill, 0.25mm over the 6.35mm screw; the
  counterbore is 10.5mm for the 9.525mm (3/8in) head, between DIN 974-1's M5
  10mm and M6 11mm, 0.4mm deeper than the 6.35mm head's height; 3.25mm of
  plate stay under the head. The screw is 7/16in long, so it reaches 7.85mm
  (1.24 diameters) into the camera's socket; the depth of the camera's own
  socket was not found for any camera and is the user's to confirm;
- every outside edge is broken 0.5mm (top and clamp-face outlines, the lip's
  top, the slot's mouth on the clamp face) except the dovetail's bevel-to-side
  edges, which the jaws bear on;
- tolerances: only the dovetail's width is held tighter than the shop's
  default of +-0.1mm: 38.0 -0.1 / 0 (typical, from the makers' 38.0 and
  38.1mm, a locating face; plates over 39mm are reported not to fit some
  heads). Everything else is at the default: the slot is a clearance slot,
  not a fit. The project's [fits] press and close are set to the machined
  fits though this part has no bearing seat; the pin option uses close (H7)
  for its dowel hole;
- not a turned part."""
from aicad import (Bolt, Box, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, min_wall, mm)

IN = 25.4 * mm  # one inch

# The Arca-Swiss dovetail: no public drawing; the makers' numbers
DOVE_TOP = 38.0 * mm  # width across the dovetail's widest: Really Right Stuff 38.0, Kirk 38.1; afximages.com/stuff/arca-plates-xref.html (via search); "38 mm" at arca-swiss-usa.com/pages/quick-release
DOVE_NARROW = 32.8 * mm  # narrowest, the clamp face: RRS and Kirk, same cross reference
DOVE_H = 5.0 * mm  # the dovetail's height: RRS 5.0, Kirk 5.2, same cross reference (typical)
DOVE_ANGLE_DEG = 45  # the bevel angle: en.wikipedia.org/wiki/Tripod_head ("45 degree dovetail rail")
DOVE_TOL = 0.1 * mm  # the width is held 38.0 -0.1 / 0 (typical; plates over 39mm reported not to fit some heads, ulanzi / dpreview)

# The 1/4-20 UNC tripod screw (a socket-head cap screw), ASME B18.3 / ANSI
SCREW = Bolt(name="1/4-20", d=0.25 * IN, head_d=0.375 * IN, head_h=0.25 * IN, nut_af=0.4375 * IN, nut_h=0.21875 * IN,
             clearances={"close": 6.6 * mm, "normal": 6.6 * mm, "loose": 7.1 * mm})  # normal 6.6mm: the ISO 273 medium hole for M6, a standard drill (typical); loose 7.1mm: the "J" clearance drill, 0.2795in (shopmath.org 1/4-20 page)

STOCK_W = 40 * mm  # the flat bar's width and thickness: a stock size (typical)
STOCK_T = 15 * mm
STOCK_L = 95 * mm  # cut from the bar, 2.5mm over the plate at each end


class ArcaPlate(Part):
    process = "cnc"
    material = "aluminium_6061"
    length: Length = 90 * mm  # given: the camera base's length, overall including the lip
    thick: Length = 10 * mm  # the plate's thickness under the camera, a stock-plate size; the lip is the bar's own 5mm above it
    lip_t: Length = 3 * mm  # the stop lip's thickness along the plate
    lip_h: Length = 5 * mm  # its height above the camera face: the bar's own, STOCK_T - thick
    travel: Length = 20 * mm  # the screw slot's travel (assumed)
    cutter: Length = 5 * mm  # the end mill for the slot and the step (typical)
    cbore_d: Length = 10.5 * mm  # the counterbore for the 3/8in head: DIN 974-1's M5 10mm / M6 11mm, between (typical shop value)
    screw_len: Length = 0.4375 * IN  # a 7/16in screw (bought in)
    edge: Length = 0.5 * mm  # the edge break
    screw: Bolt = SCREW

    def build(self):
        bevel = (DOVE_TOP - DOVE_NARROW) / 2  # each side's bevel: 2.6mm in and 2.6mm up at 45deg
        self.plate = Box(self.length, DOVE_TOP, self.thick)  # bottom is the clamp face, top the camera's
        self.bevel_front = Chamfer(bevel, edges_between=(self.plate.bottom, self.plate.front))  # the dovetail, one bevel a side
        self.bevel_back = Chamfer(bevel, edges_between=(self.plate.bottom, self.plate.back))
        # the stop lip across the rear end (+x), the bar's own height above the plate
        if self.lip_h > 0 * mm:  # option 2 (options/arca_plate_pin.py) has no lip
            self.lip = Box(self.lip_t, DOVE_TOP, self.lip_h).on(self.plate.top, offset=((self.length - self.lip_t) / 2, 0 * mm))
        # the screw slot, centred on the flat top (the plate less the lip), counterbored from the clamp face
        flat_centre = -self.lip_t / 2  # in the plate's x
        at = (-flat_centre, 0 * mm)  # the clamp face's u is -x
        self.cbore = Extrude(Sketch.slot(self.cbore_d + self.travel, self.cbore_d).on(self.plate.bottom, offset=at),
                             self.screw.head_h + 0.4 * mm, cut=True)
        self.slot = Extrude(Sketch.slot(clearance(self.screw) + self.travel, clearance(self.screw)).on(self.plate.bottom, offset=at),
                            self.thick, cut=True)
        # the camera face's outline, but not the inside corner at the lip's root (a chamfer there would fill it)
        self.break_top_front = Chamfer(self.edge, edges_between=(self.plate.top, self.plate.front))
        self.break_top_back = Chamfer(self.edge, edges_between=(self.plate.top, self.plate.back))
        self.break_top_end = Chamfer(self.edge, edges_between=(self.plate.top, self.plate.left))
        self.break_slot = Chamfer(self.edge, edges_between=(self.plate.top, self.slot.side))  # the slot's mouth on the camera face
        self.break_bottom = Chamfer(self.edge, edges_of=self.plate.bottom)
        if self.lip_h > 0 * mm:
            self.break_lip = Chamfer(self.edge, edges_of=self.lip.top)
        # the clamp's jaws hold the plate on the two bevels: each presses inward and up, square into its bevel
        self.port("clamp_front", self.bevel_front.faces, load=(0, 1, 1))
        self.port("clamp_back", self.bevel_back.faces, load=(0, -1, 1))
        self.port("camera", self.plate.top, load="down")  # the camera rests on the top face
        self.port("tripod_screw", self.slot.side, hardware=self.screw)  # the 1/4-20 screw into the camera, through the slot

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        cbore_depth = self.screw.head_h + 0.4 * mm
        under_head = self.thick - cbore_depth
        yield check("within the 40 x 15 x 95mm flat bar it is cut from (stock)",
                    DOVE_TOP <= STOCK_W and self.thick + self.lip_h <= STOCK_T and self.length <= STOCK_L)
        yield check("the thickness under the camera and the lip make a stock bar's 15mm, so the lip face is not machined (6, 8, 10, 12, 15, 20mm, typical)",
                    any(self.thick + self.lip_h == t * mm for t in (6, 8, 10, 12, 15, 20)))
        yield check("the dovetail has its makers' height: 5.0mm of straight side and bevel (RRS 5.0, Kirk 5.2)",
                    self.thick >= DOVE_H and (DOVE_TOP - DOVE_NARROW) / 2 < DOVE_H)
        yield check("the dovetail's width is the one held tolerance: 38.0 -0.1/0, inside the 37.9 to 38.1 the clamps take (a locating face, typical)",
                    DOVE_TOP - DOVE_TOL >= 37.9 * mm and DOVE_TOP <= 38.1 * mm)
        yield check("slot ends: radius at least 1.3 times the 5mm end mill's radius and a third of the slot's depth (typical)",
                    clearance(self.screw) / 2 >= 1.3 * self.cutter / 2 and self.cbore_d / 2 >= 1.3 * self.cutter / 2
                    and clearance(self.screw) / 2 >= under_head / 3 and self.cbore_d / 2 >= cbore_depth / 3)
        yield check("the counterbore is no deeper than 4 times its width, nor the through slot than 4 times its (typical)",
                    cbore_depth <= 4 * self.cbore_d and under_head <= 4 * clearance(self.screw))
        yield check("the counterbore takes the 3/8in head below the clamp face and leaves 3mm or more of plate under it (typical)",
                    self.cbore_d > self.screw.head_d and under_head >= 3 * mm)
        yield check("the counterbore stays 3mm or more inside the clamp face's narrow 32.8mm edge, clear of the jaws' bevels (typical)",
                    (DOVE_NARROW - self.cbore_d) / 2 >= 3 * mm)
        yield check("the 1/4-20 clearance slot is a standard drill: 6.6mm (ISO 273 medium for M6), 0.25mm over the screw",
                    clearance(self.screw) == 6.6 * mm and clearance(self.screw) > self.screw.d)
        yield check("the screw reaches 1 to 1.5 diameters into the camera's socket (aluminium or magnesium body, typical); the camera's socket depth is the user's to confirm",
                    1.0 * self.screw.d <= self.screw_len - under_head <= 1.5 * self.screw.d)
        yield check("the screw has 20mm of travel in its slot, so the plate shifts to the camera's socket (assumed)",
                    self.travel >= 20 * mm)
        yield check("the stop lip is the full plate width, so it holds the camera against a twist either way about the screw, and stands at least 3mm high and 2mm thick to bear on the camera's base (typical)",
                    self.lip_h >= 3 * mm and self.lip_t >= 2 * mm)
        lip_face = self.length / 2 - self.lip_t  # the lip's inner face, x
        slot_end = -self.lip_t / 2 + (self.cbore_d + self.travel) / 2  # the counterbore slot's end nearer the lip
        yield check("the screw slot lies wholly on the flat top, short of the lip, with 3mm or more of plate between (typical)",
                    lip_face - slot_end >= 3 * mm)
        yield check("edges broken 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)


__main_part__ = ArcaPlate
