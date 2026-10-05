"""An Arca-Swiss quick-release plate for a camera: it screws into the camera's
1/4-20 tripod socket and drops into any Arca-Swiss clamp; a pin keeps it from
turning on the camera. Machined from 6061 aluminium flat bar.

Intake (each line marked given by the user, or assumed by the designer):
- purpose: a quick-release plate, so the camera clicks into a tripod head that
  takes "the usual Arca-Swiss plates" (given);
- fixing to the camera: its tripod socket (given); the standard 1/4-20 UNC
  thread of ISO 1222 / DIN 4503-1 (assumed: the user named no thread);
- it must not twist on the camera when the lens is tilted up or down (given):
  a positive stop, the standard's anti-rotation pin, 14mm from the screw
  (assumed: the camera has the standard's locating hole beside its socket;
  every plate maker's anti-twist pin is this one), not friction alone;
- length: about 90mm, the length of the camera's base (given); the screw at
  the middle of that length (assumed: the user did not say where the socket
  is), the pin on the +x side of it (assumed: either side works);
- width and dovetail: 38.1mm (1.5in) across the dovetail's widest, 45 degrees
  each bevel (assumed: the "usual Arca-Swiss" sizes; there is no published
  drawing, the makers' values are below); the bevel is 4.5mm high (assumed,
  typical: not published);
- load: the camera and a lens, up to about 3kg (assumed), resting on the
  plate's camera face and held up through the dovetail by the clamp's jaws;
- plain or fancy: plain, a functional machined part (assumed); finish
  bead-blasted and black anodised, not modelled (assumed);
- process, material: CNC machined, 6061 aluminium (given); a small mill with a
  6mm end mill, a 45 degree chamfer mill and a 4.8mm reamer (assumed).

Bill of materials (bought in, listed with the plate):
- 1 x 1/4-20 UNC low-head hex-socket cap screw, 10mm under the head, stainless
  (head 10mm across, 4mm high, like DIN 7984's M6): the camera screw, its head
  recessed 0.4mm in the plate's clamp side, 4.9mm of thread above the camera
  face (the camera's socket takes 5.5mm at most);
- 1 x 4.8mm ground steel pin, 12.5mm long, pressed into the plate: the
  anti-twist pin, flush with the clamp face and 3mm proud of the camera face;
- the stock: 1.5 x 3/8 in (38.1 x 9.525mm) 6061-T6 flat bar, sawn to 94mm.
aicad has no threads: the 1/4-20 thread is in the camera's socket and on the
screw; the plate has only the screw's clearance hole.

Options considered:
1. a steel pin pressed into a reamed bore through the plate, all machining
   from the clamp side, three pieces (chosen);
2. the pin milled from the plate itself (parts/arca_plate_integral.py): no
   bought pin and no press fit, but the pin stands only if the whole camera
   face is milled down 3mm round it, so the blank is 1.5 x 1/2 in bar
   (12.7mm), a third more aluminium in the blank (123g against 92g, 94mm
   long), and a long roughing pass over the camera face. `aicad compare
   parts/arca_plate.py --option "integral parts/arca_plate_integral.py"`:
   both 90 x 38.1 x 14.4mm assemblies, 87.8g (3 parts,
   16 checks) against 86.7g (2 parts, 12 checks), both with no lint;
3. no pin, a friction pad or a slotted screw position: rejected without a
   model, since the user asked that it must not twist, and only a stop takes
   the torque once the screw loosens (a heavy lens' weight is the cause the
   plate makers list first). A lip along the plate's edge is the anti-twist
   of an L-bracket or of a plate wider than the camera's base; this plate,
   90 x 38mm, lies inside the base, so nothing on its edge touches the body.
Chosen: 1. The two carry the pin's load alike; the pressed steel pin is
stronger than an aluminium boss of the same size where the camera's hole
presses on it, the 3/8in bar is the DIY standard for these plates, the
camera face stays the bar's own face, and every feature is cut from the clamp
side. Its cost is one bought pin and a press fit (N7, below).

Pieces: three. The plate (cnc, 6061), the pin (none, steel; pressed into the
plate's bore: an interference stated in a check) and the screw (none,
stainless; free in its clearance hole, its head in the counterbore). The
plate's camera face is the port the camera rests on (load="down", into the
face); its clamp face is the port the clamp holds it up by (load="up").

The design for machining (machining-parts), rule by rule:
- stock: 1.5 x 3/8 in 6061-T6 flat bar (38.1 x 9.525mm), sawn to a 94mm blank
  and faced 2mm at each end to 90mm. The bar's width and thickness are the
  plate's, not machined; the camera face is the bar's own face (mill finish,
  assumed flat enough: it is not ground);
- setup 1, clamp side up: the blank lies on parallels, its camera face (the
  stock's face) down on them, gripped by its two long sides in the vice at
  their lower 5mm, the jaws' tops 4.5mm under the bar's clamp face; datum
  the camera face. The cutter comes down: both 45 degree bevels, 4.5mm high,
  with a 45 degree chamfer mill (a bevel that faces up here, so no undercut
  and no special cutter), the ends faced to 90mm, the 11mm counterbore 4.4mm
  deep (a 6mm end mill, interpolated), the 6.6mm hole through, the 4.8mm pin
  bore through (drilled 4.6mm, reamed), and the clamp face's edges and hole
  mouth broken. No feature is cut through the clamped sides: the jaws hold the
  land, the bevels are cut above them;
- setup 2, camera side up: the plate is turned over onto parallels and held by
  its bevels in soft jaws bored to the 45 degree dovetail; datum the clamp
  face, machined flat in setup 1. The cutter comes down: the camera face's
  edges and the two hole mouths in it, and the land's end edges, broken with
  0.5mm chamfers. Nothing else is cut there, and the jaws touch only the
  bevels;
- inside corners: the counterbore is a round pocket, 11mm across, made with
  the 6mm end mill: its radius, 5.5mm, is above 1.3 times the cutter's (3mm)
  and a third of its 4.4mm depth. There is no square inside corner;
- depths: the counterbore is 4.4mm deep and 11mm wide; the 6.6mm hole is 5.1mm
  long and the 4.8mm bore 9.5mm: both under 4 times their diameter;
- walls: the thinnest wall is 6mm, between the counterbore and the pin bore,
  far over 0.8mm;
- holes: the screw's hole is the screw's clearance (ISO 273 normal for an
  M6-size shank, 6.6mm, inside ASME B18.2.8's 6.53 to 6.76 for a 1/4in
  screw), the counterbore is DIN 974-1's 11mm for an M6-size cap screw, 0.4mm
  deeper than the 4mm head, and 5.1mm of plate is left under it; the thread
  is the camera's, not the plate's (so no tap drill);
- tolerances: the shop's default (about +-0.1mm) everywhere except two
  fits: the pin's bore, N7 for a 4.8mm pressed pin, -16 to -4 microns (ISO
  286-2, over 3 to 6mm), the project's [fits] press set to -0.010mm so the
  bore is 4.79mm and the 4.8mm pin has 10 microns of interference; and the
  dovetail's two bevels, the plate's locating faces in the clamp: their
  position and 45 degrees held to +-0.05mm about the plate's centre-line from
  the vice's fixed jaw, the bar's 38.1mm land left as the bar is (makers'
  plates measure 38.0 to 38.75mm);
- edges: every outside edge of the plate has a 0.5mm chamfer (the land and
  bevel edges of both ends, the camera face's and the clamp face's perimeters,
  which carry the three hole mouths) and the crease between each land and
  bevel a 0.2mm one;
- not turned (a milled plate); no flange, bearing or other published part.

Working to a standard (working-to-a-standard): the Arca-Swiss dovetail is a
de-facto standard with no published drawing; its width and angle are the
makers' (Arca-Swiss, Wikipedia), the bevel's height is not published and is
mine, marked typical on its constant. The tripod pin's size and offset follow
ISO 1222 / DIN 4503-1 through secondary sources (the standard's own text is
paid); each constant has its page on its line.

Departures from a skill's convention, and why:
- machining-parts asks for a tapped hole with its thread named for a screw
  into the part; this plate is the screw's carrier (the thread is in the
  camera), so it has a clearance hole and a counterbore instead;
- machining-parts says H7 for a dowel's hole; the pin is pressed, so its bore
  is N7 (an interference), as the same skill gives a pressed bearing;
- the pin stands 3mm, under the camera holes' shallowest depth (3.5mm), not
  the standard's 4.5mm height, so it never bottoms out on a shallow hole (a
  measured compromise of plate makers, not a standard): a camera with a
  hole shallower than 3mm needs the pin shortened."""
