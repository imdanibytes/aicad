"""One arm of the drone on its own, held where the plates hold it: the checks of its strength and of how it rings, which take
some five minutes and need nothing of the rest of the drone.

- Flat out on a full battery the propeller pulls 15.1N up at most: the high end of what `propeller.flies_ok(alone=True)` says on a nearly flat
  one, times the square of how much faster it turns.
- The arm must ring faster than the propeller ever turns, 187 turns a second flat out on a full battery, so that a blade out of
  balance never finds it ringing. The two blades' beat, at twice that, passes over the arm's ring at part throttle: a
  balanced propeller is weak there, but no check here reads how much the arm shakes as it passes.

The clamps, the tube, the mount and the motor are read as one: their screws pinch far harder than 15N can slip.
A hard landing on a leg is not read.

    uv run aicad build examples/drone/parts/arm.py --level heavy
"""
from aicad import Assembly, Box, Cylinder, Datum, Extrude, Hz, N, Part, Sim, Sketch, given, g, joint, limit, mm
from aicad.kits import solid
from model.airframe.arm_tube import ArmTube
from model.airframe.motor_mount import MotorMount
from model.dims import CLAMP_IN, CLAMP_OUT, CLAMP_W, GAP, REACH, TUBE_OD
from model.propulsion.motor import Motor

FLAT_OUT = 15.1 * N
TOP_SPEED = 187 * Hz


class Clamps(Part):
    """Both halves of the arm's clamp as one block, closed on the tube."""

    def build(self):
        long = CLAMP_OUT - CLAMP_IN
        self.block = Box(long * mm, CLAMP_W * mm, GAP * mm).at((CLAMP_IN + long / 2) * mm, 0 * mm, -GAP / 2 * mm)
        self.end = Datum.frame(at=(CLAMP_OUT * mm, 0 * mm, 0 * mm), normal="+x")
        self.bore = Extrude(Sketch.circle(TUBE_OD / 2 * mm).on(self.end), long * mm, cut=True)
        self.port("over", self.block.top)
        self.port("under", self.block.bottom)


class LoadedMotor(Motor):
    """The motor with its propeller's hub and nut on it as one lump: all the arm swings. The blades are left off, for they
    ring by themselves, slower than the arm, and `propeller.blades_ok` says how."""

    weighs = 79 * g

    def build(self):
        super().build()
        self.hub = Cylinder(12.7 * mm, 24 * mm).on(self.body.top)
        self.port("top", self.hub.top)


class LoadedArm(Assembly):
    def build(self):
        self.clamps = Clamps()
        self.tube = ArmTube()
        self.mount = MotorMount().at(REACH * mm, 0 * mm, 0 * mm)
        self.motor = LoadedMotor()
        joint(self.mount.seat, self.motor.foot)
        limit(self, "first_mode", at_least=1.1 * TOP_SPEED)
        self.allow("joint-unread", reason="each joint carries the propeller's 15N and at most 2.3N·m, and an M3 pinch screw at "
                                          "0.5N·m pulls some 550N (F = T / 0.3d)")

    def sims(self):
        yield Sim("flat out", given(self.motor.top, force=(0 * N, 0 * N, FLAT_OUT)))

    def checks(self):
        parts = (self.clamps, self.tube, self.mount, self.motor)
        held = [self.clamps.over, self.clamps.under]
        yield solid.strong_ok(*parts, held=held, as_one=[parts], margin=2)
        yield solid.modes(*parts, held=held, as_one=[parts])


__main_part__ = LoadedArm
