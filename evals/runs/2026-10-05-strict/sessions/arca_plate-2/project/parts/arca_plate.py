"""An Arca-Swiss quick-release plate for a camera: it screws into the
camera's tripod socket, clicks into a tripod head's Arca-Swiss clamp, and a
dowel in its top stops the camera twisting on it.

Intake (given = from the user, assumed = the designer's conventional answer):
- purpose: a quick-release plate, so the camera clicks into a tripod head that
  takes Arca-Swiss plates (given);
- what it carries: the camera and a lens, up to about 2kg, pushing down on the
  plate's top (assumed); the tripod head's jaws hold the plate by the two
  dovetail bevels (assumed: that is how an Arca-Swiss clamp works);
- how it is fixed to the camera: one screw into the camera's tripod socket,
  1/4"-20 UNC (ISO 1222), a socket cap screw from below (given: "screws into
  the camera's tripod socket"; the thread assumed, it is the universal one);
- must not twist: when the lens is tilted up or down the camera must not turn
  on the plate about the screw (given). The answer: a 3mm steel dowel in the
  plate's top, 22mm along from the screw, standing 2.5mm proud into a locating
  hole in the camera's base (assumed: many bodies have one; the dowel is
  fitted only where the camera has the hole, see the options);
- size: machined aluminium (6061), about 90mm long, the length of the camera's
  base (given): 90mm. Width and thickness are the Arca-Swiss dovetail's
  (assumed, the clamp's standard);
- plain or fancy: plain, a functional machined part, edges broken (assumed);
- the tripod socket's place along the base: at the plate's middle (assumed);
- tools: a small CNC mill, a 45deg chamfer / dovetail cutter for the bevels
  (assumed).

Bill of materials:
- 1 x machined plate, 6061 aluminium, 90 x 38 x 10mm, from 40 x 12 x 95mm bar;
- (context, not bought or made here: the user's tripod head with its Arca-Swiss
  clamp, modelled as TripodClamp);
- 1 x 1/4"-20 UNC x 5/16" (8mm) socket cap screw, steel, ISO 4762-style
  (head 9.5mm across, 6.35mm tall); it screws into the camera's socket, which
  is 5 to 6mm deep, so about 4.75mm of its thread enters it (from the plate's
  3.25mm floor under the head: 8mm - 3.25mm);
- 1 x 3mm x 9.5mm hardened steel dowel pin (h6), retained in its H7 hole with
  retaining compound (a slip fit, not a press fit); 7mm in the plate, 2.5mm
  standing proud.

Options considered:
1. a plain plate with a friction pad: a 1mm cork pad glued in a recess on the
   top, the screw alone holding the camera (the common budget plate). Modelled
   in options/arca_plate_pad.py and compared with `aicad compare`. It has no
   locating hole to match, but only friction (the screw's torque and the
   pad) keeps the camera from turning, and a long lens' weight tilting the
   body can overcome it;
2. a raised lip or rib along the plate's edge to butt the camera's base: not
   workable here, as the camera's base is flat and overhangs a 38mm plate on
   both sides, so there is nothing for the lip to meet;
3. a dowel (the chosen): a 3mm pin 22mm off the screw gives a 22mm lever arm,
   a positive stop against turning, at the cost of needing a locating hole in
   the camera (assumed present; where it is not, use option 1).
Chosen: 3, because the user said the plate "mustn't twist": a positive stop
beats friction. `aicad compare parts/arca_plate.py --option "pad
options/arca_plate_pad.py"` (both modelled): the dowel build is 201.903g
(whole assembly, with the context clamp) in 4 parts and 20 checks, the pad
build 195.919g in 3 parts and 16 checks; they differ in the dowel part and
its hole (3 Holes, 6 Chamfers) against the pad's recess (an extra Extrude, 2
Holes, 5 Chamfers). The dowel costs 6g and one reamed hole; the pad needs
no mating hole in the camera. Option 2 (a lip) is rejected on geometry and
not modelled.

Pieces: the plate (Plate: cnc, 6061 aluminium); the socket cap screw (Screw:
process none, steel, bought in); the dowel (Dowel: process none, steel, bought
in); the tripod head's clamp (TripodClamp: process none, a CONTEXT part, the
user's own, not made here, modelled only so the plate's bevels have the jaws
they bear on, 60mm long, its jaw faces meeting the bevels along a 3.5mm
strip). The Assembly (ArcaPlate) places them: the screw seated on the
counterbore's floor, the dowel in its hole, the clamp on the dovetail. The
camera is not modelled: it is the mating part at port `camera`.

Loads: the camera rests on the plate's top and pushes down into it
(port `camera`, load="down"); the tripod head's jaws bear on the two dovetail
bevels, each pushing up and inward along the bevel's normal (ports
`clamp_left`, `clamp_right`; the TripodClamp's jaws bear on them, so no load-unsupported). The screw's hole pattern (port `tripod_screw`) takes no
load: the screw only holds the camera on, the load goes through the top face.

Standards: the camera socket is 1/4"-20 UNC (ISO 1222, tripod connections). The
Arca-Swiss dovetail is the maker's de facto standard, not a published one:
the clamp width 38mm and the 45deg bevels are widely published (typical, from
makers' drawings); the dovetail's depth is a maker's value (typical). Each is
a named constant below.

Machining (machining-parts), rule by rule:
- stock: 40 x 12mm 6061 flat bar, cut to 95mm: the bar is milled 1mm off
  each flat face, the width's 1mm a side and 2.5mm off each end, to the plate's
  38 x 10 x 90mm; checked below;
- setups (two): setup 1, the bar lies flat in the vice gripped by its two long
  edges (12mm thick edges, vice jaws on parallels, the stock's underside the
  datum), top face up: the top is faced to 10mm of final height, the
  dowel's hole (7mm deep, reamed H7), the flange's and bevels' top edges
  chamfered; setup 2, the plate turned over and held by its two ends in
  soft jaws, the machined top (flat) the datum: the bevels, the rail's
  bottom, the counterbore and the clearance hole, all from underneath, then
  the bottom's edges broken. The bevels face downward and outward, so a
  45deg chamfer / dovetail cutter reaches them from the bottom with no
  undercut. No feature is cut through a face the jaws grip: setup 1 grips
  the long edges (cut only in setup 2, along the plate's side, from below);
  setup 2 grips the ends, which carry no holes. The bar's 2.5mm of extra
  length is left on the ends through setup 1 and faced off in setup 2;
- inside corners: the dovetail's two concave corners (rail wall to bevel)
  are 0.5mm round: the cutter tip's radius (a dovetail or chamfer mill, typical
  0.5mm). No pocket and no vertical inside corner exists: the counterbore, the
  hole and the pin hole are round, drilled or bored;
- hole depths: the counterbore 6.75mm deep in an 11mm bore (less than 4
  times its diameter), the clearance hole 6.6mm over 3.25mm of plate, the
  dowel hole 7mm deep (2.3 times its diameter, a reamed hole under 4 times,
  typical);
- the screw hole is ISO 273's medium 6.6mm (the 1/4" screw is 6.35mm, M6's
  6.6mm hole is its nearest standard drill); the counterbore is DIN 974-1's M6
  11mm for a 9.5mm 1/4" cap screw head, 0.4mm deeper than its 6.35mm head, over
  3.25mm of plate (at least 3mm); the dowel hole 3.01mm, H7, reamed (the one fit);
- tolerances: the dowel's H7 hole (close fit, [fits] close = +0.01mm, inside
  H7's 0 to +10um at 3mm) is the one reamed fit. The dovetail's 38mm width
  and its bevels are the only locating faces: held to 38.0 mm, 0 / -0.1mm
  (assumed; the clamp's jaws adjust), nothing else tighter than the shop's
  default, about +-0.1mm (typical);
- every outside edge is broken with a 0.5mm chamfer, the counterbore's, the
  hole's and the pin hole's mouths included; the dowel's hole edge too.
No thread is cut in the plate: the screw's thread goes in the camera's socket.
"""
import math

