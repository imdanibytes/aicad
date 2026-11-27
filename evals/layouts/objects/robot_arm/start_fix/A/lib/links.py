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

import dataclasses

from aicad import (
    M3,
    M8,
    Assembly,
    Box,
    Cylinder,
    Datum,
    Extrude,
    Holes,
    Length,
    N,
    Part,
    Sketch,
    check,
    deg,
    g,
    hole,
    m,
    mm,
    no_interference,
    s,
    xyz,
)
from aicad.kits import mech

from lib.base import gt2_spec
from lib.turret import H2, SHAFT_D

LU = 200 * mm  # J2 to J3: the upper arm's length
J5_FROM_J3 = 150 * mm  # J3 to the wrist's pitch axis J5, along the forearm: the roll housing's end
LINK_T = 4 * mm  # the upper arm's aluminium plates
LINK_Y = 26 * mm  # a link's centre plane: y = +-26, its inner face 24mm from the middle
GAP = 2 * (LINK_Y - LINK_T / 2)  # the 48mm between the links
LINK_H = 46 * mm  # the links' height: clears the 42.3mm motor
J3_PINION = 16
J3_GEAR = 192  # 12:1 (the brief's 4:1 or more), set by the torque at J3 (arm.py's check)
J3_CENTRE = 149.36 * mm  # motor axis to J3 axis, set so the belt is the stock loop
PULLEY_Y = LINK_Y + LINK_T / 2 + 0.5 * mm  # where the J3 pulleys' hubs start: 0.5mm outside the right link
WALL = 10 * mm  # the elbow housing's walls and the cheeks-style bearing walls: 7mm bearing and a 3mm lip
J4_BEARING = mech.B6202  # 15 x 35 x 11 under the roll housing's hub

# a typical 20kg.cm digital hobby servo (DS3218-class): the catalogue has micro servos only
HOBBY_SERVO = dataclasses.replace(
    mech.MG90S,
    name="DS3218",
    body_l=40 * mm,
    body_w=20 * mm,
    case_h=36.5 * mm,
    shaft_h=40.5 * mm,
    tabs_l=54 * mm,
    tab_under=26 * mm,
    tab_t=2.5 * mm,
    hole_d=4 * mm,
    hole_pitch=48 * mm,
    shaft_from_end=10 * mm,
    spline_d=6 * mm,
    stall=1.96 * N * m,
    speed=0.16 * s,
    mass=60 * g,
    range_lo=0 * deg,
    range_hi=270 * deg,
    spline_teeth=25,
    source="typical DS3218-class 20kg.cm digital servo, from memory of makers' datasheets (not read from a table): "
    "40 x 20 x 36.5mm, tabs 54mm across, holes 48mm apart, 270deg, 60g (typical)",
)


class UpperLink(Part):
    """One of the upper arm's two 4mm aluminium side plates (waterjet cut), a 230 x 46mm bar with the J2 shaft's
    hole (a press fit on the rod: the link is clamped on it), the J3 shaft's clearance hole, and the J3 motor's
    pilot and slotted screw holes (used in the right plate; the left is the same part).  Placed at y = +-26."""

    process = "cut"
    material = "aluminium_6061"

    def build(self):
        self.plate = Box(LU + 30 * mm, LINK_T, LINK_H).at(LU / 2, 0 * mm, -LINK_H / 2)
        self.j2_hole = Holes(hole.bore(SHAFT_D, fit="press"), at=[xyz(x=0 * mm, z=0 * mm)]).through(self.plate.back)
        self.j3_hole = Holes(hole.clearance(M8), at=[xyz(x=LU, z=0 * mm)]).through(self.plate.back)
        self.motor_pilot = Holes(
            hole.clearance(M3, d=22 * mm + 4 * mm + 1 * mm), at=[xyz(x=LU - J3_CENTRE, z=0 * mm)]
        ).through(self.plate.back)
        self.motor_screws = Holes(
            hole.clearance(M3, slot=4 * mm, along="x"),
            at=[
                xyz(x=LU - J3_CENTRE + 15.5 * mm * sx, z=15.5 * mm * sz)
                for sx in (-1, 1)
                for sz in (-1, 1)
            ],
        ).through(self.plate.back)


