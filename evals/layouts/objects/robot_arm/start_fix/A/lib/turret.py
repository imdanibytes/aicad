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

from aicad import (
    M3,
    Assembly,
    Box,
    Datum,
    Holes,
    Length,
    N,
    Part,
    check,
    hole,
    m,
    mm,
    no_interference,
    xyz,
)
from aicad.kits import mech

from lib.base import J1_BEARING, PLATE_T, gt2_spec

TURNTABLE_R = 95 * mm  # the turntable's radius: carries the cheeks and the big J2 pulley's lower part, inside 240mm
CABLE_BORE = 20 * mm  # the hole in the turntable's middle, the large J1 pulley's bore: cables pass up through it
H2 = 110 * mm  # J2 axis over the turntable's underside: the 304T pulley's flange (98.5mm radius) clears the turntable by 5mm
J2_PINION = 16  # GT2 teeth on the J2 motor
J2_GEAR = 200  # GT2 teeth on the J2 shaft: 19:1, the brief's 4:1 or more, set by the torque at J2 (arm.py's check)
J2_CENTRE = 138.5 * mm  # motor axis to J2 axis: set so the belt's
# path is the 660mm stock loop
CHEEK_T = 10 * mm  # the printed cheeks' thickness: holds the 7mm bearing and a 3mm lip
CHEEK_IN = 52 * mm  # y of a cheek's inner face: the upper arm's 48mm gap and its links' 4mm plus 2mm clear
PULLEY_Y = CHEEK_IN + CHEEK_T + 0.5 * mm  # y where the pulleys' hubs start, 0.5mm outside the right cheek
J2_MOTOR_LENGTH = 48 * mm
SHAFT_D = 8 * mm  # the J2 and J3 steel shafts
BEARING_J2 = mech.B608


class Turntable(Part):
    """The 6mm aluminium plate that turns on J1, waterjet cut: a disc with the cable bore."""

    process = "cut"
    material = "aluminium_6061"

    def build(self):
        self.disc = Box(2 * TURNTABLE_R, 2 * TURNTABLE_R, PLATE_T)
        self.cable_bore = Holes(CABLE_BORE, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.disc.top)
        self.port("top", self.disc.top)


class ShoulderCheek(Part):
    """One of the two printed (PETG) cheeks that carry J2: a plate 10mm thick (y), standing on the turntable, a
    608 seat for the shaft at (0, H2) opening to its +y face; the right one (the default `back`) also carries the J2 motor
    on its inner face (the left one is the same part with a short `back`, no lobe).

    Frame: origin the J1 axis at the turntable's underside, the plate centred on y = 0 (placed at y = +-(CHEEK_IN + 5))."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)
    back: Length = J2_CENTRE + 30 * mm  # how far the plate runs behind the J2 axis: past the motor's, or just 30mm

    def build(self):
        back = self.back
        length = back + 38 * mm
        self.plate = Box(length, CHEEK_T, H2 + 30 * mm - PLATE_T).at(
            (38 * mm - back) / 2, 0 * mm, PLATE_T
        )
        self.seat = Holes(
            hole.bore(BEARING_J2, fit="press", shoulder=True), at=[xyz(x=0 * mm, z=H2)]
        ).through(self.plate.back)
        if back > J2_CENTRE:
            self.motor_screws = Holes(
                hole.clearance(M3, slot=4 * mm, along="x"),
                at=[
                    xyz(x=-J2_CENTRE + 15.5 * mm * sx, z=H2 + 15.5 * mm * sz)
                    for sx in (-1, 1)
                    for sz in (-1, 1)
                ],
            ).through(self.plate.front)
            self.motor_pilot = Holes(
                hole.clearance(M3, d=22 * mm + 4 * mm + 1 * mm), at=[xyz(x=-J2_CENTRE, z=H2)]
            ).through(self.plate.front)
        self.port("foot", self.plate.bottom)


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
