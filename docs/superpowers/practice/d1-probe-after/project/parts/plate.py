"""The motor plate (PETG, printed motor face down): made to the nema_motor card (the pilot through, the four screws
counterbored from below, M3x8 into the motor's 4.5mm threads), the rods' upper ends in slide bores, two M3 down into
the spine's inserts."""
from aicad import M3, Box, Datum, Holes, Part, hole, min_wall, mm, xyz
from aicad.cards import nema_motor
from parts.frame import ROD_X, SPINE_Y

MOTOR = nema_motor.face(17)


class MotorPlate(Part):
    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Box(100 * mm, 62 * mm, 8 * mm).at(0 * mm, 9 * mm, 0 * mm)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)
        self.motor_screws = Holes(hole.clearance(M3, seat="counterbore"),
                                  at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]).through(self.plate.bottom)
        self.rod_holes = Holes(hole.bore(8 * mm, fit="slide"), at=[xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]
                               ).through(self.plate.top)
        self.spine_screws = Holes(hole.clearance(M3), at=[xyz(x=sx * 30 * mm, y=SPINE_Y) for sx in (-1, 1)]
                                  ).through(self.plate.top)
        self.seat = Datum.frame(at=(0 * mm, 0 * mm, 8 * mm), normal="+z")
        self.port("motor_seat", self.seat)
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_screws)

    def checks(self):
        yield min_wall()


__main_part__ = MotorPlate
