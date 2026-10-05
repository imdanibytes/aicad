"""A cover plate for an ordinary single US toggle light switch, printed in PETG,
screwed to the switch's yoke with the two screws from the old plate.

Intake (each marked given, from the user, or assumed, by the designer):
- purpose: cover the switch's box and yoke, leaving the toggle through a slot,
  in a house in the US (given);
- what it holds or carries: nothing but itself; the only load is the two
  screws clamping it to the wall, and a thumb pushing the toggle (assumed);
- plain or fancy: plain, like a stock plate: a flat rounded rectangle (assumed);
- switch: the standard single-gang toggle switch (given: "the standard toggle
  kind"), so the NEMA-style single-gang plate sizes: plate 2.75 x 4.5in
  (69.85 x 114.3mm), screws 3.281in (83.34mm) apart, toggle slot 0.406 x
  0.936in (assumed: the usual dimensions, from memory, not from a catalog);
- fixings: the old plate's two screws, 6-32 machine screws with a flat or
  oval head, about 6.5mm across the head (given: "the two screws from the old
  plate"; the 6-32 size and the head are assumed);
- process, material, colour: FDM, PETG (given), white (given: a filament
  colour, not modelled);
- sits flat against the wall, does not crack when tightened (given). Assumed
  meaning: the back is one flat face, and the screws pull on a countersink
  in a plate thicker than a bought plastic plate, so the clamp is spread over
  a cone and not a hole's edge.

Standard (working-to-a-standard, read by name): the US single-gang toggle wall
plate, whose sizes the NEMA wiring-device dimension sheets (NEMA WD 6) are
generally quoted for. No document is in aicad's reach: every number below is
typical, from memory of the commonly published figures, not taken from the
standard, and marked so on its line. A test fit on the user's switch is due.

Options considered:
1. a flat 3.5mm plate with the two holes countersunk to the screw head
   (chosen): the head sits flush, its clamp load goes into the cone, the
   plate prints back face down, flat on the bed, every layer a full plate;
2. the same plate with flat-bottomed counterbores, for a pan head: a ledge
   with a sharp inside corner at the hole, where a clamped printed plate
   splits, and a thinner web under the head; countersink spreads it better;
3. a plate with a raised rim, or a plate on stand-offs: a plate that does not
   sit flat; the user asked for flat against the wall.
Chosen: 1. Option 2 is modelled (options/switch_plate_counterbore.py) and
`aicad compare parts/switch_plate.py --option "counterbore
options/switch_plate_counterbore.py"` gives: both 69.85 x 114.3 x 3.5mm, 33.996g
against 33.896g, one part, 6/6 checks each, one allowed lint each; the only
difference is the hole feature (Chamfer against a second Holes). Mass and size
do not separate them; the section does: the 2.2mm-deep counterbore leaves
1.3mm of floor under the screw head (3.5 - 2.2), against 2.25mm of straight
wall under the cone, and its flat ledge has a sharp inside corner at the
head's rim. That decides it for a plate that must not crack.

Print: back face (z = 0) on the bed. It is the large flat face, it is the face
that must be flat against the wall, no feature reaches below it, the layers lie
in the plate's plane (the screws clamp across the layers, in compression, the
way a layered part is strongest) and nothing overhangs: the countersinks
narrow downward, the slot and the holes have vertical walls. A 0.4mm chamfer
round the back face's edges stops the first layer's flare (elephant's foot)
from holding the plate off the wall at its edge. Front edge filleted 1mm,
which is a top edge in the print.

Bill of materials:
- 2 x 6-32 screws, 1/2in long, flat or oval head, from the old plate (reused).

Departures from a skill's convention: none that matter. designing-for-fdm asks
for 2mm of wall where a screw load goes through; the plate is 3.5mm and the
cone leaves 2.25mm of straight hole wall."""
from aicad import (Bolt, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance, inch,
                   min_wall, mm)