from aicad import (Assembly, Bolt, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance,
                   fit, gap, min_wall, mm, no_interference)

# Arca-Swiss dovetail (makers' drawings, typical): clamp width and 45deg bevels
CLAMP_WIDTH = 38 * mm  # the dovetail's widest, where the jaws close on it (typical)
BEVEL_RISE = 4 * mm  # the 45deg bevel's height; its inset is the same (typical)
# 1/4"-20 UNC socket cap screw (ISO 1222 socket; screw per ASME B18.3, typical)
TRIPOD_SCREW = Bolt(name="1/4-20", d=6.35 * mm, head_d=9.525 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
                    clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 6.9 * mm})  # normal: ISO 273 M6's 6.6mm


def rounded_rect(w, h, r):
    """A w x h rectangle about the origin, its corners r round: a recess's outline, as the cutter leaves it."""
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r).close(fillet=r))


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"
    anti_twist = "dowel"  # "dowel": the chosen; "pad": option 1, a cork pad's recess instead (options/arca_plate_pad.py)
    length: Length = 90 * mm  # given: about 90mm, the camera's base
    width: Length = CLAMP_WIDTH
    thickness: Length = 10 * mm  # the plate's height, bevels and flange
    flange: Length = 3 * mm  # the top flange, vertical sides, above the bevel (typical)
    rail: Length = 3 * mm  # the rail's vertical side below the bevel
    inset: Length = BEVEL_RISE  # each bevel's inset: 45deg when it equals its rise
    corner: Length = 0.5 * mm  # the dovetail cutter's tip radius, in the concave corner (typical)
    stock_w: Length = 40 * mm  # flat bar stock, 40 x 12mm
    stock_t: Length = 12 * mm
    stock_l: Length = 95 * mm
    cbore_d: Length = 11 * mm  # DIN 974-1's counterbore for an M6 cap screw (the 1/4" cap's 9.5mm head)
    cbore_extra: Length = 0.4 * mm  # deeper than the head is tall
    pin_d: Length = 3 * mm  # the dowel
    pin_depth: Length = 7 * mm  # blind, from the top
    pin_x: Length = 22 * mm  # from the screw, along the length: the anti-twist lever arm
    edge: Length = 0.5 * mm  # the edge break
    pad_l: Length = 70 * mm  # option 1's cork pad recess
    pad_w: Length = 30 * mm
    pad_d: Length = 1 * mm
    pad_corner: Length = 4 * mm  # 1.3 times a 6mm end mill's 3mm radius, rounded up (typical)
    screw: Bolt = TRIPOD_SCREW

    def build(self):
        rise = self.thickness - self.flange - self.rail  # the bevel's height
        w, r = self.width / 2, self.width / 2 - self.inset  # half the width at the flange; at the rail
        t = self.thickness
        # the section is drawn square to x (n +x, u +y, v +z), starting 45mm back so the extrusion is centred
        self.side_plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(
            Sketch.path(start=(-r, 0 * mm))
            .line_to((r, 0 * mm), key="bottom")
            .line_to((r, self.rail), key="rail_right").fillet(self.corner)
            .line_to((w, self.rail + rise), key="bevel_right")
            .line_to((w, t), key="flange_right")
            .line_to((-w, t), key="top")
            .line_to((-w, self.rail + rise), key="flange_left")
            .line_to((-r, self.rail), key="bevel_left").fillet(self.corner)
            .close(key="rail_left")
            .on(self.side_plane),
            self.length)
        top, bottom = self.body.side["top"], self.body.side["bottom"]
        # the screw's counterbore and clearance hole, from underneath, at the plate's middle
        head_depth = self.screw.head_h + self.cbore_extra
        self.cbore = Holes(self.cbore_d, head_depth, at=[(0 * mm, 0 * mm)]).through(bottom)
        self.screw_hole = Holes(clearance(self.screw), at=[(0 * mm, 0 * mm)]).through(bottom)
        if self.anti_twist == "dowel":
            # the dowel's H7 hole, blind, from the top, pin_x along the length (the top's u is +x)
            self.pin_hole = Holes(fit(self.pin_d, "close"), self.pin_depth, at=[(self.pin_x, 0 * mm)]).through(top)
            self.pin_mouth = Chamfer(self.edge, edges_between=(top, self.pin_hole.wall))
        else:
            self.pad_recess = Extrude(rounded_rect(self.pad_l, self.pad_w, self.pad_corner).on(top), self.pad_d,
                                      cut=True)
        self.cbore_mouth = Chamfer(self.edge, edges_between=(bottom, self.cbore.wall))
        # edges broken: the outside edges of the top, the bottom and the two ends, then the hole mouths
        self.break_top = Chamfer(self.edge, edges_of=top)
        self.break_bottom = Chamfer(self.edge, edges_of=bottom)
        self.break_ends = Chamfer(self.edge, edges_of=self.body.start)
        self.break_far_end = Chamfer(self.edge, edges_of=self.body.end)
        self.port("camera", top, load="down")  # the camera rests on the top and pushes down into it
        self.port("clamp_right", self.body.side["bevel_right"], load=(0, -1, 1))  # the jaw pushes up and inward
        self.port("clamp_left", self.body.side["bevel_left"], load=(0, 1, 1))
        self.port("tripod_screw", self.screw_hole, hardware=self.screw)  # 1/4"-20 UNC into the camera's socket
        if self.anti_twist == "dowel":
            self.port("pin_seat", self.pin_hole.wall)  # the dowel's H7 hole's wall: the gap's face
        self.port("screw_wall", self.screw_hole.wall)  # the clearance hole's wall: the gap's face

    def checks(self):
        t = self.thickness
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield check("stock: the plate sits within a 40 x 12 x 95mm bar, 1mm a flat face and 2.5mm an end to machine "
                    "(typical)", self.width + 2 * mm <= self.stock_w and t + 2 * mm <= self.stock_t
                    and self.length + 5 * mm <= self.stock_l)
        yield check("the dovetail's bevels are 45deg: the inset equals the bevel's rise",
                    abs(self.inset - (t - self.flange - self.rail)) < 0.01 * mm)
        yield check("the dovetail is the Arca-Swiss clamp's 38mm wide (typical, makers' drawings)",
                    abs(self.width - 38 * mm) < 0.01 * mm)
        yield check("the dovetail cutter's tip radius in the concave corners: 0.2 to 0.5mm (typical)",
                    0.2 * mm <= self.corner <= 0.5 * mm)
        yield check("the counterbore takes the screw's head below the bottom, over at least 3mm of plate (DIN 974-1)",
                    self.cbore_d > self.screw.head_d
                    and t - (self.screw.head_h + self.cbore_extra) >= 3 * mm)
        head_depth = self.screw.head_h + self.cbore_extra
        yield check("drilled holes: each at most 4 times its diameter deep (typical), and 3mm or more of plate left "
                    "under the dowel hole",
                    head_depth <= 4 * self.cbore_d and t - head_depth <= 4 * clearance(self.screw)
                    and (self.anti_twist != "dowel"
                         or (self.pin_depth <= 4 * self.pin_d and t - self.pin_depth >= 3 * mm)))
        yield check("the edge break is 0.2 to 0.5mm (typical)", 0.2 * mm <= self.edge <= 0.5 * mm)
        if self.anti_twist == "dowel":
            yield check("the dowel's H7 hole: 3.000 to 3.010mm, [fits] close = +0.01mm (the one reamed fit)",
                        0 * mm <= fit(self.pin_d, "close") - self.pin_d <= 0.010 * mm + 1e-9 * mm)
            yield check("the dowel is 20mm or more from the screw: a lever arm against twist (typical)",
                        self.pin_x >= 20 * mm)
        else:
            yield check("the pad recess's corners: at least 1.3 times a 6mm cutter's radius and a third of its depth",
                        self.pad_corner >= 1.3 * 3 * mm and self.pad_corner >= self.pad_d / 3)
            yield check("the pad recess is at most 4 times its width deep, and 3mm of the flange's top stays "
                        "either side", self.pad_d <= 4 * self.pad_w and self.width - self.pad_w >= 6 * mm)


