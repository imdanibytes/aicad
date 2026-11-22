"""The arm's foot: the aluminium base plate, four rubber feet, and the J1 yaw stage.

The base plate carries a printed housing: a tower holding the J1 bearing in its ceiling, a cavity for the large GT2
pulley, and a wing on which the J1 NEMA 17 hangs (shaft up).  The large pulley's hub runs up through the bearing's
inner ring and carries the turntable (lib/turret.py); a belt joins it to the motor.  Everything here is built on
the desk: z = 0 is the desk, the J1 axis is the vertical through the origin.

Intake (given by the brief): 250 x 250mm footprint, aluminium 6mm base plate, printed PETG housing, NEMA 17 on a GT2
belt of at least 4:1, bearing on every joint.  Assumed: see the module constants (each has its reason).
Options: (1) a thin-section bearing on a printed hub or (2) a stock 6205 deep-groove on the large pulley's hub (chosen:
the catalogue has the 6205 and aicad checks its seat); (3) a pulley on the turntable's top or (4) under it (chosen: the
belt stays inside the tower, away from fingers and cables).
"""

import math

from aicad import (
    M3,
    M4,
    Assembly,
    Box,
    Cylinder,
    Datum,
    Extrude,
    Holes,
    Part,
    Sketch,
    check,
    hole,
    mm,
    no_interference,
    xyz,
)
from aicad.kits import mech

PLATE_T = 6 * mm  # the aluminium plates' thickness (base plate, turntable): the brief's 6mm
FOOT_H = 8 * mm  # rubber feet's height (assumed: lifts the plate clear of the desk, a typical bumper)
BASE_SIDE = 240 * mm  # the base plate's side: inside the 250mm square with 5mm to spare each side
PLATE_TOP = FOOT_H + PLATE_T  # world z of the plate's top face

J1_BEARING = mech.B6205  # 25 x 52 x 15 deep groove (catalogue): the largest bore the pulley hub can take
J1_PINION = 16  # GT2 teeth on the motor
J1_GEAR = 80  # GT2 teeth on the turntable: 5:1, the brief's 4:1 or more
J1_CENTRE = 100.0 * mm  # motor axis to the J1 axis: set so the belt's path is the 300mm stock loop (see belt_ok);
# the motor's body (21mm half-width) clears the tower (72mm)
J1_MOTOR_FACE_Z = 62 * mm  # world z of the J1 motor's flange face: its 40mm body then clears the flange
WING_T = 6 * mm  # thickness of the printed plate the motor hangs from
J1_BELT_Z = J1_MOTOR_FACE_Z + WING_T + 10 * mm  # world z of the belt's plane: over the wing, 5.5mm hub + 1mm flange + half the face

TOWER_R = 72 * mm  # the housing's tower is solid PETG round the cavity: its mass (about 1.4kg) is the arm's ballast
CAVITY_R = 32 * mm
BEARING_LIP = 2.5 * mm  # the housing's lip under the bearing (the seat's shoulder)
FLANGE_TOP = J1_BELT_Z + 4.5 * mm  # the large pulley's upper flange: half the 7mm face and a 1mm flange over the belt plane
BEARING_BOTTOM = FLANGE_TOP + 1.5 * mm + BEARING_LIP  # the lip sits 1.5mm over the pulley's flange
HOUSING_TOP = BEARING_BOTTOM + J1_BEARING.width  # world z of the housing's top face
TURNTABLE_Z = HOUSING_TOP + 1 * mm  # world z of the turntable's underside, 1mm clear of the housing
HUB_LENGTH = TURNTABLE_Z - FLANGE_TOP  # the large pulley's hub: from its flange up to the turntable

HOUSING_SCREW_XY = 38 * mm  # the housing's four M4 screws, at (+-38, +-38)mm: 54mm from the axis
FOOT_XY = 112 * mm  # the feet stand at (+-112, +-112)mm: their 10mm pads end at 122mm, inside the 125mm half of a 250mm square