# a 6-32 machine screw: 0.138in (3.5mm); a wall plate's flat or oval head about 6.5mm (assumed)
SCREW_632 = Bolt(name="6-32", d=3.5 * mm, head_d=6.5 * mm, head_h=2 * mm, nut_af=8 * mm, nut_h=2.4 * mm,
                 clearances={"close": 3.7 * mm, "normal": 3.9 * mm, "loose": 4.2 * mm})


def rounded(width, depth, r):
    """A width x depth rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, depth / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    width: Length = 2.75 * inch  # typical, single-gang plate (NEMA WD 6, from memory): the standard single-gang plate, across (x)
    height: Length = 4.5 * inch  # typical, single-gang plate, up the wall (y)
    t: Length = 3.5 * mm  # thicker than a bought plastic plate (about 2mm): printed, and it must not crack
    corner: Length = 4 * mm  # the outline's corner radius
    edge: Length = 1 * mm  # the front edge's fillet
    screw_pitch: Length = 3.281 * inch  # typical, 83.34mm: the yoke's two screw holes, centre to centre, up y
    slot_w: Length = 0.406 * inch  # typical, the toggle's slot, across (x)
    slot_h: Length = 0.936 * inch  # typical, and up (y)
    slot_play: Length = 0.3 * mm  # a printed hole comes out undersize: the slot grows by the project's allowance
    slot_corner: Length = 1 * mm  # the slot's corner radius (inside corners 1mm or more, typical)
    sink: Length = 1.25 * mm  # the countersink: a 45deg cone this much wide all round the hole
    bed_chamfer: Length = 0.4 * mm
    screw: Bolt = SCREW_632

    def build(self):
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.t)
        self.front_edge = Fillet(self.edge, edges_of=self.body.end)
        # the slot's corners rounded: a square inside corner in a clamped plate is where it starts to crack
        self.toggle = Extrude(rounded(self.slot_w + self.slot_play, self.slot_h + self.slot_play, self.slot_corner)
                              .on(self.body.end), self.t, cut=True)
        half = self.screw_pitch / 2
        self.screws = Holes(clearance(self.screw), at=[(0 * mm, half), (0 * mm, -half)]).through(self.body.end)
        self.countersink = Chamfer(self.sink, edges_between=(self.body.end, self.screws.wall))
        self.bed_edge = Chamfer(self.bed_chamfer, edges_of=self.body.start)
        # the wall pushes back on the plate's back face; the screws are the pattern that holds it
        self.port("wall", self.body.start, load="up")
        self.port("fixings", self.screws, hardware=self.screw)
        self.allow("load-across-layers", on=self.wall,
                   reason="a misfire: the wall pushes on the whole flat back (compression across the layers, "
                          "supported everywhere), the screws clamp it; nothing bends the plate or pulls its layers "
                          "apart, and printing it on its edge would not sit flat")

    def checks(self):
        yield min_wall()
        yield check("the sink's face takes the screw head (6-32, 6.5mm assumed)",
                    clearance(self.screw) + 2 * self.sink >= self.screw.head_d)
        yield check("the cone leaves 2mm of straight hole wall where the screw's load goes through (typical)",
                    self.t - self.sink >= 2 * mm)
        web = self.screw_pitch / 2 - (self.slot_h + self.slot_play) / 2 - clearance(self.screw) / 2 - self.sink
        yield check("the web between the slot and each countersink is at least 2mm, so a tightened screw does not "
                    "split it (typical; 26mm as drawn, this guards a changed screw pitch)", web >= 2 * mm)
        yield check("the screws sit inside the plate, 6mm or more from the outline",
                    self.height / 2 - self.screw_pitch / 2 - clearance(self.screw) / 2 - self.sink >= 6 * mm)
        yield check("the slot passes the toggle with the 0.406 x 0.936in standard opening (assumed)",
                    self.slot_w >= 0.406 * inch - 0.001 * mm and self.slot_h >= 0.936 * inch - 0.001 * mm)


__main_part__ = SwitchPlate