from aicad import (Assembly, Bolt, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Revolve, Sketch, check,
                   clearance, fit, inch, min_wall, mm, no_interference)

# --- the Arca-Swiss dovetail (a de-facto standard; no published drawing: the makers' values) ---
# 38.1mm = 1.5in, the dovetail's widest width; https://www.ulanzi.com/blogs/knowledges/arca-swiss-compatibility-f38-plates ("38.1 mm width"); originally 38mm: https://arca-swiss-usa.com/products/camera-plate-classic-80-mm-1-4
DOVETAIL_W = 1.5 * inch
# 45 degrees each bevel from the plate's face (run equals rise); https://en.wikipedia.org/wiki/Tripod_head ("45 degree dovetail")
BEVEL_RUN_PER_RISE = 1.0
# typical, assumed: the bevel's height. Not published; a DIY maker wants 0.200in (5.1mm) of 3/8 x 1.5in bar above the vice jaws to cut it (photo.net "home made Arca Swiss plates" thread, as relayed by a web search); 4.5mm stays under it
BEVEL_H = 4.5 * mm
PLATE_T = 0.375 * inch  # 9.525mm, the bar's thickness: DIY plates are 3/8 x 1.5in 6061-T6 bar (same thread); a commercial 38mm plate is about 10mm
STOCK_W = 1.5 * inch  # the flat bar's width
STOCK_T = 0.375 * inch
STOCK_LEN = 94 * mm  # the sawn blank: 90mm and 2mm to face at each end (machining-parts: 1 to 2mm)
FACING = 2 * mm

