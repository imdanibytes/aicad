# file: parts/arca_plate.py
"""An Arca-Swiss quick-release plate, machined from 6061 aluminium: a 38mm
dovetail plate 90mm long that screws to a camera's 1/4-20 tripod socket and
clicks into a tripod head's Arca-Swiss clamp. A steel anti-twist pin stands
in the plate's top face, in a locating hole in the camera's base, and keeps
the camera from turning on the single screw.

Intake:
- purpose: a quick-release plate, so a camera clicks into a tripod head that
  takes Arca-Swiss plates (given);
- what it carries: the camera and a lens, about 2kg, resting on the plate's
  top face and held by the tripod socket's screw; the clamp's jaws hold the
  plate on its two 45deg bevels (assumed);
- must not twist: the camera must not turn on the plate about the screw when
  the lens is tilted up or down (given), so the plate has an anti-twist pin
  beside the screw (assumed: the conventional answer);
- length: about 90mm, the length of the camera's base (given); exactly 90mm
  (assumed);
- plain or fancy: plain, a functional machined part, no logo (assumed);
- process and material: machined aluminium 6061 (given), on a small CNC mill
  with a 45deg chamfer cutter and a drill (assumed);
- the dovetail: the Arca-Swiss clamp's 38mm width across the top of the
  bevels and its 45deg bevels (assumed: it must mate with the user's clamp,
  so it is the clamp's, not a size to choose);
- thickness: 10mm, a stock flat-bar thickness (assumed);
- fixings: the camera's 1/4-20 UNC tripod socket, reached by a 1/4-20
  socket-cap screw that passes up through the plate from below (assumed;
  1/4-20 is the camera trade's tripod thread);
- the camera's base: flat, with an anti-twist locating hole 25mm from its
  tripod socket along the length, for the pin (assumed: aicad cannot know the
  user's camera, so CAMERA_HOLE_AT must be set from it; a camera with no
  locating hole takes option 2 below, which holds by friction).

Bill of materials:
- 1 x 6061 aluminium flat bar, 100 x 40 x 10mm, the plate's stock;
- 1 x 1/4-20 UNC socket-cap screw (head 9.5mm across, 6.35mm high), 20mm
  long (assumed: 10mm of plate under the head and about 12mm into the
  socket, a typical socket depth);
- 1 x 3 x 12mm hardened steel dowel pin (ISO 2338, m6), pressed in from the
  plate's underside until flush with it.

Working to a standard (working-to-a-standard): the Arca-Swiss dovetail is a
de facto standard of the camera trade, not a published one, and the skills
carry no table for it: the 38mm width and the 45deg bevel are the clamp
makers' nominal values (typical: from the makers' drawings as generally
known; none of the skills' sources lists them), so they are named constants
marked typical. The 4mm bevel height and the 10mm thickness are the plate's
own typical values, not the clamp's. The 1/4-20 tripod socket is the camera
trade's thread.

Options considered (`aicad compare parts/arca_plate.py options/arca_plate_slot.py`):
1. a fixed 1/4-20 hole and a steel dowel pin standing in the top face, 25mm
   from the screw, in the camera's locating hole (chosen): the anti-twist is
   positive, the pin bears on the hole's wall and not on friction; 2 parts,
   38 x 90 x 12mm, 86.7g, 20 of 20 checks;
2. a 20mm slot for the screw (the camera slides to balance) and a 1.5mm cork
   pad on the top face, no pin and no hole needed in the camera: 2 parts,
   38 x 90 x 11.5mm, 82.3g, 8 of 8 checks. It holds the camera by friction
   alone, so the screw's thread and the pad's grip carry the whole twist
   when the lens tilts, which is what the user said must not happen; it is
   what a camera with no locating hole needs, and it is kept in options/;
3. an L-plate with a lip against the camera's side: it twists less, but it
   is camera-specific, and the user asked for a plate the length of the base
   (not modelled).
The pin costs 4.4g and 0.5mm of height over the pad's plate, and makes the
plate positive against twist; that is why option 1.

The design for machining (machining-parts), rule by rule:
- stock: 100 x 40 x 10mm 6061 flat bar, 10mm a stock thickness, so the
  thickness is not machined; the plate is profiled from it, 5mm of margin at
  each end for the vice;
- one setup, and how it is held: the plate lies with its top face (the
  stock's own face, the datum for every depth) down on parallels in the vice,
  which grips the bar's 100mm ends (the 5mm margins); the 45deg bevels (a
  chamfer cutter: the plate narrows toward the underside, so seen from the
  cutter's side the bevel is an open slope, never an undercut), the flanks'
  profiling, the counterbore, the screw hole and the pin hole are all cut
  from the underside, so nothing needs a second side; the margins are then
  sawn off and the end faces and corners deburred to the same 0.5mm break;
- no pockets with vertical inside corners: the counterbore is a round hole
  and the dovetail is a chamfer, so no inside corner needs a radius, and
  there is no pocket to dog-bone;
- the counterbore is 6.75mm deep in an 11mm bore, far under 4 times its
  width; the screw hole through the 3.25mm left is 3.25mm long, under 4
  times its 6.6mm diameter; the pin hole is 10mm through, 3.3 times its
  3mm diameter, under 4 times (typical);
- the 1/4 screw's head is counterbored to 11mm (DIN 974-1's M6 size, the
  nearest to a 9.5mm head), 0.4mm deeper than the head, leaving 3.25mm of
  plate (3mm or more, typical) under it; the head is wholly inside the
  plate, so the clamp's floor and jaws never touch it;
- the screw hole is the ISO 273 medium clearance for 1/4" (6.6mm), drilled,
  with [fits] clearance at 0mm; aicad has no threads: the thread is the
  camera's 1/4-20 UNC, named on the port's hardware=UNC_1_4;
- the pin hole is a dowel hole: H7 (0 to +12um at 3mm), fit(3mm, "close")
  with [fits] close at +0.01mm, the one fit in the part; the 3mm m6 pin makes
  a transition to light press fit (hole 3.000 to 3.010mm, pin 3.002 to
  3.008mm); every other size is at the shop's default, about +-0.1mm
  (typical);
- every outside edge is broken with a 0.5mm chamfer: the long edges drawn
  into the profile (the top's, the underside's, the bevels'), the end faces'
  edges and vertical corners, and the mouth of each hole.
"""
import math

