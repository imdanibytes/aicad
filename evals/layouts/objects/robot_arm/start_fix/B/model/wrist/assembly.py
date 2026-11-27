"""The wrist and the gripper: what is on the roll housing and on the flange.

Wrist (frame: origin the J5 axis, a line along y through the J4 roll axis at 150mm from J3; x forward): the J5 hobby
servo is fixed in the roll housing, its output on the +y side; the printed wrist body hangs on that output (a plate
30mm out in y, where it is clear of the roll housing) and reaches across to the roll axis, where it holds the J6
servo; the printed flange turns on the J6 servo's spline.  J6's axis is the arm's roll axis, 100mm from J5.

Gripper (frame: origin the flange face's centre, x forward): a printed body screwed to the flange, two 6mm steel guide
rods along y, two printed jaws sliding on them (the right jaw's stroke opens the pair to 44mm), and a micro servo on
top whose horn (not modelled) pulls the jaws through links.

Intake (given): the flange is 450mm from the shoulder axis; J5 and J6 hobby servos at least +-90deg; a servo-driven
parallel-jaw gripper opening at least 40mm, on guide rods.  Assumed: the same 20kg.cm-class servo for J5 and J6
(spec in lib/links.py), an MG90S micro servo for the gripper (the catalogue's; its 150deg is ample for the jaws),
6mm rods, a 44mm opening (4mm to spare), a servo-and-links drive that the catalogue has no parts for (the brief's
tree has no horn or link: the drive is not drawn).
Options: (1) J5 straddled by a fork on both sides (needs a second bearing: the tree has none) or (2) the wrist body
on the servo's own output only (chosen: servo output bearings carry it; the tree lists no extra bearing).
"""

from aicad import Assembly, deg, mm, no_interference
from aicad.kits import mech

from model.dims import HOBBY_SERVO
from model.wrist.dims import J6_BASE
from model.wrist.flange import Flange
from model.wrist.wrist_body import WristBody

class Wrist(Assembly):
    """The wrist sub-assembly: the J5 servo, the wrist body, the J6 servo, the flange."""

    def build(self):
        self.wrist_body = WristBody()
        self.j5_servo = mech.Servo(spec=HOBBY_SERVO).at(0 * mm, -4 * mm, 0 * mm, axis="+y", turn=180 * deg)
        self.j6_servo = mech.Servo(spec=HOBBY_SERVO).at(J6_BASE, 0 * mm, 0 * mm, axis="+x", turn=90 * deg)
        self.flange = Flange()
        self.port("flange_face", self.flange.face)
        self.port("body", self.wrist_body)
        self.port("j5", self.j5_servo)
        self.port("j6", self.j6_servo)
        self.port("flange", self.flange)

    def checks(self):
        yield no_interference(self.wrist_body, self.j5_servo)
        yield no_interference(self.wrist_body, self.j6_servo)
        yield no_interference(self.wrist_body, self.flange)
        yield no_interference(self.j6_servo, self.flange)