class UpperSpacer(Part):
    """A printed (PETG) block between the links that holds them 48mm apart; screwed through the links."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.block = Box(20 * mm, GAP, 20 * mm).at(0 * mm, 0 * mm, -10 * mm)


class ElbowHousing(Part):
    """The printed (PETG) fork between the links that holds the J3 shaft's two 608 bearings: two 10mm walls (the
    bearing 7mm deep from the outside, a 3mm lip inside) joined behind the axis by a web; the forearm's root turns
    in the slot between them.  Frame: origin the J2 axis, as the links."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 0, 1)

    def build(self):
        self.body = Box(60 * mm, GAP, 46 * mm).at(LU, 0 * mm, -23 * mm)
        self.slot_frame = Datum.frame(at=(LU + 12 * mm, 0 * mm, 30 * mm), normal="+z")
        self.slot = Extrude(Sketch.rect(60 * mm, GAP - 2 * WALL).on(self.slot_frame), 60 * mm, cut=True)
        self.seat_right = Holes(
            hole.bore(mech.B608, fit="press", shoulder=True), at=[xyz(x=LU, z=0 * mm)]
        ).through(self.body.back)
        self.seat_left = Holes(
            hole.bore(mech.B608, fit="press", shoulder=True), at=[xyz(x=LU, z=0 * mm)]
        ).through(self.body.front)
        for seat in (self.seat_right, self.seat_left):
            self.allow(
                "potential-overhang",
                on=seat,
                reason="a 608 seat printed with its axis horizontal (the housing stands as built, the slot open "
                "upward): its 22mm round roof is reamed round after printing, the usual way for a bearing seat; "
                "printed y-up one seat would face the bed",
            )


class UpperArm(Assembly):
    """The upper arm: links, spacers, elbow housing, the J3 drive and its shaft with bearings."""

    def build(self):
        self.upper_link = [UpperLink().at(0 * mm, -LINK_Y, 0 * mm), UpperLink().at(0 * mm, LINK_Y, 0 * mm)]
        self.upper_spacer = [UpperSpacer().at(14 * mm, 0 * mm, 0 * mm), UpperSpacer().at(140 * mm, 0 * mm, 0 * mm)]
        self.elbow_housing = ElbowHousing()
        self.j3_motor = mech.Nema(17, 40 * mm).at(LU - J3_CENTRE, GAP / 2, 0 * mm, axis="+y")
        self.j3_pulley_small = mech.Pulley(J3_PINION).at(LU - J3_CENTRE, PULLEY_Y, 0 * mm, axis="+y")
        self.j3_pulley_large = mech.Pulley(
            spec=gt2_spec(J3_GEAR, bore=SHAFT_D, hub_d=16 * mm, hub_l=5.5 * mm)
        ).at(LU, PULLEY_Y, 0 * mm, axis="+y")
        self.j3_shaft = mech.Rod(SHAFT_D, length=73 * mm).at(LU, -(LINK_Y + LINK_T / 2 + 1 * mm), 0 * mm, axis="+y")
        self.j3_bearing = [
            mech.BallBearing("608").at(LU, -(GAP / 2), 0 * mm, axis="+y"),
            mech.BallBearing("608").at(LU, GAP / 2 - 7 * mm, 0 * mm, axis="+y"),
        ]
        self.j3_belt = mech.Belt(
            [(self.j3_pulley_small, "ccw"), (self.j3_pulley_large, "ccw")], closed=True
        )
        self.port("link_left", self.upper_link[0])
        self.port("link_right", self.upper_link[1])
        self.port("elbow", self.elbow_housing)
        self.port("motor", self.j3_motor)
        self.port("pinion", self.j3_pulley_small)
        self.port("gear", self.j3_pulley_large)
        self.port("shaft", self.j3_shaft)
        self.allow(
            "belt-tensioner",
            reason="the J3 belt is tensioned by sliding the motor in the link's slotted screw holes (4mm of travel, "
            "round pilot hole 4mm oversize): an adjustable centre; aicad's tensioner= takes only an idler's slide",
        )

    def checks(self):
        for link in self.upper_link:
            yield no_interference(link, self.elbow_housing)
            yield no_interference(link, self.j3_motor)
            yield no_interference(link, self.j3_shaft)
            for spacer in self.upper_spacer:
                yield no_interference(link, spacer)
        yield no_interference(self.j3_motor, self.upper_spacer[0])
        yield no_interference(self.j3_motor, self.upper_spacer[1])
        yield no_interference(self.j3_motor, self.elbow_housing)
        yield no_interference(self.elbow_housing, self.j3_shaft)
        yield no_interference(self.j3_bearing[0], self.elbow_housing)
        yield no_interference(self.j3_bearing[1], self.elbow_housing)
        yield no_interference(self.j3_shaft, self.j3_bearing[0])
        yield no_interference(self.j3_shaft, self.j3_bearing[1])
        yield no_interference(self.j3_pulley_large, self.upper_link[1])
        yield no_interference(self.j3_pulley_small, self.upper_link[1])
        yield from mech.belt_ok(self.j3_belt)


