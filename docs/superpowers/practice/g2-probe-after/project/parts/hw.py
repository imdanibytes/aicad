"""Bought-in hardware, modelled for the checks (process none): a 608 bearing, a NEMA 17 stepper with a long 5mm
D-shaft, and the wheel train's 8mm D-cut shaft. Nothing here is printed.

Assumed (the card gives no motor length, shaft length or flat): NEMA 17 body 42.3mm square, 40mm long; the
shaft 5mm with a 4.5mm flat, 48.5mm beyond the pilot boss. A stock motor's shaft is 22-24mm; the worm's far
end is carried 48mm out, so this wants a long-shaft motor (or a coupled extension)."""
from aicad import BEARING_608, Angle, Bearing, Cylinder, Extrude, Holes, Length, Part, Sketch, deg, mm
from aicad.cards import nema_motor

MOTOR = nema_motor.face(17)  # NEMA ICS 16, frame size 17
MOTOR_D, MOTOR_FLAT = 5*mm, 4.5*mm  # the stepper's D-shaft: its diameter and the size across its flat
SHAFT_D, SHAFT_FLAT = 8*mm, 7.5*mm  # the wheel train's D-cut shaft (typical flat: check the drawing)
BODY = 42.3*mm  # the flange, square
BODY_LEN = 40*mm


class Bearing608(Part):
    """A 608 bearing, bought in: a ring as wide as it is, 8mm bore."""

    process = "none"
    material = "steel"
    bearing: Bearing = BEARING_608

    def build(self):
        self.ring = Cylinder(self.bearing.od / 2, self.bearing.width)
        self.bore = Holes(self.bearing.bore).through(self.ring.top)


class DShaft(Part):
    """The wheel train's shaft, a ground 8mm rod with a flat, bought in: z0 to z0 + length along +z."""

    process = "none"
    material = "steel"
    z0: Length = -17*mm
    length: Length = 44*mm

    def build(self):
        self.rod = Extrude(Sketch.d_shape(SHAFT_D, SHAFT_FLAT).at(0*mm, 0*mm, self.z0), self.length)


class Stepper(Part):
    """A NEMA 17 stepper, bought in. Its shaft runs along the part's z: the tip at z = tip, the pilot boss's
    face at z = face - 2mm, the flange's face at z = face, the body on to face + 40mm."""

    process = "none"
    material = "steel"
    tip: Length = -18.5*mm
    face: Length = 32*mm
    flat_turn: Angle = 0*deg  # the D's flat turned this far about the shaft: the worm's bore turns with the train

    def build(self):
        f = self.face
        self.shaft = Extrude(Sketch.d_shape(MOTOR_D, MOTOR_FLAT).at(0*mm, 0*mm, self.tip, turn=self.flat_turn), f - MOTOR.pilot_h - self.tip)
        self.boss = Extrude(Sketch.circle(MOTOR.pilot / 2).at(0*mm, 0*mm, f - MOTOR.pilot_h), MOTOR.pilot_h)
        self.body = Extrude(Sketch.rect(BODY, BODY).at(0*mm, 0*mm, f), BODY_LEN)


__main_part__ = Stepper
