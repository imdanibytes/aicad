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
mounting face of a hybrid stepper motor, followed through aicad's spec card
(`aicad card nema_motor`, `nema_motor.face(17)`): each value comes from the
card with its source (the makers' drawings that follow the standard), and
the build checks the card's rules on the plate (`follows()`):
- flange: 42.3mm square, at most (`spec.flange`);
- the screws: on a 31.0mm square, centred on the pilot (`spec.pattern()`);
  the standard gives #4-40 UNC, and this motor, like most metric hobby
  motors, takes M3 (`spec.screw`, given);
- pilot boss: 22.0mm across, 2.0mm proud of the face (`spec.pilot`,
  `spec.pilot_h`);
- shaft: 5.0mm (`spec.shaft`).
The plate adds only the printer's allowance, on the side that makes it fit:
the pilot's hole the project's 0.3mm larger (`spec.pilot_hole()`, as
fit(..., "clearance")), the screws' holes from clearance(M3). The card's
conventions are answered here: the pilot's hole goes through the plate; no
screw head stands under the flange (the screws come up from below into the
motor's threads, 5mm plate plus at most 4.5mm: M3 x 8); the slots' screws sit
outside the flange.

Options considered:
1. a flat plate printed flat, slotted for the belt (chosen): every hole is
   upright in the print, so none needs a pointed top;
2. an L bracket holding the motor on its side: the standard sizes are the
   same, but its motor face stands upright, so the 22.3mm pilot hole would
   need a pointed top that the boss does not fit."""
from aicad import M4, Bolt, Chamfer, Extrude, Holes, Length, Part, SignedLength, Sketch, check, clearance, gap, min_wall, mm
from aicad.cards import nema_motor

MOTOR = nema_motor.face(17)  # NEMA ICS 16, frame size 17: the card's values, each with its source


class MotorPlate(Part):
    along: Length = 50 * mm  # x: the way it slides to tension the belt
    across: Length = 76 * mm  # y
    t: Length = 5 * mm  # thicker than the pilot boss is tall
    travel: Length = 8 * mm  # the belt's tensioning travel
    slots_at: SignedLength = 30 * mm  # the M4 slots, either side of the motor along y
    rail_bolt: Bolt = M4

    def build(self):
        self.plate = Extrude(Sketch.rect(self.along, self.across), self.t)
        self.pilot = Holes(MOTOR.pilot_hole()).through(self.plate.end)  # the boss drops in
        self.motor_holes = Holes(clearance(MOTOR.screw), at=MOTOR.pattern()).through(self.plate.end)
        # two slots along x, the travel long beyond the screw's hole, outside the motor's flange
        slot = Sketch.slot(length=clearance(self.rail_bolt) + self.travel, width=clearance(self.rail_bolt))
        self.slots = Extrude(slot.on(self.plate.end).at_each([(0 * mm, -self.slots_at), (0 * mm, self.slots_at)]),
                             self.t, cut=True)
        self.bed_edge = Chamfer(0.5 * mm, edges_of=self.plate.start)  # against the first layer's flare
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_holes)  # the build checks the pilot and the square
        self.port("motor_face", self.plate.end, load="down")  # the motor stands on the plate
        self.port("motor", self.motor_holes, hardware=MOTOR.screw)
        self.port("rail", self.slots.side, hardware=self.rail_bolt)

    def checks(self):
        yield min_wall()
        yield check("the plate is thicker than the 2.0mm pilot boss is tall", self.t > MOTOR.pilot_h)
        yield check("the plate carries the whole 42.3mm flange",
                    self.along >= MOTOR.flange and self.across >= MOTOR.flange)
        yield check("the rail screws' heads clear the flange (the slots outside it)",
                    self.slots_at - self.rail_bolt.head_d / 2 > MOTOR.flange / 2)
        # measured: in each slot the screw moves from one round end to the other, the ends' nearest points
        # (where they meet the flats) as far apart as it travels
        yield gap(self.slots.side["-u"], self.slots.side["+u"], at_least=8 * mm,
                  name="the slots give the belt its 8mm of travel (given), measured end to end")


__main_part__ = MotorPlate