class Screw(Part):
    process = "none"
    material = "steel"
    length: Length = 8 * mm  # the 1/4"-20 x 5/16" cap screw's shank
    screw: Bolt = TRIPOD_SCREW

    def build(self):
        # the shank first, then the head hung below it: the screw's origin is at the head's bearing face
        self.shank = Cylinder(self.screw.d / 2, self.length)
        self.head = Cylinder(self.screw.head_d / 2, self.screw.head_h).on(self.shank.start)
        self.port("shank_side", self.shank.side)  # for the gap to the clearance hole's wall


class Dowel(Part):
    process = "none"
    material = "steel"
    length: Length = 9.5 * mm  # 7mm in the plate, 2.5mm proud
    d: Length = 3 * mm

    def build(self):
        self.pin = Cylinder(self.d / 2, self.length)
        self.port("side", self.pin.side)


class TripodClamp(Part):
    """The tripod head's Arca-Swiss clamp: a CONTEXT part, the user's own and not made here.
    It is modelled only so the plate's dovetail has jaws to bear on: a channel with two 45deg jaws
    (the head's jaws, 60mm long) that meet the plate's bevels along a 3.5mm strip."""
    process = "none"
    material = "aluminium_6061"
    length: Length = 60 * mm  # the clamp's jaw length (assumed)
    width: Length = 70 * mm
    jaw_gap: Length = 16.5 * mm  # the jaw's inner wall, half the width between the jaws

    def build(self):
        g, w = self.jaw_gap, self.width / 2
        # the plate's bevel runs from (15, 3) to (19, 7); the jaw's face is that line from y=16.5 to y=19
        self.side_plane = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(
            Sketch.path(start=(-w, -8 * mm))
            .line_to((w, -8 * mm), key="base")
            .line_to((w, 7 * mm), key="outside_right")
            .line_to((19 * mm, 7 * mm), key="top_right")
            .line_to((g, 7 * mm - (19 * mm - g)), key="jaw_right")
            .line_to((g, -3 * mm), key="wall_right")
            .line_to((-g, -3 * mm), key="floor")
            .line_to((-g, 7 * mm - (19 * mm - g)), key="wall_left")
            .line_to((-19 * mm, 7 * mm), key="jaw_left")
            .line_to((-w, 7 * mm), key="top_left")
            .close(key="outside_left")
            .on(self.side_plane),
            self.length)
        self.port("jaw_right", self.body.side["jaw_right"])
        self.port("jaw_left", self.body.side["jaw_left"])