from aicad import (Angle, Assembly, Bolt, Chamfer, Cylinder, Datum, Extrude, Holes, Length, Part, Sketch, check,
                   clearance, deg, fit, gap, min_wall, mm, no_interference)

# the 1/4-20 UNC socket-cap screw (the camera's tripod thread); the catalog has no inch sizes
UNC_1_4 = Bolt(name="UNC_1_4", d=6.35 * mm, head_d=9.5 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
               clearances={"close": 6.5 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm})

ARCA_WIDTH = 38 * mm  # the Arca-Swiss clamp's nominal width across the top of the bevels (typical, makers' drawings)
ARCA_ANGLE = 45 * deg  # the clamp jaws' bevel angle (typical, makers' drawings)
STOCK_THICKNESSES = (6, 8, 10, 12, 15, 20)  # machining-parts' stock plate thicknesses (typical)
CLAMP_MARGIN = 5 * mm  # the bar's margin at each end, for the vice (machining-parts' clamping margin, typical)
IT7_3MM = 0.012 * mm  # ISO 286-1: the H7 band at 3mm (over 3 to 6mm: 12um; typical: ISO 286-1 tables)
CAMERA_HOLE_AT = 25 * mm  # the camera's anti-twist locating hole from its tripod socket (assumed)
CAMERA_KG = 2.0  # camera and lens (assumed)
TWIST_ARM = 100 * mm  # the lens's centre of gravity from the screw's axis, the twist's lever (assumed)
BODY_BEARING = 100.0  # N/mm2, what a camera's alloy body takes on a small locating hole's wall (assumed, typical)


def broken(points, names, c):
    """The closed outline through points (counter-clockwise), every corner
    broken with a chamfer c along each of its two edges: names[i] keys the
    edge from points[i] to points[i + 1]; the broken corners are corner1 ...
    and the last one's chamfer is the closing segment."""
    n = len(points)

    def toward(p, q, d):  # the point d from p on the way to q
        du, dv = (q[0] - p[0]) / mm, (q[1] - p[1]) / mm  # plain numbers, in mm
        length = math.hypot(du, dv)
        return (p[0] + d * (du / length), p[1] + d * (dv / length))

    path = Sketch.path(start=toward(points[0], points[1], c))
    for i in range(1, n + 1):
        here, before, after = points[i % n], points[i - 1], points[(i + 1) % n]
        path = path.line_to(toward(here, before, c), key=names[i - 1])  # along the edge into this corner
        if i < n:
            path = path.line_to(toward(here, after, c), key=f"corner{i}")  # the chamfer across the corner
    return path.close()


