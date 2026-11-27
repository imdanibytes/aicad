"""A desktop six-axis robot arm: 1kg at 450mm, on a 240mm square base, PETG printed parts, aluminium plates, bought
motors, bearings, belts and servos.

This file is only the main assembly: it places the six sub-assemblies, each built in its own frame by a theme module
in lib/ (base.py: the foot and J1; turret.py: the shoulder and J2; links.py: the upper arm, the forearm, J3, J4;
endeffector.py: the wrist, J5, J6 and the gripper), and checks what only the whole arm can: the reach, the clearances
between sub-assemblies, the joints' torque against the load, and that it does not tip.

Intake.  Given: a desktop six-axis arm, 1kg at 450mm (shoulder axis to tool flange, stretched out level), a base in a
250 x 250mm square that does not tip with that load in any direction, J1 +-150deg, J2 to J6 +-90deg, J1 to J3 a NEMA 17
on a GT2 belt of at least 4:1, J4 to J6 hobby servos, bearings on every joint, a servo gripper opening 40mm or more,
printed parts in PETG, aluminium plates, the parts tree as listed.  Assumed: see the constants and the docstrings in lib/
(each with its reason) and the report that came with this build.

Options.  (1) Gravity at J2 carried by the motor alone (chosen, the brief's parts tree has no spring), with the belt
ratios set by the torque check below; (2) a spring balance on J2, which the tree has no part for.  (3) Ballast for the
tip-over as a separate part (the tree has none) or in the base housing's own mass (chosen: a solid PETG tower).

The stretched-out pose is the one modelled: every joint at 0 (J1 along +x).  The arm tips first with J1 along a foot's
axis (+x, +y, -x, -y: the nearest edge of the feet's square), and the check sweeps J1 all the way round.
"""

from math import cos, radians, sin

from aicad import Assembly, centre_of_mass, check, deg, gap, mass, mm, no_interference

from model.base.assembly import Base
from model.base.dims import FOOT_XY, J1_GEAR, J1_PINION, TURNTABLE_Z
from model.dims import HOBBY_SERVO, J5_FROM_J3, LU, REACH
from model.forearm.assembly import Forearm
from model.gripper.assembly import Gripper
from model.shoulder.assembly import Shoulder
from model.shoulder.dims import H2, J2_GEAR, J2_PINION
from model.upper_arm.assembly import UpperArm
from model.upper_arm.dims import J3_GEAR, J3_PINION
from model.wrist.assembly import Wrist

AXIS_Z = TURNTABLE_Z + H2  # world z of the J2, J3 and J5 axes: the arm's line when it is stretched out level
GRAVITY = 9.81  # m/s2
PAYLOAD_KG = 1.0  # the brief's load, taken at the tool flange (the brief measures the reach to it)
TORQUE_MARGIN = 1.2  # each joint's capacity over its static torque: a stepper at standstill, a servo at stall (assumed)
BELT_EFFICIENCY = 0.9  # a GT2 stage's (typical)
TIP_MARGIN = 10 * mm  # the centre of mass must stay this far inside the feet's square (assumed)


