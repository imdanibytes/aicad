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

from aicad import (
    M3,
    Assembly,
    Box,
    Cylinder,
    Datum,
    Extrude,
    Holes,
    Part,
    Sketch,
    check,
    deg,
    gap,
    hole,
    mm,
    no_interference,
    xyz,
)
from aicad.kits import mech

from lib.links import HOBBY_SERVO, J5_FROM_J3, LU

REACH = 450 * mm  # the brief: shoulder axis to the tool flange, the arm stretched out level
J5_TO_FLANGE = REACH - LU - J5_FROM_J3  # J5 axis to the flange's face: 100mm
FLANGE_T = 10 * mm  # the printed flange
FLANGE_R = 22 * mm
FLANGE_START = J5_TO_FLANGE - FLANGE_T  # 1mm clear of the wrist body's face
BODY_END = FLANGE_START - 1 * mm  # the wrist body's front face
J6_BASE = BODY_END - HOBBY_SERVO.case_h  # the J6 servo's base: its case then ends at the body's face
PLATE_Y = 33 * mm  # the wrist plate's inner face: 0.5mm over the J5 servo's case top (32.5mm)
PLATE_T = 6 * mm  # the wrist plate's thickness (its bore takes the spline's last 3.5mm)
MOUNT = 12 * mm  # the gripper's four M3 screws sit at (+-12, +-12)mm on the flange: 17mm out, inside its 22mm radius
ROD_D = 6 * mm  # the gripper's guide rods
ROD_6 = mech.RodSpec(
    name="ROD6", d=ROD_D, source="a 6mm hardened steel rod, h6 (typical stock size; the mech kit lists 8, 10 and 12mm)"
)
OPENING = 44 * mm  # the jaws' open gap
JAW_T = 14 * mm  # a jaw's thickness along y
ROD_X = 27 * mm  # the rods' place in the gripper body, from the flange face
ROD_Z = 10 * mm  # the rods' height from the axis, either side
GRIPPER_W = 100 * mm  # the gripper body's width along y


class WristBody(Part):
    """The printed (PETG) wrist body: a plate on the J5 servo's output (a bore for its spline) and a block that holds
    the J6 servo in a pocket opened toward +x (the tab slot cut across it), the two joined along y so that J6's axis
    stands on the roll axis.  Frame: origin the J5 axis, x forward."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, 1)

    def build(self):
        self.plate = Box(70 * mm, PLATE_T, 44 * mm).at(15 * mm, PLATE_Y + PLATE_T / 2, -22 * mm)
        self.block = Box(BODY_END - 50 * mm, PLATE_Y + PLATE_T + 14 * mm, 64 * mm).at(
            (50 * mm + BODY_END) / 2, (PLATE_Y + PLATE_T - 14 * mm) / 2, -22 * mm
        )
        self.spline_bore = Holes(
            hole.bore(HOBBY_SERVO.spline_d, fit="press"), at=[xyz(x=0 * mm, z=0 * mm)], depth=4 * mm
        ).through(self.plate.front)
        self.pocket_frame = Datum.frame(at=(BODY_END, 0 * mm, 10 * mm), normal="+x")
        self.pocket = Extrude(
            Sketch.rect(HOBBY_SERVO.body_w + 1 * mm, HOBBY_SERVO.body_l + 2 * mm).on(self.pocket_frame),
            HOBBY_SERVO.case_h + 0.5 * mm,
            cut=True,
        )
        self.slot_frame = Datum.frame(
            at=(J6_BASE + HOBBY_SERVO.tab_under + HOBBY_SERVO.tab_t + 0.5 * mm, 0 * mm, 10 * mm), normal="+x"
        )
        self.slot = Extrude(
            Sketch.rect(HOBBY_SERVO.body_w + 1 * mm, HOBBY_SERVO.tabs_l + 2 * mm).on(self.slot_frame),
            HOBBY_SERVO.tab_t + 1 * mm,
            cut=True,
        )
        self.allow(
            "potential-overhang",
            on=self.pocket,
            reason="the J6 servo's pocket roof (21mm wide) is bridged as printed (z-up)",
        )
        self.allow(
            "potential-overhang",
            on=self.slot,
            reason="the tab slot's roof (21mm wide) is bridged as printed (z-up)",
        )


class Flange(Part):
    """The printed (PETG) tool flange: a 44mm disc on the J6 servo's spline (a bore in its back) with the
    gripper's four M3 clearance holes on a 24mm square in its front face.  Frame: origin the J5 axis, x forward;
    it stands 100mm out, its face the tool flange."""

    process = "fdm"
    material = "petg"
    print_direction = (-1, 0, 0)

    def build(self):
        self.disc = Cylinder(FLANGE_R, FLANGE_T).at(FLANGE_START, 0 * mm, 0 * mm, axis="+x")
        self.spline_bore = Holes(hole.bore(HOBBY_SERVO.spline_d, fit="press"), depth=5 * mm).through(self.disc.start)
        self.mount = Holes(
            hole.clearance(M3), at=[xyz(y=MOUNT * sy, z=MOUNT * sz) for sy in (-1, 1) for sz in (-1, 1)]
        ).through(self.disc.end)
        self.port("face", self.disc.end)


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


class GripperBody(Part):
    """The printed (PETG) gripper body: a 14mm mounting plate with the flange's four M3 holes, two end blocks 12mm
    thick that carry the guide rods (pressed in), and a window between them where the jaws slide.  Frame: origin the
    flange face's centre, x forward (the body starts at the face)."""

    process = "fdm"
    material = "petg"
    print_direction = (1, 0, 0)

    def build(self):
        self.block = Box(40 * mm, GRIPPER_W, 40 * mm).at(20 * mm, 0 * mm, -20 * mm)
        self.window_frame = Datum.frame(at=(40 * mm, 0 * mm, 0 * mm), normal="+x")
        self.window = Extrude(
            Sketch.rect(GRIPPER_W - 24 * mm, 44 * mm).on(self.window_frame), 26 * mm, cut=True
        )
        self.mount = Holes(
            hole.clearance(M3), at=[xyz(y=MOUNT * sy, z=MOUNT * sz) for sy in (-1, 1) for sz in (-1, 1)]
        ).through(self.block.left)
        self.rod_seats_right = Holes(
            hole.bore(ROD_D, fit="press"), at=[xyz(x=ROD_X, z=ROD_Z * sz) for sz in (-1, 1)]
        ).through(self.block.back)
        self.rod_seats_left = Holes(
            hole.bore(ROD_D, fit="press"), at=[xyz(x=ROD_X, z=ROD_Z * sz) for sz in (-1, 1)]
        ).through(self.block.front)
        self.port("seat_face", self.block.left)
        self.port("top", self.block.top)


class Jaw(Part):
    """One printed (PETG) jaw: a block with two slide bores for the guide rods and a finger reaching forward.  Frame:
    centred on its own y, the rods' axis at x = 0; one class placed twice, the pair's inner faces facing."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.block = Box(20 * mm, JAW_T, 36 * mm).at(0 * mm, 0 * mm, -18 * mm)
        self.finger = Box(45 * mm, JAW_T, 20 * mm).at(32.5 * mm, 0 * mm, -10 * mm)
        self.bores_back = Holes(
            hole.bore(ROD_D, fit="slide"), at=[xyz(x=0 * mm, z=ROD_Z * sz) for sz in (-1, 1)]
        ).through(self.block.back)
        self.port("face_pos", self.finger.back)
        self.port("face_neg", self.finger.front)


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
