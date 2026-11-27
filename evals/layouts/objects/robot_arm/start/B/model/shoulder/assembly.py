"""The shoulder: what turns on J1 and carries J2.

A 6mm aluminium turntable sits on the J1 pulley's hub; two printed cheeks stand on it and hold the J2 shaft (an 8mm
steel rod) in two 608 bearings.  The J2 NEMA 17 (a 48mm body) sits between the cheeks, behind the shoulder, with its
shaft through the right cheek; its 16T pulley drives a 304T pulley on the rod outside that cheek: 19:1.  The upper
arm's two aluminium links (lib/links.py) are clamped on the rod between the cheeks.

Frame: origin the J1 axis at the turntable's underside, x forward (the arm stretched out along +x), z up; the J2
axis is the line along y at x = 0, z = H2.

Intake (given): J2 pitch at least +-90deg, NEMA 17 through a GT2 belt of at least 4:1, bearings on the joint, a
6mm aluminium turntable.  Assumed: the 19:1 ratio (the load at J2 is the largest in the arm: lib/links.py's torque
check), the 48mm motor (the longest NEMA 17 body the catalogue has torque data for), the 304T pulley being a machined one (aicad's catalogue has 16T and 20T only).
Options: (1) the belt outside one cheek (chosen: the motor sits between the cheeks as a counterweight behind the
axis, its pulley and belt clear of the arm's swing), (2) the motor on the cheek's outside (it would stand out into
the arm's swing and the belt would be inside the cheeks, among the links).
"""

from aicad import Assembly, Datum, mm, no_interference
from aicad.kits import mech

from model.dims import SHAFT_D, gt2_spec
from model.shoulder.dims import CHEEK_IN, CHEEK_T, H2, J2_CENTRE, J2_GEAR, J2_MOTOR_LENGTH, J2_PINION, PULLEY_Y
from model.shoulder.shoulder_cheek import ShoulderCheek
from model.shoulder.turntable import Turntable

class Shoulder(Assembly):
    """The shoulder sub-assembly: turntable, two cheeks, the J2 drive."""

    def build(self):
        self.turntable = Turntable()
        self.shoulder_cheek = [
            ShoulderCheek(back=30 * mm).at(0 * mm, -(CHEEK_IN + CHEEK_T / 2), 0 * mm),
            ShoulderCheek().at(0 * mm, CHEEK_IN + CHEEK_T / 2, 0 * mm),
        ]
        self.j2_motor = mech.Nema(17, J2_MOTOR_LENGTH).at(
            -J2_CENTRE, CHEEK_IN, H2, axis="+y"
        )
        self.j2_pulley_small = mech.Pulley(J2_PINION).at(-J2_CENTRE, PULLEY_Y, H2, axis="+y")
        self.j2_pulley_large = mech.Pulley(
            spec=gt2_spec(J2_GEAR, bore=SHAFT_D, hub_d=16 * mm, hub_l=5.5 * mm)
        ).at(0 * mm, PULLEY_Y, H2, axis="+y")
        self.j2_shaft = mech.Rod(SHAFT_D, length=146 * mm).at(0 * mm, -(CHEEK_IN + CHEEK_T + 4 * mm), H2, axis="+y")
        self.j2_bearing = [
            mech.BallBearing("608").at(0 * mm, -(CHEEK_IN + CHEEK_T - 3 * mm), H2, axis="+y"),
            mech.BallBearing("608").at(0 * mm, CHEEK_IN + 3 * mm, H2, axis="+y"),
        ]
        self.j2_belt = mech.Belt(
            [(self.j2_pulley_small, "ccw"), (self.j2_pulley_large, "ccw")], closed=True
        )
        self.j2_axis = Datum.frame(at=(0 * mm, 0 * mm, H2), normal="+x")
        self.port("j2_plane", self.j2_axis)
        self.port("turntable_plate", self.turntable)
        self.port("cheek_left", self.shoulder_cheek[0])
        self.port("cheek_right", self.shoulder_cheek[1])
        self.port("motor", self.j2_motor)
        self.port("pinion", self.j2_pulley_small)
        self.port("gear", self.j2_pulley_large)
        self.port("shaft", self.j2_shaft)
        self.allow(
            "belt-mesh",
            reason="four teeth in mesh (98deg of wrap, Gates' x0.6 derating) because a 19:1 belt on cheeks that fit the "
            "220mm bed cannot wrap its 16T pinion further; at the motor's full 0.63N.m holding torque the belt "
            "carries about 124N, 22% of the 6mm GT2's 556N breaking strength (less with the derating, still "
            "fine for a slow joint); a 9mm belt would be the upgrade (open point)",
        )
        self.allow(
            "belt-tensioner",
            reason="the J2 belt is tensioned by sliding the motor in the cheek's slotted screw holes (4mm of travel, "
            "round pilot hole 4mm oversize): an adjustable centre; aicad's tensioner= takes only an idler's slide",
        )

    def checks(self):
        yield no_interference(self.turntable, self.shoulder_cheek[0])
        yield no_interference(self.turntable, self.shoulder_cheek[1])
        yield no_interference(self.j2_shaft, self.j2_bearing[0])
        yield no_interference(self.j2_shaft, self.j2_bearing[1])
        yield no_interference(self.j2_shaft, self.shoulder_cheek[0])
        yield no_interference(self.j2_shaft, self.shoulder_cheek[1])
        yield no_interference(self.j2_shaft, self.j2_pulley_large, allow=0 * mm**3)
        yield no_interference(self.j2_bearing[0], self.shoulder_cheek[0])
        yield no_interference(self.j2_bearing[1], self.shoulder_cheek[1])
        yield no_interference(self.j2_motor, self.shoulder_cheek[1])
        yield no_interference(self.j2_motor, self.shoulder_cheek[0])
        yield no_interference(self.j2_pulley_small, self.shoulder_cheek[1])
        yield no_interference(self.j2_pulley_large, self.shoulder_cheek[1])
        yield no_interference(self.j2_pulley_large, self.turntable)
        yield no_interference(self.j2_motor, self.turntable)
        yield from mech.belt_ok(self.j2_belt)