def gt2_spec(teeth, *, bore, hub_d, hub_l, belt=6 * mm):
    """A GT2 pulley of `teeth` teeth for the 6mm belt, sized by the profile's own rule (pitch 2mm: pitch diameter
    = teeth x 2 / pi, tooth tips 0.51mm under it, as the catalogue's 16T and 20T rows are): the catalogue sells
    only 16T and 20T, the big pulleys are machined or printed ones of this form (typical)."""
    pd = teeth * 2.0 / math.pi * mm
    od = pd - 0.51 * mm
    return mech.PulleySpec(
        name=f"GT2_{teeth}T_{int(belt.value)}",
        teeth=teeth,
        belt=belt,
        bore=bore,
        pd=pd,
        od=od,
        face=belt + 1 * mm,
        flange_d=od + 4 * mm,
        flange_t=1 * mm,
        hub_d=hub_d,
        hub_l=hub_l,
        grub_z=3.25 * mm,
        source="the GT2 2mm profile (pitch diameter = teeth x 2 / pi; tips 0.51mm under it, as the catalogue's 20T row); "
        "a large pulley of this form is machined or printed (typical, no catalogue row)",
    )


class BasePlate(Part):
    """The arm's foot: a 240mm square 6mm aluminium plate, waterjet cut, with the four foot screws' holes and the
    housing's four screws' holes."""

    process = "cut"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(BASE_SIDE, BASE_SIDE, PLATE_T)
        self.foot_holes = Holes(
            hole.clearance(M4),
            at=[xyz(x=FOOT_XY * sx, y=FOOT_XY * sy) for sx in (-1, 1) for sy in (-1, 1)],
        ).through(self.plate.top)
        self.housing_holes = Holes(
            hole.clearance(M4),
            at=[xyz(x=HOUSING_SCREW_XY * sx, y=HOUSING_SCREW_XY * sy) for sx in (-1, 1) for sy in (-1, 1)],
        ).through(self.plate.top)
        self.port("top", self.plate.top)

    def checks(self):
        yield check("fits the 250mm square", BASE_SIDE <= 250 * mm, measured=BASE_SIDE, expected="<= 250mm")



class Foot(Part):
    """A rubber foot, 20mm across and FOOT_H high, screwed up into the plate (bought)."""

    process = "none"
    material = "rubber"

    def build(self):
        self.pad = Cylinder(10 * mm, FOOT_H)
        self.port("top", self.pad.top)


