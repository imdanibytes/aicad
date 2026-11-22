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

from aicad import Assembly, mm, no_interference
from aicad.kits import mech

from model.dims import LU, SHAFT_D, gt2_spec
from model.upper_arm.dims import GAP, J3_CENTRE, J3_GEAR, J3_PINION, LINK_T, LINK_Y, PULLEY_Y
from model.upper_arm.elbow_housing import ElbowHousing
from model.upper_arm.upper_link import UpperLink
from model.upper_arm.upper_spacer import UpperSpacer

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
