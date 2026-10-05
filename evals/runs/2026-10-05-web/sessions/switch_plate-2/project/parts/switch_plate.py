"""A cover plate for a US single-gang toggle light switch, printed in white PETG.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover an ordinary single toggle light switch in a US house, flat
  against the wall (given);
- what it carries: nothing but its own weight; the only load is the two plate
  screws clamping it to the switch (assumed: a household cover plate);
- plain or fancy: plain, a flat rectangular plate, the standard 4-1/2 x 2-3/4in
  single-gang "standard size" (assumed: what the user's old plate is);
- constraints: "the standard toggle kind" switch (given); screwed on with the two
  screws from the old plate (given): two 6-32 x 1/2in oval-head plate screws, at
  the 2-3/8in "device mount" spacing a toggle plate has (assumed, from the NEMA
  WD 6 opening and the makers' guides); sits flat against the wall (given); must
  not crack when the screws are tightened (given); white (given: the filament
  colour, not modelled); FDM on a 0.4mm printer, PETG (given by the task:
  PETG is tougher than PLA, so it takes a hard-tightened screw);
- sizes (assumed unless the user gave them; every number has its page):
  plate 2.75 x 4.5in, 5/32in (4mm) deep at most (kyleswitchplates.com), the
  toggle opening 13/32 x 15/16in (kyleswitchplates.com; NEMA WD 6 holds the
  switch's own opening to 0.401 x 0.925in, archtoolbox.com), screws 2-3/8in
  apart, centred (kyleswitchplates.com, wallplate.store), 6-32 screw 0.138in,
  clearance hole 0.154in close fit (mechanicalc.com).

Bill of materials (bought in, named not modelled):
- 2 x 6-32 x 1/2in oval-head plate screws (the old plate's), into the switch's
  tapped strap holes;
- the switch itself and its box are context and not modelled.

Options considered:
1. a flat 4mm plate with a countersunk seat for each oval head (chosen): the
   head sits in a cone on its rim as in a commercial plate, the clamp load
   spreads over the cone's whole surface and a screw tightened hard pulls the
   plate straight onto the wall. A flat plate prints back down, flat, with
   nothing overhanging.
2. the same plate with a counterbored seat, a flat-bottomed pocket 2.3mm deep for
   each head (options/switch_plate_cbore.py, outside parts/ since it fails a
   check). `aicad compare parts/switch_plate.py --option "counterbored
   options/switch_plate_cbore.py"` gives: both 69.85 x 114.3 x 4mm, 38.92g
   against 38.82g, same lints (none); only the counterbore fails a check, the
   full-diameter wall under the head: 1.7mm against the countersink's 2.28mm
   (2mm where a screw's load goes). It also bears the head on a flat shoulder
   with a sharp inside corner, which is where a printed plate cracks.
3. a thinner 2mm plate with ribs behind it, as a moulded plate has: it would
   not sit on the wall flat over the ribs' height, would hide the switch's
   neck, and the thin skin around the screw holes is what cracks first.
Chosen: 1.

How it prints (designing-for-fdm): the back, the face that lies on the wall, on
the bed, so the large flat face is down (70 x 114mm, nothing reaches below it);
the countersinks open upward, so they print as cones needing no support; the
screw's clamp load is along the layers' stacking (compression through the
layers, the strong direction), not a bend across them; every wall 4mm; the
outline and the toggle opening's back edge have a 0.4mm chamfer against the
first layer's flare (the plate still touches the wall over its whole flat back,
7529mm2); the two screw holes keep a square back edge: the hole has 0.25mm a
side over the thread, which takes the flare, and the back stays a clean ring
for the wall to meet.

Why it will not crack: a 4mm plate with a 2.28mm full-diameter land under each
cone (above 2mm, where a screw's load goes through), a seat cone instead of a
flat shoulder, 1mm fillets in the toggle opening's corners, a hole with
clearance round the screw so it does not jam on the thread, and 14.7mm of
plastic between a seat's rim and the opening.

Departures from a skill's convention, and why: designing-for-fdm asks for a
bed chamfer of 0.4 to 0.5mm on the bed face, and the plate's rim keeps it; the
two screws are not a "load across a face" so mounting-and-bracing does not
apply."""
import math

from aicad import Bolt, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, deg, inch, min_wall, mm

# the 6-32 plate screw: 0.138in nominal, 0.154in close-fit clearance and 0.170in normal (mechanicalc.com
# fastener size tables), oval head about 0.262in across (ASME B18.6.3, assumed), 5/16in nut, 0.102in thick
SCREW_6_32 = Bolt(name="6-32", d=0.138 * inch, head_d=0.262 * inch, head_h=2.3 * mm, nut_af=0.3125 * inch,
                  nut_h=0.102 * inch,
                  clearances={"close": 0.154 * inch, "normal": 0.170 * inch, "loose": 0.19 * inch})