class BaseHousing(Part):
    """The printed J1 housing (PETG).  Four M4 screws from under the plate pull it down; its tower holds the 6205 in a seat whose
    lip stops it; the cavity under the ceiling holds the large pulley; a window lets the belt reach the motor, which
    hangs, shaft up, from the wing plate behind the tower, in slots that tension the belt.

    Local frame: origin the plate's top, z up."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, 1)

    def build(self):
        tower_h = HOUSING_TOP - PLATE_TOP
        wing_z = J1_MOTOR_FACE_Z - PLATE_TOP
        self.tower = Cylinder(TOWER_R, tower_h)
        # the motor's wing plate on two side walls (the motor hangs between them, shaft up)
        rear, front = J1_CENTRE + 25 * mm, TOWER_R - 10 * mm  # the wing runs from behind the motor into the tower
        self.wing = Box(rear - front, 56 * mm, WING_T).at(-(rear + front) / 2, 0 * mm, wing_z)
        self.walls = Box(rear - front, 6 * mm, wing_z).at_each(
            [xyz(x=-(rear + front) / 2, y=25 * mm * s, z=0 * mm) for s in (-1, 1)]
        )
        # a solid counter-lobe on the far side of the tower from the motor: it balances the motor's weight, so the
        # base's centre of mass stays on the J1 axis and the arm's tipping margin is the same all the way round
        self.counter_lobe = Box(rear - front + 20 * mm, 70 * mm, wing_z + WING_T).at(
            (rear + front) / 2 + 10 * mm, 0 * mm, 0 * mm
        )
        ceiling_bottom = BEARING_BOTTOM - BEARING_LIP - PLATE_TOP
        self.cavity = Extrude(Sketch.circle(CAVITY_R).at(0 * mm, 0 * mm, ceiling_bottom), ceiling_bottom - 6 * mm, cut=True)
        self.belt_frame = Datum.frame(at=(-20 * mm, 0 * mm, J1_BELT_Z - PLATE_TOP), normal="+x")
        self.window = Extrude(Sketch.rect(52 * mm, 14 * mm).on(self.belt_frame), TOWER_R + 12 * mm, cut=True)
        self.seat = Holes(hole.bore(J1_BEARING, fit="press", shoulder=True)).through(self.tower.top)
        self.motor_screws = Holes(
            hole.clearance(M3, slot=4 * mm, along="x"),
            at=[
                xyz(x=-J1_CENTRE + 15.5 * mm * sx, y=15.5 * mm * sy)
                for sx in (-1, 1)
                for sy in (-1, 1)
            ],
        ).through(self.wing.top)
        self.motor_pilot = Holes(
            hole.clearance(M3, d=22 * mm + 4 * mm + 1 * mm),
            at=[xyz(x=-J1_CENTRE, y=0 * mm)],
        ).through(self.wing.top)
        self.plate_pilots = Holes(
            hole.pilot(M4, "forming"),
            at=[xyz(x=HOUSING_SCREW_XY * sx, y=HOUSING_SCREW_XY * sy) for sx in (-1, 1) for sy in (-1, 1)],
        ).through(self.tower.bottom)
        self.port("bearing_face", self.tower.top)
        self.allow(
            "potential-overhang",
            on=self.wing,
            reason="the wing's underside bridges the 44mm between its two walls (a printable bridge)",
        )
        self.allow(
            "potential-overhang",
            on=self.cavity,
            reason="the cavity's roof (57mm across, the ceiling 17mm thick over it) is bridged; no support needed",
        )
        self.allow(
            "potential-overhang",
            on=self.window,
            reason="the belt window's lintel is 52mm wide, bridged",
        )
        self.allow(
            "exceeds-build-volume",
            reason="the housing is 270mm long (the tower, the motor wing and the counterweight lobe, along x): it prints "
            "on a 300mm bed, or is cut in two along x at the tower's middle and screwed through the plate (open point: "
            "the user's printer is not given)",
        )
        self.allow(
            "hole-edge",
            on=self.seat,
            reason="the seat's lip opening is meant to open into the cavity below: the pulley's hub passes through it",
        )

    def checks(self):
        yield check(
            "the bearing's lip is under the seat",
            BEARING_LIP >= 2 * mm,
            measured=BEARING_LIP,
            expected=">= 2mm",
        )



class Base(Assembly):
    """The foot and the J1 stage: plate, feet, housing, motor, two pulleys, belt, bearing."""

    def build(self):
        self.base_plate = BasePlate().at(0 * mm, 0 * mm, FOOT_H)
        self.foot = Foot().at_each(
            [xyz(x=FOOT_XY * sx, y=FOOT_XY * sy, z=0 * mm) for sx in (-1, 1) for sy in (-1, 1)]
        )
        self.base_housing = BaseHousing().at(0 * mm, 0 * mm, PLATE_TOP)
        self.j1_motor = mech.Nema(17, 40 * mm, lead_at="-x").at(-J1_CENTRE, 0 * mm, J1_MOTOR_FACE_Z)
        self.j1_pulley_small = mech.Pulley(J1_PINION).at(-J1_CENTRE, 0 * mm, J1_MOTOR_FACE_Z + WING_T)
        self.j1_pulley_large = mech.Pulley(
            spec=gt2_spec(J1_GEAR, bore=20 * mm, hub_d=J1_BEARING.bore, hub_l=HUB_LENGTH)
        ).at(0 * mm, 0 * mm, TURNTABLE_Z, axis="-z")
        self.j1_bearing = mech.BallBearing("6205").at(0 * mm, 0 * mm, BEARING_BOTTOM)
        self.j1_belt = mech.Belt(
            [(self.j1_pulley_small, "ccw"), (self.j1_pulley_large, "ccw")],
            closed=True,
        )
        self.port("housing", self.base_housing)
        self.port("pinion", self.j1_pulley_small)
        self.port("gear", self.j1_pulley_large)
        self.port("motor", self.j1_motor)
        self.port("plate", self.base_plate)
        self.allow(
            "belt-tensioner",
            reason="the J1 belt is tensioned by sliding the motor in the wing's slotted screw holes (4mm of travel, "
            "round pilot hole 4mm oversize): an adjustable centre; aicad's tensioner= takes only an idler's slide",
        )

    def checks(self):
        yield no_interference(self.j1_bearing, self.base_housing)
        yield no_interference(self.j1_pulley_large, self.j1_bearing)
        yield no_interference(self.j1_pulley_large, self.base_housing)
        yield no_interference(self.j1_motor, self.base_housing)
        yield no_interference(self.j1_pulley_small, self.base_housing)
        yield no_interference(self.base_housing, self.base_plate)
        yield from mech.belt_ok(self.j1_belt)
