"""An Arca-Swiss quick-release camera plate, machined from aluminium: two
pieces, the milled plate and a bought-in 3mm dowel pin pressed into it.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: a quick-release plate that screws into the camera's tripod socket
  and clicks into a tripod head that takes Arca-Swiss plates (given);
- what it carries: the camera and a lens, up to about 2kg, resting on the
  plate's top and hung from the head by the plate's dovetail (assumed: a
  mirrorless or DSLR body with a lens);
- twist: it must not rotate on the camera when the lens is tilted up or down
  (given). One 1/4in screw is a pivot, so a second contact is needed, off the
  screw's axis: a dowel pin, 3mm, 25mm along the plate from the screw, that
  stands in a locating hole in the camera's base (assumed: many bodies have
  one beside the socket; the user must check theirs and the offset);
- plain or fancy: plain, a functional machined part (assumed);
- length: 90mm, the length of the camera's base (given: "about 90mm", read as
  90mm exactly); the screw's hole at the middle of it (assumed). A plate made
  for one camera's base, so the screw does not slide: no slot (assumed);
- process and material: machined, 6061 aluminium (given); the pin is bought
  in, steel (assumed);
- the head's clamp: the Arca-Swiss dovetail, 38mm across at its widest, its
  sides sloping at 45deg (assumed: the usual size of the de facto standard;
  no published document is in the sources, so these are typical values, not
  taken from a standard's text); a bevel 4mm tall over a vertical flank 8mm
  tall, the plate 12mm in all (assumed);
- fixing: a 1/4in-20 UNC screw, the camera's tripod thread, through a round
  hole, its head counterbored below the plate's underside so the dovetail sits
  flat in the clamp (assumed).

Bill of materials (bought in, named; the pin is also modelled as a Part):
- 1 x 1/4in-20 UNC x 10mm socket-head cap screw, steel, 9.5mm head 6.35mm
  tall (modelled by UNC_QUARTER below: the catalog has no 1/4in size, its
  head sizes are typical for ASME B18.3), through the plate's 5.25mm under
  the counterbore and 4.75mm into the camera's socket (assumed: a socket is
  5 to 6mm deep; check yours, and take a 12mm screw if it is deeper);
- 1 x 3 x 8mm hardened steel dowel pin, ISO 8734 style, pressed in 6mm;
- 1 x 38 x 12mm 6061-T6511 flat bar, 94mm long (the stock).

Options considered:
1. a slotted plate with a 3mm lip along one long edge, for the camera's side
   edge to stand against (options/arca_plate_lip.py, kept outside parts/): the
   lip would stand under a base wider than the plate's 30mm seat, so the base
   would rest on the lip, not on the seat; it only works for a camera as wide
   as the plate, and the slot lets the plate slide against any pin;
2. a plate with a dowel pin 25mm from the screw, pressed in (chosen): the
   pin's 25mm lever against the screw stops the twist, whatever the camera's
   width. `aicad compare parts/arca_plate.py --option "lip
   options/arca_plate_lip.py"`: both build, both with all checks passing and
   no lint; pin plate 90 x 38 x 14mm, 105.1g, 2 parts; lip plate 90 x 38 x
   15mm, 93.9g, 1 part (3mm more stock, a slot, a lighter plate): its numbers
   favour the lip, its geometry does not, for a camera with a flat, wide base.
Chosen: 2, because it twists against a 25mm lever on any camera whose base
has the pin's hole, and the lip fails on a base wider than the plate. The risk:
a camera with no hole to take the pin (drop the pin, or add a cork pad: not
modelled).

The design for machining (machining-parts), rule by rule:
- stock: 38 x 12mm 6061 flat bar, 94mm long (12mm is a stock thickness, 38mm a
  common bar width): the bar's width, its 12mm height and both of its faces
  are the stock's own and are not machined; only the bevels, the holes and
  the two ends (faced to 90mm) are cut. Checked below;
- setups, two. **1**: the bar lies on parallels, held in the vice by its
  two long flanks, 38mm apart (the 8mm flank under the bevels, which carries
  no feature); datum the bar's underside (the stock's face). The cutter comes
  down from the top for: the two 45deg bevels (a 45deg chamfer mill; a bevel
  faces up and out, so no undercut and no special cutter), the 3mm pin hole
  (drilled 2.8mm and reamed to the press fit), the breaks on the top's edges
  and the pin hole's mouth, and the ends, faced to 90mm. **2**: the bar is
  turned over, its seat on parallels, held by soft jaws cut to the dovetail's
  45deg bevels and flank; datum the underside (the stock's face, now on top),
  the counterbore measured from it; cutter down for the 6.6mm hole through (a
  drill), the 10.5mm counterbore (a 5mm end mill) and the breaks on the
  underside's edges and the hole's mouths. No feature is cut through a clamped
  face: the jaws hold flanks and bevels, and the holes lie in the middle of the
  faces, 10mm or more from them;
- inside corners: the plate has no pocket or step: the counterbore is round
  (a circle, cut by a 5mm end mill): its wall has no inside corner. Every
  other corner is an outside one. The check below states the counterbore
  against the cutter: its 5.25mm radius is at least 1.3 times the cutter's;
- pockets and holes: the counterbore is 6.75mm deep in a 10.5mm bore, and the
  6.6mm screw hole is the 5.25mm left under it; the pin hole is 6mm deep in a
  3mm hole, twice its diameter (engagement 1.5 to 2 times, and under 4 times);
- walls: the plate under the counterbore is 5.25mm; min_wall(0.8mm) in
  checks();
- holes: the screw's hole is 6.6mm, the medium clearance for a 1/4in screw
  (clearance() of UNC_QUARTER, typical; the project's [fits] clearance is
  0mm, a drilled hole comes out at its size); the tripod thread is the
  camera's, so nothing here is tapped; aicad has no threads, so the screw is
  named above and on the port;
- heads: counterbored 10.5mm across for the 9.5mm head (a half-millimetre
  size; DIN 974-1 has no 1/4in row), 0.4mm deeper than the 6.35mm head, over
  5.25mm of plate;
- edges: every outside edge is broken, 0.3mm, ends included, and the holes'
  mouths; the pin hole's mouth is a lead-in for the pin;
- tolerances: only the dowel's fit is tighter than the shop's default
  (about +-0.1mm): the pin is 3.000mm and its hole fit(3mm, "press"), 2.985mm
  with the project's [fits] press at -0.015mm, an interference of 15um, inside
  an N7 band for 3 to 6mm (4 to 16um, typical; ISO 286-2): stated in a check;
  nothing else is toleranced: the dovetail's 38mm and 45deg are the clamp's
  adjustable range, so the default holds.

Loads: the camera's weight rests on the seat (port camera, load down), the
clamp holds the plate up through its dovetail (port clamp, load up). The twist
load goes through the pin; it is a Part of its own, with no port of its own."""
from aicad import (Assembly, Bolt, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance,
                   fit, min_wall, mm)

