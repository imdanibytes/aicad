"""FanUnit (tilting blower sub-assembly with 42BLF02 motor, rotor, guards, and shell) and Head (oscillating yoke,
608 pivot bearings, tilt knob, and 5rpm oscillation gearmotor)."""
import math

from aicad import (
    Angle, Assembly, Datum, M3, M3_FLAT, M4, buy, centre_of_mass, check, deg, joint, measure, mm, no_interference,
    reach, rpm, s, screw_fits,
)
from aicad.kits import mech
from aicad.kits.mech import B608, BallBearing, DcMotor

from lib.specs import BULKHEAD_T, BULKHEAD_Z, FAN_DRAG, FAN_Y, G_Y, OSC_MOTOR, TILT_Z
from lib.guards import FrontGuard, GuardRim, RearGuard
from lib.housing import MotorMount, MotorShell, TiltKnob, Yoke
from lib.rotor import Rotor


class FanUnit(Assembly):
    """Motor chassis, BLDC motor, moulded bullet cowling, wire guards, front rim bezel, and spinning 5-blade rotor."""

    def build(self):
        self.motor_mount = MotorMount()
        self.motor = DcMotor("42BLF02")
        joint(self.motor_mount.motor_seat, self.motor.face)
        self.motor_shell = MotorShell().at(0 * mm, FAN_Y * mm, (BULKHEAD_Z - BULKHEAD_T) * mm, axis="-z")
        self.rear_guard = RearGuard().at(0 * mm, FAN_Y * mm, BULKHEAD_Z * mm)
        self.rotor = Rotor().at(0 * mm, FAN_Y * mm, (BULKHEAD_Z + 6.0) * mm)
        self.front_guard = FrontGuard().at(0 * mm, FAN_Y * mm, BULKHEAD_Z * mm)
        self.guard_rim = GuardRim().at(0 * mm, FAN_Y * mm, BULKHEAD_Z * mm)
        self.spin = mech.Spin(self.rotor, about=self.motor.shaft, symmetry=5)
        self.allow(
            "short-engagement",
            reason="RearGuard mounts via three M4x8 screws through its 3mm plate into the 6mm 6061 bulkhead "
                   "(5.0mm engaged, >1.25*d; lightly loaded static guard)",
        )
        self.port("spin", self.spin)

    def checks(self):
        yield no_interference(self.rotor, self.motor)
        yield no_interference(self.rotor, self.motor_mount)
        yield no_interference(self.rotor, self.rear_guard)
        yield no_interference(self.rotor, self.front_guard)
        yield no_interference(self.rotor, self.guard_rim)
        yield no_interference(self.motor, self.motor_mount)
        yield no_interference(self.motor, self.motor_shell)
        yield no_interference(self.motor_mount, self.motor_shell)
        yield no_interference(self.motor_mount, self.rear_guard)
        yield no_interference(self.rear_guard, self.front_guard)
        yield no_interference(self.rear_guard, self.guard_rim)
        yield no_interference(self.front_guard, self.guard_rim)
        yield mech.turns_ok(self, self.spin)
        yield mech.drives_ok(self.motor, self.spin, speed=1200 * rpm, accel=2.5 * s, drag=FAN_DRAG)
        yield screw_fits(M3_FLAT, 10 * mm, through=self.motor_mount.motor_screws, into=self.motor.screw_holes)
        yield screw_fits(M4, 8 * mm, through=self.rear_guard.screws, into=self.motor_mount.guard_taps)
        yield screw_fits(M4, 12 * mm, through=self.motor_shell.rear_screws, into=self.motor_mount.shell_taps)
        yield reach(self.motor_shell.rear_screws)
        ox, oy, oz = (v.value for v in measure(self.motor.shaft, "center"))
        nx, ny, nz = (float(v.value if hasattr(v, "value") else v) for v in measure(self.motor.shaft, "normal"))
        cx, cy, cz = (v.value for v in centre_of_mass(self.rotor))
        dx, dy, dz = cx - ox, cy - oy, cz - oz
        dot = dx * nx + dy * ny + dz * nz
        off_axis = math.sqrt(max(0.0, dx * dx + dy * dy + dz * dz - dot * dot))
        yield check(
            f"rotor centre of mass within 0.1mm of shaft axis (balance; it is {off_axis:.4f}mm)",
            off_axis <= 0.1,
        )
        yield buy("ISO 10642 M3x10 flat-head screw", 4, why="fastens 42BLF02 motor to MotorMount bulkhead")
        yield buy("ISO 4762 M4x8 socket screw", 3, why="fastens RearGuard centre plate to MotorMount bulkhead")
        yield buy("ISO 4762 M4x12 socket screw", 2, why="fastens MotorShell rear dome to MotorMount rear tab")
        yield buy("M5 spinner nut (left-hand typical)", 1, why="retains Rotor hub on 42BLF02 shaft tip")
        yield buy("stainless guard-rim spring clip", 4, why="latches GuardRim bezel rear edge onto RearGuard rim ring")


class Head(Assembly):
    """Oscillating head: Yoke, dual 608 bearings, oscillation gearmotor, tilt knob, and tilting FanUnit."""

    tilt: Angle = 0 * deg

    def build(self):
        self.yoke = Yoke()
        self.bearing_lo = BallBearing("608").at(0 * mm, 0 * mm, 4.0 * mm)
        self.bearing_hi = BallBearing("608").at(0 * mm, 0 * mm, 27.0 * mm)
        self.osc_motor = DcMotor(spec=OSC_MOTOR).at(0 * mm, G_Y * mm, 34.0 * mm, axis="-z")
        self.tilt_knob = TiltKnob().at(-21.0 * mm, 0 * mm, TILT_Z * mm, axis="-x")
        t = math.radians(self.tilt.value)
        self.tilt_frame = Datum.frame(
            at=(0 * mm, 0 * mm, TILT_Z * mm), normal=(0.0, -math.cos(t), math.sin(t))
        )
        self.fan_unit = FanUnit().on(self.tilt_frame)
        self.tilt_swing = mech.Swing(self.fan_unit, about=self.yoke.tilt_axis, range=(-10 * deg, 20 * deg), at=self.tilt)
        self.port("tilting", self.tilt_swing)
        self.port("osc_drive", self.osc_motor)

    def checks(self):
        yield no_interference(self.yoke, self.bearing_lo)
        yield no_interference(self.yoke, self.bearing_hi)
        yield no_interference(self.yoke, self.osc_motor)
        yield no_interference(self.yoke, self.tilt_knob)
        yield no_interference(self.yoke, self.fan_unit)
        yield no_interference(self.osc_motor, self.fan_unit)
        yield mech.turns_ok(self, self.tilt_swing)
        yield screw_fits(M3, 16 * mm, through=self.yoke.osc_screws, into=self.osc_motor.screw_holes)
        yield reach(self.yoke.osc_screws)
        yield check(
            f"608 housing shoulder (Ø18mm) between max inner shoulder ({B608.shaft_shoulder_max.value}mm) "
            f"and housing shoulder ({B608.housing_shoulder.value}mm)",
            B608.shaft_shoulder_max.value < 18.0 < B608.housing_shoulder.value,
        )
        yield buy("ISO 4762 M6x40 socket bolt + 2 x 0.25mm PTFE friction washers", 1, why="clamps FanUnit tilt tongue in Yoke clevis ears")
        yield buy("ISO 4762 M3x16 socket screw", 4, why="fastens OSC_24V_5RPM gearmotor to Yoke rear shelf")


__main_part__ = Head
