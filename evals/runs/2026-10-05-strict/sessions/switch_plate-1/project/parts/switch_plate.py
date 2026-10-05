"""A cover plate for one US single-gang toggle switch, 3D printed.

Intake:
- purpose: cover the box and the switch's mounting strap round one ordinary
  toggle light switch in a US house, flat against the wall (given);
- what it carries: nothing but its own weight; the load that matters is the
  two screws pulling it onto the wall, and the wall pushing back on its whole
  back face (assumed: tightened by hand with a screwdriver, a few N.m at most);
- plain or fancy: plain, one flat plate, rounded corners (assumed);
- constraints: fixed to the switch strap by the two screws from the old plate,
  which are 6-32 machine screws, 3.281in (83.3mm) apart, one above and one
  below the switch (given: "the two screws from the old plate"; the 6-32 and
  the spacing are the NEMA WD 6 / US plate convention, assumed); a toggle
  opening 0.406 x 0.920in (10.3 x 23.4mm) (assumed: the standard toggle
  size); the standard plate size, 2.75 x 4.5in (69.9 x 114.3mm) (assumed: the
  usual "standard" gang plate, not mid-size or jumbo); fdm in PETG (given: the
  brief names fdm and PETG), white (given; a filament colour, not modelled);
  it must sit flat and not crack when tightened (given).

Bill of materials:
- 1 x this plate, PETG, white;
- 2 x 6-32 plate screws, re-used from the old plate (a pan or round head about
  6.4mm across, assumed), not part of the print.

Options considered:
1. a flat plate with the screw heads in flat-bottomed counterbores (chosen):
   the head bears square on a flat floor, so tightening presses the plate
   straight onto the wall and puts no splitting wedge into the hole;
2. a flat plate with the heads in 90deg countersinks (modelled in
   options/switch_plate_csk.py, kept out of parts/ since it is only compared):
   a cone wedges a screw head into the hole and splits brittle plastic round
   it, the cracking the user wants to avoid, and a plate screw's pan or round
   head does not seat in a cone anyway (it would stand about 1.15mm proud, on
   its rim);
3. a thin 1.2mm plate with a rim (a skirt) round it: a skirt would not sit
   flat on a wall that is not flat, and a thin plate cracks under the screws.

Chosen: 1. `aicad compare parts/switch_plate.py options/switch_plate_csk.py`:
both are 69.85 x 114.3 x 4mm, 38.73g (counterbore) against 38.92g
(countersink), one part, no lints (one allowed, below); the difference is in
the features only (the counterbore has the seat Holes and a floor Fillet, the
countersink a Chamfer on the hole). So mass and size do not
decide it: the load path does. Under a counterbore the screw's load goes
through 2.0mm of plastic straight down onto a flat floor (the 2mm of a wall a
screw load goes through, designing-for-fdm); under a countersink it goes
through the cone's wedge into the hole's rim.

The design for FDM, rule by rule (designing-for-fdm):
- orientation: the back face, the one on the wall, lies on the bed: the
  largest flat face is down, the plate prints with no support, and the
  screws' clamping load (z) is across the layers but square into a thick
  solid floor in compression (the layers carry it as a stack, not a bend);
  the plate does not bend, so no print on its side;
- the toggle opening and screw holes are vertical walls through the plate:
  no round top, no bridge, no overhang; the counterbores open upward, so
  they need no support either;
- 4mm plate, a 2mm floor under each counterbore, 4mm of plate round the
  toggle opening: all walls above min_wall, none thin;
- the toggle opening's four inside corners (1mm), the counterbores' floor
  corners (1mm) and the plate's four outside corners (5mm) are rounded;
- a 0.5mm chamfer round the bed face's edge against the first layer's flare:
  the back face stays flat where it meets the wall.
"""
from aicad import (Angle, Bolt, Chamfer, Extrude, Fillet, Holes, Length, Part, Sketch, check, clearance,
                   inch, min_wall, mm)

# 6-32 machine screw (ASME B18.6.3 / US plate screws): 0.138in major diameter;
# a plate screw's head is a pan or round head about 0.25in across. aicad's catalog has only ISO sizes,
# so the screw is declared here (aicad catalog bolt shows the constructor).
SCREW_6_32 = Bolt(name="6-32", d=3.5 * mm, head_d=6.4 * mm, head_h=2.4 * mm, nut_af=8 * mm, nut_h=2.4 * mm,
                  clearances={"close": 3.5 * mm, "normal": 3.6 * mm, "loose": 3.8 * mm})


def rounded(width, height, r):
    """A width x height rectangle about the origin, its corners rounded to r."""
    u, v = width / 2, height / 2
    return (Sketch.path(start=(-u, -v)).line_to((u, -v)).fillet(r).line_to((u, v)).fillet(r)
            .line_to((-u, v)).fillet(r).close(fillet=r))