# 1/4in-20 UNC cap screw: head sizes typical for ASME B18.3, clearance holes 1/4in close, medium, loose
UNC_QUARTER = Bolt(name="1/4-20 UNC", d=6.35 * mm, head_d=9.5 * mm, head_h=6.35 * mm, nut_af=11.1 * mm,
                   nut_h=5.6 * mm, clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm})

STOCK_W = 38 * mm  # the flat bar's width
STOCK_T = 12 * mm  # the flat bar's thickness: a stock size, not machined
STOCK_L = 94 * mm  # cut long, faced to length
CUTTER = 5 * mm  # the end mill for the counterbore


class Plate(Part):
    length: Length = 90 * mm  # the camera's base (given)
    width: Length = 38 * mm  # the Arca-Swiss dovetail, at its widest (typical)
    height: Length = 12 * mm  # the bar's own thickness
    bevel: Length = 4 * mm  # the dovetail's 45deg bevel: its width and its height are equal
    cbore_d: Length = 10.5 * mm  # the head's counterbore, 9.5mm head plus 1mm
    pin_x: Length = 25 * mm  # the pin's hole from the screw, along the plate
    pin_d: Length = 3 * mm  # the dowel's size
    pin_depth: Length = 6 * mm  # the dowel's engagement, twice its diameter
    screw: Bolt = UNC_QUARTER

    def build(self):
        w, h, b = self.width / 2, self.height, self.bevel
        # the section drawn on a plane square to x at the plate's left end (u +y, v +z), extruded along +x
        self.profile_plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(
            Sketch.path(start=(-w, 0 * mm))
            .line_to((w, 0 * mm), key="bottom")
            .line_to((w, h - b), key="flank_r")
            .line_to((w - b, h), key="bevel_r")
            .line_to((-w + b, h), key="seat")
            .line_to((-w, h - b), key="bevel_l")
            .close(key="flank_l")
            .on(self.profile_plane),
            self.length)
        sides = self.body.side
        # the screw's hole from the underside, the head's counterbore at the same place; the pin's hole from the seat
        depth = self.screw.head_h + 0.4 * mm
        self.cbore = Holes(self.cbore_d, depth).through(sides["bottom"])
        self.screw_hole = Holes(clearance(self.screw)).through(sides["bottom"])
        # on the seat (n +z, u +x, v +y, centre at the plate's middle), the pin's hole at +x
        self.pin_hole = Holes(fit(self.pin_d, "press"), self.pin_depth, at=[(self.pin_x, 0 * mm)]).through(
            sides["seat"])
        # edge breaks: the section's long edges, the two ends' outlines, and the holes' mouths
        convex = [("bottom", "flank_r"), ("flank_r", "bevel_r"), ("bevel_r", "seat"), ("seat", "bevel_l"),
                  ("bevel_l", "flank_l"), ("flank_l", "bottom")]
        for i, (a, b_) in enumerate(convex):
            self.add(f"long_break_{i}", Chamfer(0.3 * mm, edges_between=(sides[a], sides[b_])))
        self.end_break_1 = Chamfer(0.3 * mm, edges_of=self.body.start)
        self.end_break_2 = Chamfer(0.3 * mm, edges_of=self.body.end)
        self.cbore_break = Chamfer(0.3 * mm, edges_between=(sides["bottom"], self.cbore.wall))
        self.screw_break = Chamfer(0.3 * mm, edges_between=(sides["seat"], self.screw_hole.wall))
        self.pin_break = Chamfer(0.3 * mm, edges_between=(sides["seat"], self.pin_hole.wall))
        self.port("camera", sides["seat"], load="down")  # the camera rests on the seat
        self.port("clamp", sides["bottom"], load="up")  # the head holds the plate up through its dovetail
        self.port("tripod_screw", self.screw_hole, hardware=self.screw)  # 1/4in-20 UNC, into the camera's socket

    def checks(self):
        hole = clearance(self.screw)
        depth = self.screw.head_h + 0.4 * mm
        yield min_wall(0.8 * mm)
        yield check("stock: the plate fits the 38 x 12mm bar, 94mm long, with 2mm an end to face",
                    self.width <= STOCK_W and self.height == STOCK_T and self.length + 4 * mm <= STOCK_L)
        yield check("stock: the 12mm thickness is a stock bar size, so neither face is machined (typical)",
                    STOCK_T in [t * mm for t in (6, 8, 10, 12, 15, 20)])
        yield check("dovetail: 38mm across at its widest and 45deg sloped, the Arca-Swiss clamp's (typical)",
                    self.width == 38 * mm and self.bevel >= 3 * mm and self.height - self.bevel >= 4 * mm)
        yield check("the screw's hole is the 1/4in screw's clearance hole, 6.6mm (typical)",
                    hole >= self.screw.d and hole == 6.6 * mm)
        yield check("inside corners: the counterbore's radius is at least 1.3 times the 5mm cutter's and "
                    "a third of its depth (typical)",
                    self.cbore_d / 2 >= 1.3 * CUTTER / 2 and self.cbore_d / 2 >= depth / 3)
        yield check("pocket depth: the counterbore is 4 times its diameter deep at most, the hole likewise "
                    "(typical)",
                    depth <= 4 * self.cbore_d and self.height - depth <= 4 * hole)
        yield check("the counterbore takes the 9.5mm head, 0.4mm deeper than it, over 3mm or more of plate",
                    self.cbore_d > self.screw.head_d and self.height - depth >= 3 * mm)
        yield check("the pin's hole is 1.5 to 2 times the pin's diameter deep, and under 4 times (typical)",
                    1.5 * self.pin_d <= self.pin_depth <= 2 * self.pin_d)
        yield check("the pin's press fit: 4 to 16um of interference on the 3mm dowel (N7, typical)",
                    4e-3 * mm <= self.pin_d - fit(self.pin_d, "press") <= 16e-3 * mm)
        yield check("the pin's hole is 10mm or more from the counterbore, a lever against twist (typical)",
                    self.pin_x - self.pin_d / 2 - self.cbore_d / 2 >= 10 * mm)
        yield check("the pin's hole has 5mm or more of plate round it and below it (typical)",
                    self.height - self.pin_depth >= 5 * mm
                    and self.length / 2 - self.pin_x - self.pin_d / 2 >= 5 * mm)


class Pin(Part):
    """A 3 x 8mm hardened steel dowel pin, bought in: its origin is its base, standing up."""

    process = "none"  # bought in
    material = "steel"
    d: Length = 3 * mm
    length: Length = 8 * mm  # 6mm in the plate, 2mm standing proud

    def build(self):
        self.shank = Cylinder(self.d / 2, self.length)
        self.tip_break = Chamfer(0.3 * mm, edges_of=self.shank.end)  # the dowel's lead-in


class ArcaPlate(Assembly):
    def build(self):
        self.plate = Plate()
        # the pin stands in its hole: its base pin_depth below the seat, 2mm proud
        self.pin = Pin(d=self.plate.pin_d).at(self.plate.pin_x, 0 * mm, self.plate.height - self.plate.pin_depth)

    def checks(self):
        yield check("the pin stands 2mm or more proud of the seat, to engage the camera's hole (typical)",
                    self.pin.length - self.plate.pin_depth >= 2 * mm)


__main_part__ = ArcaPlate