class Plate(Part):
    """The dovetail plate: its top face against the camera, its underside
    (the narrow face, 30mm) down into the clamp. The profile is in x (across)
    and z (up), extruded along y, the plate's length."""

    length: Length = 90 * mm  # the camera's base (given)
    width: Length = ARCA_WIDTH  # the clamp's width
    thickness: Length = 10 * mm  # stock flat bar: not machined
    bevel: Length = 4 * mm  # the bevel's rise: the jaws' grip (typical)
    bevel_angle: Angle = ARCA_ANGLE  # from the underside
    cbore_d: Length = 11 * mm  # counterbore for the 1/4 socket-cap head: DIN 974-1's M6 size (typical)
    cbore_extra: Length = 0.4 * mm  # deeper than the head
    pin_d: Length = 3 * mm  # the dowel pin
    pin_at: Length = CAMERA_HOLE_AT  # from the screw along the length: the camera's locating hole (assumed)
    stock_length: Length = 100 * mm
    stock_width: Length = 40 * mm
    stock_thickness: Length = 10 * mm
    edge: Length = 0.5 * mm
    bolt: Bolt = UNC_1_4

    @property
    def run(self):
        """The bevel's run: its rise over the tangent of its angle."""
        return self.bevel / math.tan(math.radians(self.bevel_angle / deg))

    @property
    def head_depth(self):
        return self.bolt.head_h + self.cbore_extra

    def build(self):
        w, b, t = self.width / 2, self.bevel, self.thickness
        # (the end datum faces +y, so its u runs along -x: the profile's u > 0 side is the plate's -x side)
        # the dovetail: the plate narrows by the bevel's run on each side toward the underside (z = 0), cut with a
        # chamfer cutter from below; every longitudinal edge is broken in the profile itself
        outline = broken([(-(w - self.run), 0 * mm), (w - self.run, 0 * mm), (w, b), (w, t), (-w, t), (-w, b)],
                         ["bottom", "bevel_minus_x", "flank_minus_x", "top", "flank_plus_x", "bevel_plus_x"], self.edge)
        self.end_datum = Datum.frame(at=(0 * mm, -self.length / 2, 0 * mm), normal="+y")
        self.plate = Extrude(outline.on(self.end_datum), self.length)
        under, top = self.plate.side["bottom"], self.plate.side["top"]
        self.fixings(under, top)
        # the ends' edges (the vertical corners too)
        self.end_edges = Chamfer(self.edge, edges_of=self.plate.start)
        self.far_edges = Chamfer(self.edge, edges_of=self.plate.end)
        self.port("camera", top, load="down")  # the camera rests on the top face
        # the clamp's jaws press on the two bevels, square into them
        self.port("clamp_plus_x", self.plate.side["bevel_plus_x"], load=(-1, 0, 1))
        self.port("clamp_minus_x", self.plate.side["bevel_minus_x"], load=(1, 0, 1))

    def fixings(self, under, top):
        """The screw's counterbored hole at the plate's centre, and the anti-twist pin's hole."""
        self.counterbore = Holes(self.cbore_d, self.head_depth, at=[(0 * mm, 0 * mm)]).through(under)
        self.screw_hole = Holes(clearance(self.bolt), at=[(0 * mm, 0 * mm)]).through(under)
        self.pin_hole = Holes(fit(self.pin_d, "close"), at=[(0 * mm, self.pin_at)]).through(under)  # a dowel hole, H7
        # the mouths of the holes
        self.counterbore_mouth = Chamfer(self.edge, edges_between=(under, self.counterbore.wall))
        self.screw_mouth = Chamfer(self.edge, edges_between=(top, self.screw_hole.wall))
        self.pin_mouth_under = Chamfer(self.edge, edges_between=(under, self.pin_hole.wall))
        self.pin_mouth_top = Chamfer(self.edge, edges_between=(top, self.pin_hole.wall))
        self.port("screw", self.screw_hole, hardware=self.bolt)  # 1/4-20 UNC, into the camera's socket
        self.port("pin_wall", self.pin_hole.wall)  # the dowel hole's wall, for the pin's fit

    def checks(self):
        yield min_wall(0.8 * mm)  # metal: 0.8mm or more (typical)
        yield from self.dovetail_checks()
        yield from self.machining_checks()
        yield from self.screw_checks()
        yield from self.pin_checks()

    def dovetail_checks(self):
        yield check("the plate is the Arca-Swiss clamp's 38mm wide across the bevels (typical, makers' drawings)",
                    self.width == ARCA_WIDTH)
        yield check("the bevels are the clamp jaws' 45deg (typical, makers' drawings)",
                    abs(self.bevel_angle / deg - ARCA_ANGLE / deg) < 0.01)
        yield check("the bevel is the typical 4mm high (3.7 to 4.3mm, the plate's own choice, not a published size), "
                    "with 3mm or more of flat flank above it", 3.7 * mm <= self.bevel <= 4.3 * mm
                    and self.thickness - self.bevel >= 3 * mm)

    def machining_checks(self):
        yield check("the part is cut from 100 x 40 x 10mm bar: 5mm vice margins at each end (typical), width and "
                    "thickness within the bar", self.length <= self.stock_length - 2 * CLAMP_MARGIN
                    and self.width <= self.stock_width and self.thickness <= self.stock_thickness)
        yield check("the thickness is a stock flat-bar size, so it is not machined (6, 8, 10, 12, 15 or 20mm, typical)",
                    any(self.thickness == t * mm for t in STOCK_THICKNESSES))
        flat = self.width - 2 * self.run  # the underside's width between the bevels
        yield check("the counterbore sits on the underside's flat with 3mm or more of it each side (typical)",
                    (flat - self.cbore_d) / 2 >= 3 * mm)

    def screw_checks(self):
        yield check("the 1/4 screw's head goes in its counterbore (DIN 974-1's M6 11mm for a 9.5mm head, typical)",
                    self.cbore_d > self.bolt.head_d and self.cbore_d <= 11 * mm)
        yield check("3mm or more of plate stays under the screw head (typical)",
                    self.thickness - self.head_depth >= 3 * mm)
        yield check("the counterbore is at most 4 times its width deep (typical)",
                    self.head_depth <= 4 * self.cbore_d)
        yield check("the screw hole is at most 4 times its diameter long (typical)",
                    self.thickness - self.head_depth <= 4 * clearance(self.bolt))
        yield check("the screw hole clears the 1/4 screw: ISO 273 medium 6.6mm, a standard drill (typical)",
                    clearance(self.bolt) >= self.bolt.d and abs(clearance(self.bolt) / mm - 6.6) < 0.01)

    def pin_checks(self):
        hole = fit(self.pin_d, "close")
        yield check("the dowel hole is H7: 0 to +12um over the pin's 3mm (ISO 286-1, 3 to 6mm), the plate's one fit",
                    0 * mm <= hole - self.pin_d <= IT7_3MM)
        yield check("the dowel hole is at most 4 times its diameter deep (typical)",
                    self.thickness <= 4 * self.pin_d)
        web = self.pin_at - self.cbore_d / 2 - hole / 2
        yield check("3mm or more of plate between the pin's hole and the counterbore, and to the plate's end "
                    "(typical)", web >= 3 * mm and self.length / 2 - self.pin_at - hole / 2 >= 3 * mm)
        yield check("the pin is where the camera's locating hole is: 25mm from the socket (assumed; the user's "
                    "camera sets it)", self.pin_at == CAMERA_HOLE_AT)