# --- the tripod connection: 1/4-20 UNC screw and the anti-rotation pin (ISO 1222 / DIN 4503-1) ---
# 4.8mm pin diameter, 14mm from the screw's centre: https://www.uniquephoto.com/community/qa/what-is-the-standard-size-and-position-of-a-camera-tripod-anti-rotation-pin (reads the standard); makers' plates measure 4.5-4.7mm and 14.4mm: https://www.ulanzi.com/blogs/knowledges/pin-clearance-prevent-camera-base-damage
PIN_D = 4.8 * mm
PIN_OFFSET = 14.0 * mm
# the pin stands 3.0mm above the face, under the cameras' shallowest hole (3.5 to 5mm), so it never bottoms out; same Ulanzi page (3.0 to 4.2mm pins)
PIN_STICKOUT = 3.0 * mm
PIN_HOLE_MIN_DEPTH = 3.5 * mm
SOCKET_DEPTH = 5.5 * mm  # a camera's socket takes a screw this far at most (Panasonic's 5.5mm: https://www.mu-43.com/threads/can-someone-explain-arca-swiss-plates-to-me.106049/page-2)
THREAD_MIN = 4.0 * mm  # at least this much screw in the socket (about 5mm recommended, same page); 4mm typical, assumed
# N7, over 3 to 6mm: -16 to -4 microns (ISO 286-2; https://www.cobanengineering.com/Tolerances/ISOHoleTolerances3mmTo400mm.asp)
N7_LOW = -0.016 * mm
N7_HIGH = -0.004 * mm

# the camera screw: 1/4-20 UNC, 6.35mm. A low-head cap screw, its head like DIN 7984's M6 (10mm across, 4mm high; https://torqbolt.com/din-7984-low-head-socket-cap-screws-dimensions-standards-specifications)
# clearance 6.6mm: ISO 273 medium for an M6-size shank, inside ASME B18.2.8's 6.53 (close) to 6.76 (free) for 1/4in
UNC_1_4 = Bolt(name="UNC_1_4", d=6.35 * mm, head_d=10 * mm, head_h=4 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
               clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm})
CBORE_D = 11 * mm  # DIN 974-1 counterbore for an M6-size cap screw (machining-parts numbers, typical)
CBORE_OVER = 0.4 * mm  # deeper than the head is tall (machining-parts, typical)
CUTTER = 6 * mm  # the end mill that cuts the counterbore (assumed)

