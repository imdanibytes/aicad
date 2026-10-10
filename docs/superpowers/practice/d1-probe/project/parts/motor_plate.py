"""The motor plate: a flat plate that carries the NEMA 17 stepper on its top face (shaft down through the pilot hole),
holds the guide rods' upper ends, and screws down onto the frame's spine with two M3 screws into heat-set inserts.

Orientation: modelled as it sits in the stage (its underside at z = 0); it prints motor face DOWN
(print_direction = (0, 0, -1)), so the flat top is the bed face, every hole is upright, and the motor screws'
counterbores (cut from the underside) open upward in the print: nothing overhangs.

Standard (working-to-a-standard): NEMA ICS 16 frame 17, via the nema_motor card (parts/dims.py MOTOR): the pilot hole
is the card's `pilot_hole()`, the screws' square the card's `pattern()`. The card's conventions: the pilot hole goes
through the plate (8mm, the boss is 2mm proud); no screw head stands under the flange (the heads sit in counterbores
on the plate's underside, the screws going up into the motor's threads: 8mm plate less the 3.2mm counterbore plus
at most the threads' 4.5mm, an M3x8); the shaft and its coupler clear the plate."""
from aicad import (M3, Box, Chamfer, Holes, Part, check, hole, min_wall, mm, xyz)
from parts.dims import FRAME_W, MOTOR, PLATE_T, ROD_D, ROD_X, SPINE_T, SPINE_Y0


class MotorPlate(Part):
    print_direction = (0, 0, -1)  # motor face down on the bed

    def build(self):
        y0, y1 = -22 * mm, SPINE_Y0 + SPINE_T  # from just past the flange's front to the spine's back
        self.plate = Box(FRAME_W, y1 - y0, PLATE_T).at(0 * mm, (y0 + y1) / 2, 0 * mm)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.plate.top)
        self.pilot = Holes(MOTOR.pilot_hole(), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.plate.top)  # the boss drops in; the shaft passes
        self.motor_holes = Holes(hole.clearance(M3, seat="counterbore"),
                                 at=[xyz(x=u, y=v) for u, v in MOTOR.pattern()]).through(self.plate.bottom)
        self.rod_holes = Holes(hole.bore(ROD_D, fit="slide"),
                               at=[xyz(x=sx * ROD_X, y=0 * mm) for sx in (-1, 1)]).through(self.plate.top)
        self.spine_screws = Holes(hole.clearance(M3), at=[xyz(x=sx * 24 * mm, y=SPINE_Y0 + SPINE_T / 2)
                                                           for sx in (-1, 1)]).through(self.plate.top)
        self.follows(MOTOR, pilot=self.pilot, holes=self.motor_holes)

    def checks(self):
        yield min_wall()
        yield check("the plate is thicker than the 2.0mm pilot boss is tall", PLATE_T > MOTOR.pilot_h)
        yield check("the plate carries the whole 42.3mm flange", FRAME_W >= MOTOR.flange)


__main_part__ = MotorPlate
