"""An Arca-Swiss quick-release camera plate: a machined aluminium bar with a
38mm Arca-Swiss dovetail along its long edges, a 1/4-20 screw through it into
the camera's tripod socket, and a steel dowel that stops it twisting.

Intake (given: from the user; assumed: by the designer):
- purpose: a plate that clicks into a tripod head taking Arca-Swiss plates
  (given), and is screwed to the camera's tripod socket (given);
- what it carries: the camera and lens, up to about 2kg, resting on the
  plate's top face and held by the clamp through the dovetail (assumed);
- what it must resist: twisting about the screw when the lens is tilted up
  or down (given); how: a dowel pin in a hole in the camera's base beside the
  tripod socket (assumed; the camera must have one, say a 4mm pin hole 25mm
  from the socket; the pin's offset is `pin_off`);
- plain or fancy: plain, a functional machined part, no engraving, bare or
  anodised (assumed);
- size: about 90mm long, the length of the camera's base (given); 90mm is
  taken as exact;
- process and material: machined from 6061 aluminium (given); a small CNC
  mill, a 6mm end mill and a 45deg chamfer cutter (assumed);
- width and profile: the Arca-Swiss dovetail, 38mm wide across the widest
  part, its two flanks at 45deg, the widest part on the clamp side so the
  clamp's jaws grip the flanks and cannot lift the plate off (assumed from
  the standard: aicad's skills carry no Arca-Swiss numbers, so every size
  below is typical from makers' plates: the 38mm width and 45deg flanks are
  the dovetail, the 12mm height, 4mm flank rise and 1mm land are the
  designer's);
- fixing: one 1/4-20 UNC cap screw (the tripod thread, 6.35mm, 20 threads
  to the inch), its head recessed below the clamp face, through the plate
  into the camera's socket (assumed: the universal tripod thread);
- tolerances: the shop's default of about +-0.1mm everywhere, the dowel's
  press fit and the dovetail's width the only exceptions (assumed).

Bill of materials (bought in, named):
- 1 x 1/4-20 UNC x 12 to 16mm socket-head cap screw, steel, the head
  9.5mm across and 6.35mm tall (the thread goes into the camera's socket,
  which is 4 to 6mm deep: screw length = the 5.25mm of plate under the
  counterbore plus the socket's depth);
- 1 x 4mm steel dowel pin, 8mm long (ISO 8734 / ISO 2338 type), pressed in;
- the camera's own socket and pin hole are not part of this design.

Options considered:
1. a plate with a pressed dowel pin 25mm from the screw, standing 3mm proud,
   that enters a hole in the camera's base (chosen);
2. a plate with a raised 2mm lip at each end, the camera's base sitting
   between them (options/arca_plate_lip.py, 96mm long so the 90mm base sits
   between two 3mm lips);
3. friction only, a plain plate with a cork pad: not modelled; it is what
   twists when the lens is tilted, which is what the user ruled out.
`aicad compare parts/arca_plate.py --option "lip options/arca_plate_lip.py"`
was run: pin plate 38 x 90 x 15mm (with its pin), 91.6g, 18 of 18 checks;
lip plate 38 x 96 x 14mm, 98.1g, 11 of 11 checks. The lip plate is 6mm
longer, 6.5g heavier, needs 14mm bar and a 2mm face pocket (so more cutting,
and a vertical inside corner at each lip), and works only if the camera's
base is exactly 90mm.
Chosen: 1, because a pin resists the twist from 25mm away with no machining
beyond a reamed hole and no dependence on the camera base's exact length.

Pieces: two. The plate (CNC, aluminium 6061) and the dowel pin (bought in,
process none, steel), the pin pressed into the plate's pin hole (a joint on
the hole's floor). The 1/4-20 screw is bought in and named above; the plate
carries its holes (a counterbore for the head and a clearance hole). The
loads: the camera sits on the plate's top face, `camera`, load "down"; the
clamp holds the plate up through the dovetail, whose seat is the plate's
underside, `clamp`, load "up". The screw's pattern port `camera_screw` takes
no load; the load at that interface is on the `camera` face port.

The design for machining (machining-parts), rule by rule:
- stock: 40 x 12mm 6061 flat bar, cut 95mm long. The 12mm thickness is a
  stock size (6, 8, 10, 12, 15, 20mm, typical), so the top and underside are
  the stock's faces and are not machined; the width is taken down from 40 to
  the 38mm dovetail, and the length from 95 to 90mm (2.5mm a side faced
  off);
- setups, two. Setup 1, the underside up: the bar lies on parallels in a
  vice, gripped by its long sides (the stock faces, 40mm apart); the datum is
  the top face (the stock's), every depth measured from it; the cutter comes
  down on the underside for the 11mm counterbore (6.75mm deep) and the 6.6mm
  clearance hole through; the jaws hold the long sides, which are not cut in
  this setup. Setup 2, the top up: the bar lies on a fixture plate, its
  underside (the stock face) the datum for every height, pulled down by the
  1/4-20 screw through its own counterbored hole and located against two
  pins on its long sides; the cutter comes down on the top for the dovetail
  flanks and the 38mm sides (one chamfer-mill pass each, the flank faces up
  and out, so no undercut and no special cutter), the 4mm reamed pin hole,
  the end faces to 90mm, and the 0.4mm breaks round the top; nothing is cut
  through a face the screw or pins hold. The bottom's long edges face the
  fixture in setup 2, so their 0.4mm break is a hand-deburring pass, not a
  third setup;
- inside corners: the plate has no pocket, slot or step with a vertical
  inside corner: the dovetail's flank meets the vertical flank above it at
  a 135deg corner along the length, cut by the side of the chamfer mill, and
  every vertical corner of the outline is an outside corner;
- hole depths: the through hole is 12mm deep in a 6.6mm hole (1.8
  diameters), the counterbore 6.75mm in 11mm, the pin hole 5mm in 4mm, all
  under 4 diameters;
- holes: 6.6mm is ISO 273's M6 medium clearance (1/4in is 6.35mm, so 0.25mm
  clear), a standard drill; 4mm is a standard drill, reamed; the 11mm
  counterbore is DIN 974-1's for an M6 cap screw, 1.5mm wider than the 9.5mm
  head, 0.4mm deeper than the head is tall, leaving 5.25mm of plate under
  it; no tapped hole in the plate (the thread, 1/4-20 UNC, is the camera's
  socket's and is named on the port `camera_screw` and here; aicad has no
  threads);
- tolerances: only the dowel's press fit, 15um interference, a pressed
  dowel in the reamed hole (the project's [fits] press = -0.015mm, so the
  hole is 3.985mm); and the dovetail width, 38.0mm to 37.9mm, since the
  clamp's jaws close on it (a locating face); everything else at the shop's
  default;
- edges: every outside edge is broken 0.4mm: the top's long edges, the
  dovetail's bottom corners (by hand) and every end edge with a chamfer,
  and each hole's mouth; the 135deg corners between the land and the flank
  are already open.

Departures from a skill's convention, and why: the dovetail's flanks are cut
with a chamfer mill rather than the round end mill the skill assumes, and are
not a pocket. working-to-a-standard's every-dimension and constants items are
followed only in part: aicad's skills have no Arca-Swiss table, so the 38mm
width and 45deg flank are from the dovetail's maker-published profile
(typical), and every other size is mine. designing-an-object's `compare`
item is answered for the anti-twist choice only (pin against lips).
"""
from math import atan2, degrees

