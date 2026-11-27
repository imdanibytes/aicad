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

from aicad import Assembly, gap, mm, no_interference
from aicad.kits import mech

from model.gripper.dims import GRIPPER_W, JAW_T, OPENING, ROD_6, ROD_X, ROD_Z
from model.gripper.gripper_body import GripperBody
from model.gripper.jaw import Jaw

class Gripper(Assembly):
    """The gripper sub-assembly: body, two jaws, the servo, two guide rods; the jaws open to OPENING."""

    def build(self):
        self.gripper_body = GripperBody()
        self.guide_rod = [
            mech.Rod(spec=ROD_6, length=GRIPPER_W).at(ROD_X, -GRIPPER_W / 2, ROD_Z, axis="+y"),
            mech.Rod(spec=ROD_6, length=GRIPPER_W).at(ROD_X, -GRIPPER_W / 2, -ROD_Z, axis="+y"),
        ]
        self.jaw = [
            Jaw().at(ROD_X, OPENING / 2 + JAW_T / 2, 0 * mm),
            Jaw().at(ROD_X, -(OPENING / 2 + JAW_T / 2), 0 * mm),
        ]
        self.gripper_servo = mech.Servo("MG90S").at(20 * mm, 0 * mm, 20 * mm)
        self.port("opening_a", self.jaw[0].face_neg)
        self.port("opening_b", self.jaw[1].face_pos)
        self.port("body", self.gripper_body)
        self.port("jaw_a", self.jaw[0])
        self.port("jaw_b", self.jaw[1])
        self.port("servo", self.gripper_servo)

    def checks(self):
        yield gap(self.jaw[0].face_neg, self.jaw[1].face_pos, at_least=40 * mm, at_most=OPENING + 0.1 * mm)
        yield no_interference(self.gripper_body, self.guide_rod[0])
        yield no_interference(self.gripper_body, self.guide_rod[1])
        for jaw in self.jaw:
            yield no_interference(jaw, self.gripper_body)
            yield no_interference(jaw, self.guide_rod[0])
            yield no_interference(jaw, self.guide_rod[1])
            yield no_interference(jaw, self.gripper_servo)
        yield no_interference(self.gripper_servo, self.gripper_body)
