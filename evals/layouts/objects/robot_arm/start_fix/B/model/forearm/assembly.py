"""The upper arm and the forearm: the two long links between J2, J3 and the wrist.

Upper arm (turns on J2, frame: origin the J2 axis, x forward, z up): two 4mm aluminium links, waterjet cut, 48mm
apart, clamped on the J2 rod and held apart by two printed spacers.  The J3 NEMA 17 (40mm) sits between them with
its shaft out through the right link; its 16T pulley drives a 192T pulley on the 8mm J3 shaft: 12:1.  The shaft turns
in two 608 bearings in a printed fork between the links (the elbow housing), so no printed bore carries a turning
shaft.

Forearm (turns on J3, frame: origin the J3 axis): a printed channel whose root clamps the J3 shaft; a hobby servo
(J4) sits in the channel and turns the roll housing, which runs on a 6202 bearing in the channel's end wall; the
roll housing carries the wrist (lib/endeffector.py).

Intake (given): J3 at least +-90deg through a NEMA 17 and a GT2 belt of at least 4:1; J4 a hobby servo, at least
+-90deg; a bearing on every joint.  Assumed: the links' length (200mm J2 to J3: of the 450mm reach, the upper arm
and the forearm share it about evenly), 4mm link plates (aluminium, the brief gives no thickness), the 12:1 ratio
(the J3 torque check), and a 20kg.cm-class digital servo for J4 to J6 (the catalogue has only micro servos: the
spec below is a typical datasheet's, labelled).
Options: (1) the J3 motor at the elbow (chosen against: its weight at the end of the upper arm raises J2's torque
by its weight times 200mm) or (2) the motor at the shoulder end with a belt along the link (chosen: the motor's
280g sits near J2; the belt is about 470mm long).  (3) A servo directly on the J3 axis would be simpler but a hobby
servo cannot hold 3N.m.
"""

from aicad import Assembly, deg, mm, no_interference
from aicad.kits import mech

from model.dims import HOBBY_SERVO
from model.forearm.dims import BEARING_X, SERVO_X
from model.forearm.forearm_tube import ForearmTube
from model.forearm.roll_housing import RollHousing

class Forearm(Assembly):
    """The forearm sub-assembly: tube, J4 servo, J4 bearing, roll housing."""

    def build(self):
        self.forearm_tube = ForearmTube()
        self.j4_servo = mech.Servo(spec=HOBBY_SERVO).at(SERVO_X, 0 * mm, 0 * mm, axis="+x", turn=90 * deg)
        self.j4_bearing = mech.BallBearing("6202").at(BEARING_X, 0 * mm, 0 * mm, axis="+x")
        self.roll_housing = RollHousing()
        self.port("roll_housing", self.roll_housing)
        self.port("tube", self.forearm_tube)
        self.port("servo", self.j4_servo)

    def checks(self):
        yield no_interference(self.forearm_tube, self.j4_servo)
        yield no_interference(self.forearm_tube, self.j4_bearing)
        yield no_interference(self.roll_housing, self.j4_bearing)
        yield no_interference(self.roll_housing, self.forearm_tube)
        yield no_interference(self.roll_housing, self.j4_servo)
        yield no_interference(self.j4_servo, self.j4_bearing)