class ArcaPlate(Assembly):
    plate_class = Plate
    has_dowel = True

    def build(self):
        self.plate = self.plate_class()
        self.clamp = TripodClamp()
        # the screw's origin is its head's bearing face, on the counterbore's floor
        self.screw = Screw().at(0 * mm, 0 * mm, self.plate.screw.head_h + self.plate.cbore_extra)
        if self.has_dowel:
            self.dowel = Dowel().at(self.plate.pin_x, 0 * mm, self.plate.thickness - self.plate.pin_depth)

    def checks(self):
        p = self.plate
        floor = p.thickness - (p.screw.head_h + p.cbore_extra)  # the plate's thickness under the head
        yield no_interference(self.plate, self.screw)
        yield no_interference(self.plate, self.clamp)
        yield gap(self.clamp.jaw_right, self.plate.clamp_right, at_most=0.01 * mm)  # the jaw bears on the bevel
        yield gap(self.clamp.jaw_left, self.plate.clamp_left, at_most=0.01 * mm)
        yield gap(self.screw.shank_side, self.plate.screw_wall, at_least=0.1 * mm, at_most=0.2 * mm)
        yield check("the screw enters the camera's socket by 4 to 6mm (a socket is 5 to 6mm deep, typical)",
                    4 * mm <= self.screw.length - floor <= 6 * mm)
        if self.has_dowel:
            yield no_interference(self.plate, self.dowel)
            yield gap(self.dowel.side, self.plate.pin_seat, at_least=0 * mm, at_most=0.02 * mm)
            yield check("the dowel stands 2 to 3mm proud of the top, into the camera's locating hole (assumed)",
                        2 * mm <= self.dowel.length - p.pin_depth <= 3 * mm)
            yield check("the dowel is 3mm, the hole's nominal (H7 hole, h6 dowel: a slip fit)",
                        self.dowel.d == p.pin_d)


__main_part__ = ArcaPlate