class Pin(Part):
    """The anti-twist dowel pin, ISO 2338 3m6 x 12: bought in."""

    process = "none"
    material = "steel"
    diameter: Length = 3 * mm
    length: Length = 12 * mm

    def build(self):
        self.pin = Cylinder(self.diameter / 2, self.length)
        self.port("side", self.pin.side)  # where the plate's hole wall holds it, and the camera's hole turns it
        self.port("tip", self.pin.top)  # the end that stands in the camera's locating hole


class ArcaPlate(Assembly):
    def build(self):
        self.plate = Plate()
        self.pin = Pin(diameter=self.plate.pin_d).at(0 * mm, self.plate.pin_at, 0 * mm)  # in its hole from below

    def checks(self):
        yield no_interference(self.plate, self.pin)
        yield gap(self.plate.pin_wall, self.pin.side, at_least=0 * mm, at_most=IT7_3MM,
                  name="the pin sits in its H7 hole: 0 to 12um between them (ISO 286-1, m6 pin: a light press fit)")
        yield gap(self.pin.tip, self.plate.camera, at_least=1.5 * mm, at_most=3 * mm,
                  name="the pin stands 1.5 to 3mm above the top face, in the camera's locating hole (typical)")
        # the pin's force on the camera's hole wall: the twist's force over the pin's protrusion
        protrusion = self.pin.length - self.plate.thickness
        force = CAMERA_KG * 9.81 * (TWIST_ARM / mm) / (self.plate.pin_at / mm)  # N
        yield check("the camera's hole wall bears 100N/mm2 or less on the pin's protruding length (assumed twist: "
                    "2kg at 100mm)", force / ((self.pin.diameter / mm) * (protrusion / mm)) <= BODY_BEARING)


__main_part__ = ArcaPlate