# the worst load assumed for the pin's check: a camera and a long lens, about 3kg, its centre 150mm from the screw
LOAD_KG = 3.0
LEVER_M = 0.150
YIELD_6061_T6 = 276.0  # MPa, 6061-T6 typical (ASM / MatWeb datasheet)


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    length: Length = 90 * mm  # given
    width: Length = DOVETAIL_W
    thickness: Length = PLATE_T
    bevel: Length = BEVEL_H
    cbore_depth: Length = UNC_1_4.head_h + CBORE_OVER
    edge: Length = 0.5 * mm

    def seat_pin(self, top):
        """The pin's bore, reamed through from the clamp side."""
        self.pin_hole = Holes(fit(PIN_D, "press"), at=[(PIN_OFFSET, 0 * mm)]).through(top)

    def build(self):
        w, t, b = self.width, self.thickness, self.bevel
        # the dovetail's section, y across (u) and z up (v): the wide land on the camera face, the bevels narrowing to the clamp side
        section = (Sketch.path(start=(-w / 2, t))
                   .line_to((w / 2, t), key="top")
                   .line_to((w / 2, b), key="land_r")
                   .line_to((w / 2 - b * BEVEL_RUN_PER_RISE, 0 * mm), key="bevel_r")
                   .line_to((-w / 2 + b * BEVEL_RUN_PER_RISE, 0 * mm), key="bottom")
                   .line_to((-w / 2, b), key="bevel_l")
                   .close(key="land_l"))
        self.frame = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(section.on(self.frame), self.length)
        top, bottom = self.body.side["top"], self.body.side["bottom"]
        # the counterbore for the screw head, from the clamp side, then the clearance hole through (the screw's thread is the camera's)
        self.cbore = Holes(CBORE_D, self.cbore_depth, at=[(0 * mm, 0 * mm)]).through(bottom)
        self.screw_hole = Holes(clearance(UNC_1_4), at=[(0 * mm, 0 * mm)]).through(top)
        self.seat_pin(top)
        # every outside edge broken: the camera face and the clamp face (with the hole mouths in them), the two ends' land and bevel edges
        self.break_top = Chamfer(self.edge, edges_of=top)
        self.break_bottom = Chamfer(self.edge, edges_of=bottom)
        for end, ref in (("start", self.body.start), ("end", self.body.end)):
            for key in ("land_r", "bevel_r", "bevel_l", "land_l"):
                self.add(f"break_{end}_{key}", Chamfer(self.edge, edges_between=(ref, self.body.side[key])))
        for side in ("r", "l"):  # the crease where the land turns into the bevel, 135deg: a light break
            self.add(f"break_crease_{side}", Chamfer(
                0.2 * mm, edges_between=(self.body.side[f"land_{side}"], self.body.side[f"bevel_{side}"])))
        self.port("camera", top, load="down")  # the camera rests on its face
        self.port("clamp", bottom, load="up")  # the clamp holds it up (through the bevels beside it)

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: the section and length fit the 1.5 x 3/8in bar, sawn to 94mm and faced 2mm at each end",
                    self.width <= STOCK_W and self.thickness <= STOCK_T and self.length + 2 * FACING <= STOCK_LEN)
        yield check("dovetail bevels 45deg: 4.5mm high, under the 0.200in (5.1mm) of bar a maker leaves above the vice jaws",
                    BEVEL_RUN_PER_RISE == 1.0 and self.bevel < 0.2 * inch)
        yield check("dovetail land 38.1mm, within the 38.0 to 38.5mm of Arca-Swiss plates measured (Astropix, Kasson)",
                    38.0 * mm <= self.width <= 38.5 * mm)
        yield check("the clamp face's flat (less the broken edges) stays 28mm or more wide, a floor the clamp can bear on",
                    self.width - 2 * self.bevel * BEVEL_RUN_PER_RISE - 2 * self.edge >= 28 * mm)
        yield check("counterbore: a round pocket, radius 1.3 times the 6mm cutter's radius and a third of its depth or more (typical)",
                    CBORE_D / 2 >= 1.3 * CUTTER / 2 and CBORE_D / 2 >= self.cbore_depth / 3)
        yield check("counterbore no deeper than 4 times its width; the 6.6mm hole and the 4.8mm bore no deeper than 4 times their diameter (typical)",
                    self.cbore_depth <= 4 * CBORE_D
                    and self.thickness - self.cbore_depth <= 4 * clearance(UNC_1_4)
                    and self.thickness <= 4 * fit(PIN_D, "press"))
        yield check("the counterbore (DIN 974-1, 11mm) takes the 10mm head, deeper than it is tall, and leaves 3mm or more of plate under it",
                    CBORE_D > UNC_1_4.head_d and self.cbore_depth > UNC_1_4.head_h
                    and self.thickness - self.cbore_depth >= 3 * mm)
        yield check("pin bore N7 for a 4.8mm pin: 4.784 to 4.796mm (ISO 286-2, over 3 to 6mm), so the 4.8mm pin is pressed in",
                    PIN_D + N7_LOW <= fit(PIN_D, "press") <= PIN_D + N7_HIGH)
        yield check("the broken edges are 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)
        yield check("the pin's bore is 14mm from the screw's: 3mm or more of plate between it and the counterbore",
                    PIN_OFFSET - PIN_D / 2 - CBORE_D / 2 >= 3 * mm)


class Pin(Part):
    """The anti-twist pin: a ground steel pin, flush with the clamp face."""
    process = "none"
    material = "steel"
    length: Length = 12.5 * mm

    def build(self):
        self.body = Cylinder(PIN_D / 2, self.length)


class Screw(Part):
    """The camera screw: a low-head 1/4-20 cap screw, head down in the counterbore."""
    process = "none"
    material = "stainless_316"
    length: Length = 10 * mm  # under the head

    def build(self):
        d, hd, hh = UNC_1_4.d, UNC_1_4.head_d, UNC_1_4.head_h
        self.axis = Datum.axial("+z")
        self.body = Revolve(Sketch.path(start=(0 * mm, 0 * mm)).line_to((hd / 2, 0 * mm)).line_to((hd / 2, hh))
                            .line_to((d / 2, hh)).line_to((d / 2, hh + self.length)).line_to((0 * mm, hh + self.length))
                            .close().on(self.axis))


class ArcaPlate(Assembly):
    def build(self):
        self.plate = Plate()
        self.pin = Pin().at(PIN_OFFSET, 0 * mm, 0 * mm)  # flush with the clamp face (z 0), pressed through the bore
        # the head's top sits on the counterbore's floor, 0.4mm up from the clamp face
        self.screw = Screw().at(0 * mm, 0 * mm, self.plate.cbore_depth - UNC_1_4.head_h)

    def checks(self):
        t = self.plate.thickness
        stick = self.pin.length - t  # the pin's stick-out above the camera face
        screw_out = self.screw.length - (t - self.plate.cbore_depth)  # the screw's thread above the camera face
        force = LOAD_KG * 9.81 * LEVER_M / (PIN_OFFSET / mm / 1000)  # N on the pin: the torque about the screw over the pin's lever
        bearing = force / ((PIN_D / mm) * (t / mm))  # MPa on the plate's bore
        yield no_interference(self.plate, self.screw)
        yield check("the pin stands 3mm above the camera face, under the camera holes' shallowest depth (3.5mm), so it never bottoms out",
                    abs(stick - PIN_STICKOUT) < 0.1 * mm and stick < PIN_HOLE_MIN_DEPTH)
        yield check("the pin is a press fit: a 4.8mm pin in a 4.79mm bore, 10 microns of interference (N7, stated: aicad has no press check)",
                    abs((PIN_D - fit(PIN_D, "press")) - 0.010 * mm) < 1e-6 * mm)
        yield check("the screw stands 4 to 5.5mm above the camera face: enough thread in the socket, not past its depth",
                    THREAD_MIN <= screw_out <= SOCKET_DEPTH)
        yield check("the pin takes a 3kg camera and lens 150mm off the screw (assumed): bearing stress on its bore under half of 6061-T6's 276MPa yield",
                    bearing < 0.5 * YIELD_6061_T6)


__main_part__ = ArcaPlate