PLATE_W = 2.75 * inch  # single-gang plate width (kyleswitchplates.com, wallplate.store; NEMA WD 6)
PLATE_H = 4.5 * inch  # standard size height (kyleswitchplates.com; archtoolbox.com says 4.490in)
PLATE_MAX_T = 5 / 32 * inch  # a plate's depth, 5/32in (kyleswitchplates.com): so the 1/2in screws still reach
SCREW_SPREAD = 2.375 * inch  # 2-3/8in device-mount spacing of a toggle plate (kyleswitchplates.com, wallplate.store)
SCREW_LENGTH = 0.5 * inch  # 6-32 x 1/2in plate screws (kyleswitchplates.com)
OPEN_W = 13 / 32 * inch  # the toggle opening, 13/32 x 15/16in (kyleswitchplates.com)
OPEN_H = 15 / 16 * inch
NEMA_OPEN_W = 0.401 * inch  # the opening NEMA WD 6 holds the switch to: 0.401 x 0.925in (archtoolbox.com)
NEMA_OPEN_H = 0.925 * inch


def rounded(width, height, r):
    """A width x height rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, height / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    width: Length = PLATE_W
    height: Length = PLATE_H
    t: Length = 4 * mm  # the plate's depth (assumed: a commercial plate's 5/32in = 3.97mm)
    corner: Length = 4 * mm  # the outline's corner radius (assumed, a commercial plate's about 0.15in)
    rim: Length = 1 * mm  # the front edge's round
    opening_corner: Length = 1 * mm  # the toggle opening's corners: a sharp one is where a crack starts
    spread: Length = SCREW_SPREAD
    screw: Bolt = SCREW_6_32
    head_clear: Length = 0.35 * mm  # the seat's top over the screw head's diameter
    bed_chamfer: Length = 0.4 * mm

    def build(self):
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.t)
        self.front_round = Fillet(self.rim, edges_of=self.body.end)
        # the toggle opening, centred; its long side up the plate (v)
        self.opening = Extrude(rounded(OPEN_W, OPEN_H, self.opening_corner).on(self.body.end), self.t, cut=True)
        # the wall face, on the bed: its outline and the toggle opening's edge get the elephant's-foot chamfer; the
        # screw holes, cut after it, do not (their edge keeps the 0.2mm a side the hole has over the screw)
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.body.start)
        # the two screws, on the plate's centre line, a close-fit clearance hole each
        self.screw_at = [(0 * mm, self.spread / 2), (0 * mm, -self.spread / 2)]
        self.screws = Holes(self.hole_d, at=self.screw_at).through(self.body.end)
        self.add_seats()
        # the screw heads press the plate down onto the wall through the front face their cones are cut in: that
        # force is the load (into the face, so "down"); the wall's reaction on the back is the same force, up. Stated
        # on the front, where the column from the face to the bed is in compression (a port on the back, "up", or on
        # the cones' own faces, reads as pulling the layers apart: load-across-layers misfires there)
        self.port("front", self.body.end, load="down")
        self.port("fixings", self.screws, hardware=self.screw)

    @property
    def seat_d(self):
        return self.screw.head_d + self.head_clear

    @property
    def hole_d(self):
        return clearance(self.screw, "close")

    @property
    def seat_depth(self):
        return (self.seat_d - self.hole_d) / 2 / math.tan(math.radians(41))

    def add_seats(self):  # option 2, the counterbored plate, overrides this and seat_depth in parts/switch_plate_cbore.py
        # an 82deg countersink (the oval head's angle), seat_d across at the front face, narrowing into the plate
        for i, p in enumerate(self.screw_at):
            self.add(f"seat_{i}", Extrude(Sketch.circle(self.seat_d / 2).on(self.body.end, offset=p),
                                          self.seat_depth, taper=41 * deg, cut=True))

    def checks(self):
        yield min_wall()
        yield check("the plate is no deeper than a commercial plate's 5/32in, so the old 1/2in screws still reach the "
                    "switch's strap (kyleswitchplates.com)", self.t <= PLATE_MAX_T + 0.05 * mm)
        yield check("the screw has 8mm or more of its 1/2in length below the plate, to catch the strap's thread (typical)",
                    SCREW_LENGTH - self.t >= 8 * mm)
        yield check("the seat takes the oval head with room (head 0.262in across, assumed from ASME B18.6.3)",
                    self.seat_d >= self.screw.head_d + 0.2 * mm)
        yield check("the hole clears the 6-32 thread (0.138in) by 0.2mm or more, so it does not bind in a printed hole",
                    self.hole_d >= self.screw.d + 0.2 * mm)
        yield check("the hole is too small for the head to pass through", self.hole_d < self.screw.head_d - 1 * mm)
        yield check("2mm or more of full-diameter hole wall under each seat, where the screw's load goes (typical)",
                    self.t - self.seat_depth >= 2 * mm)
        yield check("2mm or more of plastic between a seat's rim and the toggle opening (cracks start in a thin web)",
                    self.spread / 2 - self.seat_d / 2 - OPEN_H / 2 >= 2 * mm)
        yield check("2mm or more of plastic between a seat's rim and the plate's end (typical)",
                    self.height / 2 - self.spread / 2 - self.seat_d / 2 >= 2 * mm)
        yield check("the opening is the switch's NEMA WD 6 size, 0.401 x 0.925in, or up to 1mm more",
                    NEMA_OPEN_W <= OPEN_W <= NEMA_OPEN_W + 1 * mm and NEMA_OPEN_H <= OPEN_H <= NEMA_OPEN_H + 1 * mm)
        yield check("the opening's corners are rounded 1mm or more (typical)", self.opening_corner >= 1 * mm)
        yield check("the screws are 2-3/8in apart, the device-mount spacing (kyleswitchplates.com)",
                    abs(self.spread - SCREW_SPREAD) < 0.05 * mm)