class Arm(Assembly):
    def build(self):
        self.base = Base()
        self.shoulder = Shoulder().at(0 * mm, 0 * mm, TURNTABLE_Z)
        self.upper_arm = UpperArm().at(0 * mm, 0 * mm, AXIS_Z)
        self.forearm = Forearm().at(LU, 0 * mm, AXIS_Z)
        self.wrist = Wrist().at(LU + J5_FROM_J3, 0 * mm, AXIS_Z)
        self.gripper = Gripper().at(REACH, 0 * mm, AXIS_Z)

    def checks(self):
        # the reach: shoulder axis to the tool flange, level
        yield gap(self.shoulder.j2_plane, self.wrist.flange_face, at_least=REACH - 0.01 * mm, at_most=REACH + 0.01 * mm)

        # what the sub-assemblies leave each other
        yield no_interference(self.base.gear, self.shoulder.turntable_plate)
        yield no_interference(self.base.housing, self.shoulder.turntable_plate)
        yield no_interference(self.base.motor, self.shoulder.turntable_plate)
        yield no_interference(self.base.pinion, self.shoulder.turntable_plate)
        for cheek in (self.shoulder.cheek_left, self.shoulder.cheek_right):
            yield no_interference(cheek, self.upper_arm.link_left)
            yield no_interference(cheek, self.upper_arm.link_right)
            yield no_interference(cheek, self.upper_arm.gear)
            yield no_interference(cheek, self.upper_arm.elbow)
        yield no_interference(self.shoulder.gear, self.upper_arm.link_right)
        yield no_interference(self.shoulder.shaft, self.upper_arm.link_left)
        yield no_interference(self.shoulder.shaft, self.upper_arm.link_right)
        yield no_interference(self.shoulder.motor, self.upper_arm.link_left)
        yield no_interference(self.shoulder.motor, self.upper_arm.link_right)
        yield no_interference(self.upper_arm.elbow, self.forearm.tube)
        yield no_interference(self.upper_arm.shaft, self.forearm.tube)
        yield no_interference(self.upper_arm.gear, self.forearm.tube)
        yield no_interference(self.upper_arm.link_left, self.forearm.tube)
        yield no_interference(self.upper_arm.link_right, self.forearm.tube)
        yield no_interference(self.forearm.roll_housing, self.wrist.body)
        yield no_interference(self.forearm.roll_housing, self.wrist.j5)
        yield no_interference(self.forearm.roll_housing, self.wrist.flange)
        yield no_interference(self.forearm.tube, self.wrist.body)
        yield no_interference(self.wrist.flange, self.gripper.body)
        yield no_interference(self.wrist.body, self.gripper.body)

        # the belt reductions (the brief: at least 4:1 on J1 to J3)
        j1, j2, j3 = J1_GEAR / J1_PINION, J2_GEAR / J2_PINION, J3_GEAR / J3_PINION
        yield check("J1 belt reduction is 4:1 or more", j1 >= 4, measured=f"{j1:g}:1", expected=">= 4:1")
        yield check("J2 belt reduction is 4:1 or more", j2 >= 4, measured=f"{j2:g}:1", expected=">= 4:1")
        yield check("J3 belt reduction is 4:1 or more", j3 >= 4, measured=f"{j3:g}:1", expected=">= 4:1")

        # the servos' travel: at least +-90deg (a 180deg total) on J4 to J6
        travel = HOBBY_SERVO.range_hi - HOBBY_SERVO.range_lo
        yield check("J4 to J6 servos turn at least 180deg (+-90deg)", travel >= 180 * deg, measured=travel, expected=">= 180deg")

        # the static torque of each joint in the stretched pose, with 1kg at the flange
        def kg(*parts):
            return mass(*parts).value / 1000.0

        def at_x(*parts):
            return centre_of_mass(*parts)[0].value / 1000.0

        def off_axis(*parts):
            _, cy, cz = (c.value / 1000.0 for c in centre_of_mass(*parts))
            return (cy**2 + (cz - AXIS_Z.value / 1000.0) ** 2) ** 0.5

        reach = REACH.value / 1000.0
        j2_arm = (self.upper_arm, self.forearm, self.wrist, self.gripper)
        t2 = GRAVITY * (kg(*j2_arm) * at_x(*j2_arm) + PAYLOAD_KG * reach)
        c2 = BELT_EFFICIENCY * self.shoulder.motor.spec.torque.holding.value * j2
        yield check(
            f"J2 holds the arm and 1kg at {REACH.value:g}mm with a margin of {TORQUE_MARGIN}",
            c2 >= TORQUE_MARGIN * t2,
            measured=f"holding {c2:.2f}N.m ({c2 / t2:.2f} x the {t2:.2f}N.m load)",
            expected=f">= {TORQUE_MARGIN} x the load",
        )
        lu = LU.value / 1000.0
        j3_arm = (self.forearm, self.wrist, self.gripper)
        t3 = GRAVITY * (kg(*j3_arm) * (at_x(*j3_arm) - lu) + PAYLOAD_KG * (reach - lu))
        c3 = BELT_EFFICIENCY * self.upper_arm.motor.spec.torque.holding.value * j3
        yield check(
            f"J3 holds the forearm and 1kg at {REACH.value:g}mm with a margin of {TORQUE_MARGIN}",
            c3 >= TORQUE_MARGIN * t3,
            measured=f"holding {c3:.2f}N.m ({c3 / t3:.2f} x the {t3:.2f}N.m load)",
            expected=f">= {TORQUE_MARGIN} x the load",
        )
        x5 = (LU + J5_FROM_J3).value / 1000.0
        j5_arm = (self.wrist, self.gripper)  # the whole wrist, the J5 servo's 34g too: a little over
        t5 = GRAVITY * (kg(*j5_arm) * (at_x(*j5_arm) - x5) + PAYLOAD_KG * (reach - x5))
        c5 = HOBBY_SERVO.stall.value
        yield check(
            f"J5 holds the wrist, gripper and 1kg with a margin of {TORQUE_MARGIN}",
            c5 >= TORQUE_MARGIN * t5,
            measured=f"stall {c5:.2f}N.m ({c5 / t5:.2f} x the {t5:.2f}N.m load)",
            expected=f">= {TORQUE_MARGIN} x the load",
        )
        j4_arm = (self.wrist, self.gripper)
        t4 = GRAVITY * kg(*j4_arm) * off_axis(*j4_arm)
        yield check(
            f"J4 rolls the wrist and gripper with a margin of {TORQUE_MARGIN}",
            c5 >= TORQUE_MARGIN * t4,
            measured=f"stall {c5:.2f}N.m ({c5 / t4:.1f} x the {t4:.2f}N.m worst case, the centre of mass off the axis)",
            expected=f">= {TORQUE_MARGIN} x the load",
        )
        j6_arm = (self.gripper,)
        t6 = GRAVITY * kg(*j6_arm) * off_axis(*j6_arm)
        yield check(
            f"J6 rolls the gripper with a margin of {TORQUE_MARGIN}",
            c5 >= TORQUE_MARGIN * t6,
            measured=f"stall {c5:.2f}N.m ({c5 / t6:.1f} x the {t6:.2f}N.m worst case, the centre of mass off the axis)",
            expected=f">= {TORQUE_MARGIN} x the load",
        )

        # it does not tip: the whole arm's centre of mass, with 1kg at the flange, inside the feet's square, J1 anywhere
        turning = (self.shoulder, self.upper_arm, self.forearm, self.wrist, self.gripper)
        m_turn = mass(*turning).value
        turn_x, turn_y, _ = (c.value for c in centre_of_mass(*turning))
        m_base = mass(self.base).value
        base_x, base_y, _ = (c.value for c in centre_of_mass(self.base))
        m_load = PAYLOAD_KG * 1000.0
        total = m_base + m_turn + m_load
        mx = m_turn * turn_x + m_load * REACH.value
        my = m_turn * turn_y
        worst = None
        for step in range(0, 360, 5):
            a = radians(step)
            cx = (m_base * base_x + mx * cos(a) - my * sin(a)) / total
            cy = (m_base * base_y + mx * sin(a) + my * cos(a)) / total
            margin = FOOT_XY.value - max(abs(cx), abs(cy))
            if worst is None or margin < worst[0]:
                worst = (margin, step, cx, cy)
        yield check(
            f"it does not tip with 1kg at the flange, J1 at any angle (centre of mass {TIP_MARGIN.value:g}mm inside the feet)",
            worst[0] >= TIP_MARGIN.value,
            measured=f"{worst[0]:.1f}mm inside the feet's square at J1 = {worst[1]}deg (CoM {worst[2]:.0f}, {worst[3]:.0f}), the whole {total / 1000:.2f}kg; base {m_base:.0f}g at ({base_x:.0f},{base_y:.0f}), turning {m_turn:.0f}g at ({turn_x:.0f},{turn_y:.0f})",
            expected=f">= {TIP_MARGIN.value:g}mm",
        )


__main_part__ = Arm
