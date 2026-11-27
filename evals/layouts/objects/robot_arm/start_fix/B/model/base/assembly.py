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

from aicad import Assembly, mm, no_interference, xyz
from aicad.kits import mech

from model.base.base_housing import BaseHousing
from model.base.base_plate import BasePlate
from model.base.dims import BEARING_BOTTOM, FOOT_H, FOOT_XY, HUB_LENGTH, J1_BEARING, J1_CENTRE, J1_GEAR, J1_MOTOR_FACE_Z, J1_PINION, PLATE_TOP, TURNTABLE_Z, WING_T
from model.base.foot import Foot
from model.dims import gt2_spec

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
