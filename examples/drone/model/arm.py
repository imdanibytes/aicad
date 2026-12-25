"""One arm: its tube and clamps, the motor's mount, the motor, its propeller and a leg."""
import math

from aicad import M3, Assembly, Flag, joint, mm, screw_fits
from aicad.kits import mech, propeller
from aicad.parts import Nut, Screw
from model.airframe.arm_clamp import ArmClamp
from model.airframe.arm_tube import ArmTube
from model.airframe.leg import EAR as LEG_EAR
from model.airframe.leg import PINCH_Y as LEG_PINCH
from model.airframe.leg import SLIT as LEG_SLIT
from model.airframe.leg import Leg
from model.airframe.motor_mount import EAR, PAD_T, PINCH_Z, SCREWS_R, SLIT, MotorMount
from model.dims import LEG_AT, LOADED, REACH, RESERVE, SEAT, SHARE, SLEEVE_IN, SLEEVE_OUT
from model.propulsion.motor import Motor
from model.propulsion.prop_nut import PropNut
from model.propulsion.specs import BLADES, MOTOR


def mount_screws(arm):
    """The screws that hold the motor on its mount and pinch the mount on its tube, added to `arm`."""
    r, along, half = SCREWS_R / math.sqrt(2), REACH + (SLEEVE_IN + SLEEVE_OUT) / 2, EAR + SLIT / 2
    for i, (u, v) in enumerate(((1, 1), (-1, 1), (-1, -1), (1, -1))):
        setattr(arm, f"motor_screw{i}", Screw("ISO 4762 M3", length=10 * mm).at((REACH + u * r) * mm, v * r * mm, (SEAT - PAD_T) * mm))
    arm.pinch_screw = Screw("ISO 4762 M3", length=20 * mm).at(along * mm, half * mm, PINCH_Z * mm, axis="-y")
    arm.pinch_nut = Nut("ISO 7040 M3").at(along * mm, -half * mm, PINCH_Z * mm, axis="-y")


class Arm(Assembly):
    """Along x from the drone's middle. `clockwise` is the way its propeller turns, seen from above: neighbours turn opposite
    ways, so that the drone does not."""

    clockwise: Flag = False

    def build(self):
        self.tube = ArmTube()
        self.lower = ArmClamp()
        self.upper = ArmClamp().at(0 * mm, 0 * mm, 0 * mm, axis="-z")
        self.leg = Leg().at(LEG_AT * mm, 0 * mm, 0 * mm)
        self.mount = MotorMount().at(REACH * mm, 0 * mm, 0 * mm)
        self.motor = Motor()
        joint(self.mount.seat, self.motor.foot)
        self.prop = propeller.Propeller(shape=BLADES.other_hand() if self.clockwise else BLADES, hole=6 * mm)
        joint(self.motor.nose, self.prop.seat)
        self.prop_nut = PropNut()
        joint(self.prop.nose, self.prop_nut.foot)
        self.spin = mech.Spin(self.prop, self.motor.shaft, carried=[self.prop_nut], rides=[self.motor])

        mount_screws(self)
        half = LEG_EAR + LEG_SLIT / 2
        self.leg_screw = Screw("ISO 4762 M3", length=20 * mm).at(LEG_AT * mm, LEG_PINCH * mm, half * mm, axis="-z")
        self.leg_nut = Nut("ISO 7040 M3").at(LEG_AT * mm, LEG_PINCH * mm, -half * mm, axis="-z")
        for name, port in (("lead", self.motor.lead), ("mount_tie", self.mount.tie), ("leg_tie", self.leg.tie),
                           ("tube_tie", self.tube.tie), ("sole", self.leg.sole), ("thrust", self.prop.nose), ("spin", self.spin)):
            self.port(name, port)

    def checks(self):
        on = dict(motor=MOTOR, volts=LOADED)
        yield propeller.flies_ok(self.prop, **on, thrust=SHARE, reserve=RESERVE)
        yield propeller.blades_ok(self.prop, **on, margin=3)
        yield screw_fits(M3, 10 * mm, through=self.mount.motor_screws, into=self.motor.screw_holes)


__main_part__ = Arm