FOREARM_Y = 44 * mm  # the forearm channel's width: a 35mm bearing seat and 4.5mm of wall each side
FOREARM_Z = (-22 * mm, 42 * mm)  # its height: the servo's 54mm tabs in a 56mm cavity and 4mm walls, off-centre as the servo is
SERVO_X = 54 * mm  # the J4 servo's base, along the forearm (the case then ends 90.5mm out)
BEARING_X = 100 * mm  # where the J4 bearing's seat starts in the channel's end wall
TUBE_END = 111 * mm  # the end wall's outer face: the 11mm bearing sits in it
ROLL_X = 112 * mm  # the roll housing's block starts 1mm past the bearing
ROLL_END = J5_FROM_J3 + 22 * mm  # the roll housing's block ends 22mm past the J5 axis


class ForearmTube(Part):
    """The forearm: a printed (PETG) channel.  Its root is a 32mm hub clamped on the J3 shaft (an 8mm bore, press) in
    the elbow housing's slot; a neck carries it out to a 44mm wide channel that holds the J4 servo (open toward +y: the
    servo goes in from the side), closed by an end wall that seats the J4 6202 bearing.  Frame: origin the J3 axis,
    x along the forearm."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.hub = Cylinder(16 * mm, 26 * mm).at(0 * mm, -13 * mm, 0 * mm, axis="+y")
        self.neck = Box(45 * mm, 26 * mm, 32 * mm).at(22.5 * mm, 0 * mm, -16 * mm)
        self.body = Box(TUBE_END - 45 * mm, FOREARM_Y, FOREARM_Z[1] - FOREARM_Z[0]).at(
            (45 * mm + TUBE_END) / 2, 0 * mm, FOREARM_Z[0]
        )
        self.bay_frame = Datum.frame(at=((49 * mm + 97 * mm) / 2, 25 * mm, 10 * mm), normal="+y")
        self.bay = Extrude(Sketch.rect(48 * mm, 56 * mm).on(self.bay_frame), 43 * mm, cut=True)
        self.shaft_bore = Holes(hole.bore(SHAFT_D, fit="press")).through(self.hub.end)
        self.seat = Holes(
            hole.bore(J4_BEARING, fit="press", shoulder=True), at=[xyz(y=0 * mm, z=0 * mm)]
        ).through(self.body.right)
        self.allow(
            "potential-overhang",
            on=self.neck,
            reason="the 26mm root hub and its neck are narrower than the 44mm channel, so their flat sides stand over "
            "the bed: printed with support there (a small, flat, unloaded face)",
        )
        self.allow(
            "potential-overhang",
            on=self.seat,
            reason="the J4 bearing's 35mm seat has its axis horizontal when printed y-up: its round roof is reamed "
            "after printing, the usual way for a bearing seat",
        )


class RollHousing(Part):
    """The printed (PETG) roll housing: a 15mm hub that runs through the J4 bearing's inner ring and takes the
    servo's spline in a bore at its inner end, then a 44 x 60mm block that carries the wrist (lib/endeffector.py)
    with the J5 servo in a pocket on its +y face.  Frame: origin the J3 axis."""

    process = "fdm"
    material = "petg"
    print_direction = (-1, 0, 0)

    def build(self):
        self.hub = Cylinder(J4_BEARING.bore / 2, ROLL_X + 2 * mm - (SERVO_X + HOBBY_SERVO.case_h)).at(
            SERVO_X + HOBBY_SERVO.case_h, 0 * mm, 0 * mm, axis="+x"
        )
        self.block = Box(ROLL_END - ROLL_X, 44 * mm, 60 * mm).at((ROLL_X + ROLL_END) / 2, 0 * mm, -30 * mm)
        self.spline_bore = Holes(hole.bore(HOBBY_SERVO.spline_d, fit="press"), depth=6 * mm).through(self.hub.start)
        # the J5 servo's pocket, cut from the +y face: its 40 x 20mm body (0.5mm clear), shaft at J5, body behind it
        self.pocket_frame = Datum.frame(at=(J5_FROM_J3 - 10 * mm, 22 * mm, 0 * mm), normal="+y")
        self.pocket = Extrude(
            Sketch.rect(HOBBY_SERVO.body_l + 1 * mm, HOBBY_SERVO.body_w + 1 * mm).on(self.pocket_frame),
            HOBBY_SERVO.tab_under + 1 * mm,
            cut=True,
        )
        self.allow(
            "potential-overhang",
            on=self.pocket,
            reason="the servo pocket's inner end wall stands over the pocket as printed (x-up): a 21mm lintel, bridged",
        )
        self.port("front", self.block.right)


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
