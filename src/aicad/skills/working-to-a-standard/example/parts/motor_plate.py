"""A printed plate that holds a NEMA 17 stepper motor on a frame, with slots
to tension the belt its pulley drives.

Intake:
- purpose: stand a NEMA 17 stepper on a frame rail, its shaft down through
  the plate to a belt pulley below, and let it slide to tension the belt
  (given);
- what it carries: the motor, about 0.35kg, standing on the plate (given);
- plain or fancy: plain, one printed part (given);
- constraints: PETG on a 0.4mm printer; two M4 screws into the rail; about
  8mm of belt travel (given). The motor is a standard size: every size it
  sets comes from the standard, below.

The standard (working-to-a-standard): NEMA ICS 16, frame size 17, the
mounting face of a hybrid stepper motor. Each value is a named constant with
its source; the motor's own datasheet is checked against them before
printing (makers keep to these mounting sizes, typical):
- faceplate: 42.3mm square, at most;
- mounting holes: on a 31.0mm square, centred on the shaft; the standard
  gives #4-40 UNC screws, and this motor, like most metric hobby motors,
  takes M3 (given);
- pilot (register) boss: 22.0mm across, 2.0mm proud of the face;
- shaft: 5.0mm.
The plate takes each from those constants and adds only the printer's
allowance, on the side that makes it fit: the pilot's hole 0.3mm larger
(fit(..., "clearance")), the screws' holes from clearance(M3).

Options considered:
1. a flat plate printed flat, slotted for the belt (chosen): every hole is
   upright in the print, so none needs a pointed top;
2. an L bracket holding the motor on its side: the standard sizes are the
   same, but its motor face stands upright, so the 22.3mm pilot hole would
   need a pointed top that the boss does not fit."""
from aicad import (M3, M4, Bolt, Chamfer, Extrude, Holes, Length, Part, Sketch, check, clearance, fit, gap, min_wall,
                   mm)

# NEMA ICS 16, frame size 17 (the motor's datasheet repeats these: check yours)
NEMA17_FACE = 42.3 * mm  # the faceplate, square, at most
NEMA17_BOLTS = 31.0 * mm  # the screws' square, centre to centre
NEMA17_BOLT = M3  # a metric motor's (the standard's own is #4-40 UNC)
NEMA17_PILOT = 22.0 * mm  # the pilot boss, across
NEMA17_PILOT_H = 2.0 * mm  # how far it stands proud of the face
NEMA17_SHAFT = 5.0 * mm


class MotorPlate(Part):
    along: Length = 50 * mm  # x: the way it slides to tension the belt
    across: Length = 76 * mm  # y
    t: Length = 5 * mm  # thicker than the pilot boss is tall
    travel: Length = 8 * mm  # the belt's tensioning travel
    slots_at: Length = 30 * mm  # the M4 slots, either side of the motor along y
    rail_bolt: Bolt = M4

    def build(self):
        self.plate = Extrude(Sketch.rect(self.along, self.across), self.t)
        self.pilot = Holes(fit(NEMA17_PILOT, "clearance")).through(self.plate.end)  # the boss drops in
        h = NEMA17_BOLTS / 2
        self.motor_holes = Holes(clearance(NEMA17_BOLT), at=[(x, y) for x in (-h, h) for y in (-h, h)]).through(
            self.plate.end)
        # two slots along x, the travel long beyond the screw's hole, outside the motor's faceplate
        slot = Sketch.slot(length=clearance(self.rail_bolt) + self.travel, width=clearance(self.rail_bolt))
        self.slots = Extrude(slot.on(self.plate.end).at_each([(0 * mm, -self.slots_at), (0 * mm, self.slots_at)]),
                             self.t, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.start)  # against the first layer's flare
        self.port("motor_face", self.plate.end, load="down")  # the motor stands on the plate
        self.port("motor", self.motor_holes, hardware=NEMA17_BOLT)
        self.port("rail", self.slots.side, hardware=self.rail_bolt)

    def checks(self):
        yield min_wall()
        pilot_hole = fit(NEMA17_PILOT, "clearance")
        yield check("the pilot hole clears NEMA 17's 22.0mm boss by 0.2 to 0.5mm (typical printed clearance)",
                    0.2 * mm <= pilot_hole - NEMA17_PILOT <= 0.5 * mm)
        yield check("the plate is thicker than the 2.0mm pilot boss is tall", self.t > NEMA17_PILOT_H)
        yield check("the plate carries the whole 42.3mm faceplate",
                    self.along >= NEMA17_FACE and self.across >= NEMA17_FACE)
        yield check("the rail screws' heads clear the faceplate (the slots outside it)",
                    self.slots_at - self.rail_bolt.head_d / 2 > NEMA17_FACE / 2)
        # measured: in each slot the screw moves from one round end to the other, the ends' nearest points
        # (where they meet the flats) as far apart as it travels
        yield gap(self.slots.side["-u"], self.slots.side["+u"], at_least=8 * mm,
                  name="the slots give the belt its 8mm of travel (given), measured end to end")


__main_part__ = MotorPlate