from aicad import (Assembly, Bolt, Box, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check,
                   clearance, fit, joint, min_wall, mm)

# the tripod thread, 1/4-20 UNC: not in the catalog, so a Bolt of its own (the cap screw's head sizes from
# a maker's table, typical); clearances: ISO 273 M6 medium, 6.6mm, the nearest standard drill
UNC_1_4 = Bolt(name="1/4-20 UNC", d=6.35 * mm, head_d=9.5 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
               clearances={"close": 6.6 * mm, "normal": 6.6 * mm, "loose": 6.6 * mm})

ARCA_WIDTH = 38 * mm  # the Arca-Swiss dovetail, across its widest part (typical, makers' plates)
ARCA_FLANK = 45  # degrees: each flank (typical, makers' plates)


class Plate(Part):
    anti_twist = "pin"  # the option: a pressed dowel ("pin") or a lip at each end ("lip")
    length: Length = 90 * mm  # the camera base's length (given)
    height: Length = 12 * mm  # a stock thickness: the top and underside are not machined
    dovetail: Length = ARCA_WIDTH
    land: Length = 1 * mm  # the vertical land at the bottom edge, so the widest part is a flat 38mm
    bevel: Length = 4 * mm  # each flank's rise (and run): 45deg
    brk: Length = 0.4 * mm  # an edge break (0.2 to 0.5mm, typical)
    cbore_d: Length = 11 * mm  # DIN 974-1's counterbore for an M6 cap screw (typical shop value)
    pin_d: Length = 4 * mm
    pin_off: Length = 25 * mm  # the dowel from the screw, along the length
    pin_depth: Length = 5 * mm  # the dowel's depth in the plate
    lip_t: Length = 3 * mm  # the lip option: each lip's length along the plate, and height
    lip_h: Length = 2 * mm
    stock_w: Length = 40 * mm  # the flat bar
    stock_t: Length = 12 * mm
    stock_l: Length = 95 * mm
    screw: Bolt = UNC_1_4

    def flank_run(self):
        """How far in each flank runs, from the widest part to the vertical above it: the profile's own points."""
        return self.dovetail / 2 - self.top_u()

    def top_u(self):
        """Half the width above the flanks: the flank starts at the land's top and rises `bevel` while running in
        `bevel`, so it is 45deg."""
        return self.dovetail / 2 - self.bevel

    def build(self):
        w, b, h = self.dovetail / 2, self.brk, self.height
        top_u = self.top_u()
        # the profile is drawn on a plane square to y (n -y, u +x, v +z), half the length to +y
        self.side_plane = Datum.frame(at=(0 * mm, self.length / 2, 0 * mm), normal="-y")
        self.body = Extrude(
            Sketch.path(start=(0 * mm, 0 * mm))
            .line_to((w - b, 0 * mm), key="bottom")
            .line_to((w, b), key="bottom_break")
            .line_to((w, self.land), key="land")
            .line_to((top_u, self.land + self.bevel), key="bevel")
            .line_to((top_u, h - b), key="flank")
            .line_to((top_u - b, h), key="top_break")
            .line_to((0 * mm, h), key="top")
            .mirror("v")
            .on(self.side_plane),
            self.length)
        top, bottom = self.body.side["top"], self.body.side["bottom"]
        self.cbore = Holes(self.cbore_d, self.screw.head_h + 0.4 * mm, at=[(0 * mm, 0 * mm)]).through(bottom)
        self.screw_hole = Holes(clearance(self.screw), at=[(0 * mm, 0 * mm)]).through(top)
        if self.anti_twist == "pin":
            self.pin_hole = Holes(fit(self.pin_d, "press"), self.pin_depth, at=[(0 * mm, self.pin_off)]).through(top)
            self.pin_entry = Chamfer(b, edges_between=(top, self.pin_hole.wall))
            self.port("pin_seat", self.pin_hole.bottom)
        else:
            lip_u = 2 * (top_u - b)  # the lips span the flat top
            for i, sign in enumerate((-1, 1)):
                self.add(f"lip_{i}", Box(lip_u, self.lip_t, self.lip_h).on(
                    top, offset=(0 * mm, sign * (self.length / 2 - self.lip_t / 2))))
        self.end_break = Chamfer(b, edges_of=self.body.start)
        self.far_end_break = Chamfer(b, edges_of=self.body.end)
        self.screw_entry = Chamfer(b, edges_between=(top, self.screw_hole.wall))
        self.cbore_entry = Chamfer(b, edges_between=(bottom, self.cbore.wall))
        self.port("camera", top, load="down")  # the camera rests on the top
        self.port("clamp", bottom, load="up")  # the tripod's clamp holds the plate up through the dovetail
        self.port("camera_screw", self.screw_hole, hardware=self.screw)  # 1/4-20 UNC, into the camera's socket
        if self.anti_twist == "lip":
            self.allow("port-obstructed", on=self.camera,
                       reason="the lips at each end stand on the camera face by design: the camera sits between them")

    def checks(self):
        yield min_wall(0.8 * mm)  # metal, 0.8mm or more (typical)
        yield check("Arca-Swiss dovetail: 38mm across the widest part", self.dovetail == ARCA_WIDTH)
        yield check("Arca-Swiss dovetail: each flank at 45deg",
                    abs(degrees(atan2(self.bevel / mm, self.flank_run() / mm)) - ARCA_FLANK) < 0.01)
        yield check("the flanks leave a top face at least 25mm wide for the camera (typical)",
                    2 * (self.top_u() - self.brk) >= 25 * mm)
        yield check("stock: cut from 40 x 12mm flat bar, 95mm long; every size within it",
                    self.dovetail <= self.stock_w and self.height <= self.stock_t and self.length <= self.stock_l)
        yield check("the 12mm thickness is a stock bar size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.height == t * mm for t in (6, 8, 10, 12, 15, 20)))
        yield check("the counterbore takes the cap screw's head below the clamp face (DIN 974-1, 11mm for M6)",
                    self.cbore_d > self.screw.head_d and self.cbore_d == 11 * mm)
        yield check("at least 3mm of plate under the counterbore (typical)",
                    self.height - (self.screw.head_h + 0.4 * mm) >= 3 * mm)
        yield check("the screw hole is ISO 273's 6.6mm clearance, over the screw's 6.35mm",
                    clearance(self.screw) == 6.6 * mm and clearance(self.screw) > self.screw.d)
        yield check("hole depths at most 4 times their diameters (typical): through hole and counterbore",
                    self.height <= 4 * clearance(self.screw) and self.screw.head_h + 0.4 * mm <= 4 * self.cbore_d)
        yield check("every outside edge is broken 0.2 to 0.5mm (typical)", 0.2 * mm <= self.brk <= 0.5 * mm)
        if self.anti_twist == "pin":
            yield check("pin hole at most 4 times its diameter deep (typical)", self.pin_depth <= 4 * self.pin_d)
            yield check("the dowel is pressed in by 15um, inside the project's press fit: its hole is 3.985mm",
                        abs((self.pin_d - fit(self.pin_d, "press")) - 0.015 * mm) < 1e-6 * mm)
            yield check("the pin hole stays 5mm or more from the screw's counterbore wall (web, typical)",
                        self.pin_off - self.cbore_d / 2 - self.pin_d / 2 >= 5 * mm)
            yield check("the dowel is 20mm or more from the screw, so it resists the twist from a long arm (typical)",
                        self.pin_off >= 20 * mm)


class Pin(Part):
    process = "none"  # bought in
    material = "steel"
    d: Length = 4 * mm
    length: Length = 8 * mm  # 5mm in the plate, 3mm proud into the camera's pin hole

    def build(self):
        self.body = Cylinder(self.d / 2, self.length)
        self.port("foot", self.body.bottom)  # its bottom, seated on the pin hole's floor


class ArcaPlate(Assembly):
    def build(self):
        self.plate = Plate()
        self.pin = Pin()
        joint(self.plate.pin_seat, self.pin.foot)

    def checks(self):
        yield check("the dowel stands 2 to 4mm proud of the top, to enter the camera's pin hole (typical)",
                    2 * mm <= self.pin.length - self.plate.pin_depth <= 4 * mm)
        yield check("the dowel's diameter is the pin hole's nominal 4mm", self.pin.d == self.plate.pin_d)
        yield check("the dowel is at least 1.25 times its diameter in the plate (typical)",
                    self.plate.pin_depth >= 1.25 * self.pin.d)


__main_part__ = ArcaPlate