class SwitchPlate(Part):
    width: Length = 2.75 * inch  # across the plate, along x (NEMA WD 6 standard size)
    height: Length = 4.5 * inch  # up the wall, along y
    thickness: Length = 4 * mm  # the plate (assumed: stiff printed plastic)
    corner: Length = 5 * mm  # the outside corners' radius (assumed, plain)
    toggle_w: Length = 0.406 * inch  # the toggle opening across (standard)
    toggle_h: Length = 0.920 * inch  # and up the wall (standard)
    toggle_corner: Length = 1 * mm  # its inside corners' radius (typical: 1mm or more)
    screw_pitch: Length = 3.281 * inch  # between the two screw holes, up the wall (US convention)
    screw: Bolt = SCREW_6_32
    head_gap: Length = 1.1 * mm  # clearance round the head in its counterbore, per side (room for the floor's fillet)
    seat_fillet: Length = 1 * mm  # the counterbore floor's inside corner (typical: 1mm or more)
    recess: Length = 2 * mm  # the counterbores' depth: the 2.4mm head stands 0.4mm proud
    edge: Length = 0.5 * mm  # the bed face's chamfer, against elephant's foot (0.4 to 0.5mm)
    edge_top: Length = 1 * mm  # the front's edge fillet (an up-facing edge takes any fillet)

    def build(self):
        self.body = Extrude(rounded(self.width, self.height, self.corner), self.thickness)
        self.bed_edge = Chamfer(self.edge, edges_of=self.body.start)  # the wall face's rim, on the bed
        self.front_edge = Fillet(self.edge_top, edges_of=self.body.end)
        # the toggle opening: a rounded rectangle through the plate, centred
        self.toggle = Extrude(rounded(self.toggle_w, self.toggle_h, self.toggle_corner).on(self.body.end),
                              self.thickness, cut=True)
        # the screws: one above and one below, on the centre line; the counterbore is the head's seat, the
        # clearance hole the shank's, sized from the screw (clearance() adds the printer's allowance)
        spots = [(0 * mm, self.screw_pitch / 2), (0 * mm, -self.screw_pitch / 2)]
        self.seats = Holes(self.screw.head_d + 2 * self.head_gap, depth=self.recess, at=spots).through(self.body.end)
        self.seat_corner = Fillet(self.seat_fillet, edges_between=(self.seats.bottom, self.seats.wall))
        self.screws = Holes(clearance(self.screw), at=spots).through(self.body.end)
        # the screw heads press on the seats' floors: down (-z), into the face, toward the bed; the wall's
        # equal push on the back face is the other end of the same clamped stack (the bed face, no load stated)
        self.port("seat", self.seats.bottom, load="down")
        self.port("fixings", self.screws, hardware=self.screw)
        self.allow("port-obstructed", on=self.seat, reason="the 1mm fillet in the counterbore's floor corner is the plate's own "
                   "material on the outer half of the seat's outline; the head (3.2mm radius) lies on the flat inside it, "
                   "clear of the fillet (check: head clears the fillet), and no part is joined here to cut through it")

    def checks(self):
        yield min_wall()
        seat = self.screw.head_d + 2 * self.head_gap  # a counterbore's diameter
        yield check("2mm of plastic under each screw head, where the screw load goes through (designing-for-fdm, typical)",
                    self.thickness - self.recess >= 2 * mm)
        yield check("the head lies on the flat floor, clear of the floor's corner fillet (the counterbore's clearance a side "
                    "is the fillet's radius or more)", (seat - self.screw.head_d) / 2 >= self.seat_fillet)
        yield check("the counterbore's floor corner is filleted 1mm or more (typical)", self.seat_fillet >= 1 * mm)
        yield check("the head stands no more than 0.5mm proud of the face", self.screw.head_h - self.recess <= 0.5 * mm)
        yield check("a screw hole, 0.2mm small as printed, still passes the 6-32's 3.5mm shank (typical printed-hole rule)",
                    clearance(self.screw) - 0.2 * mm >= self.screw.d)
        yield check("the screws are 3.281in apart (US plate convention)", abs(self.screw_pitch - 3.281 * inch) < 0.1 * mm)
        yield check("the toggle opening is the standard 0.406 x 0.920in or larger",
                    self.toggle_w >= 0.406 * inch - 0.01 * mm and self.toggle_h >= 0.920 * inch - 0.01 * mm)
        yield check("the plate is the standard 2.75 x 4.5in", abs(self.width - 2.75 * inch) < 0.5 * mm
                    and abs(self.height - 4.5 * inch) < 0.5 * mm)


__main_part__ = SwitchPlate
