"""The orrery's numbers: the gear sets, the shafts' places and the stack of levels, stated once for every part.

The crank turns once per sidereal month (27.32 days). It drives the Moon arm's tube 1:1 through an idler, so the
tube turns the same way as the crank, and the Earth arm's tube through two reductions, 13.37:1 (365.25 / 27.32).
"""
import math

from aicad import deg, mm
from aicad.kits import mech
from aicad.cards import Source, sourced
from aicad.parts import BallBearingSpec

# ---- the true ratios ------------------------------------------------------------------------------------------
YEAR = 365.25  # days, the Earth once round the Sun
MONTH = 27.32  # days, the Moon once round the Earth against the stars (sidereal)
EARTH_PER_CRANK = MONTH / YEAR  # 0.0748: the Earth arm's turns for one turn of the crank (one month)
MOON_PER_CRANK = 1.0  # the crank is the month
MOON_PER_EARTH = YEAR / MONTH  # 13.369: the Moon arm's turns for one of the Earth arm's

# ---- the gears: one module, one width ---------------------------------------------------------------------------
MODULE = 1.5 * mm
W = 7 * mm  # a gear's width: as wide as a 608


def gear(teeth: int) -> mech.GearSpec:
    return mech.GearSpec(teeth, MODULE)


# crank shaft -> Earth tube: X on the crank shaft turns Y, Y2 on Y's shaft turns D, the Earth tube's gear
X, Y, Y2, D = gear(15), gear(46), gear(14), gear(61)
XY, Y2D = mech.Mesh(X, Y), mech.Mesh(Y2, D)
# crank shaft -> Moon tube: A on the crank shaft turns the idler I, I turns A2 on the Moon tube (1:1, the same way)
A, I, A2 = gear(30), gear(22), gear(30)
AI, IA2 = mech.Mesh(A, I), mech.Mesh(I, A2)
# along the Earth arm: Gc on the Moon tube turns the idler J, J turns Gp at the Earth (1:1, the same way)
GC, J, GP = gear(28), gear(38), gear(28)
CJ, JP = mech.Mesh(GC, J), mech.Mesh(J, GP)

# ---- the shafts' places in plan (mm; the tubes and the post on the axis) ----------------------------------------
R_EARTH = (CJ.centre_distance + JP.centre_distance).value  # the Sun to the Earth: 99mm
PS = (0.0, -Y2D.centre_distance.value)  # the countershaft, straight toward the front
L_CRANK = 2 * AI.centre_distance.value  # the crank shaft from the axis: the idler midway, on the line
_cs = (PS[1] ** 2 + L_CRANK**2 - XY.centre_distance.value ** 2) / (2 * abs(PS[1]) * L_CRANK)
_ang = -90.0 + math.degrees(math.acos(_cs))  # the crank shaft's direction from the axis
PC = (L_CRANK * math.cos(math.radians(_ang)), L_CRANK * math.sin(math.radians(_ang)))
PI = (PC[0] / 2, PC[1] / 2)  # the idler midway between the crank shaft and the axis


def toward(a, b):
    """The direction from point a to point b, as an angle."""
    return math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) * deg


ORIGIN = (0.0, 0.0)
DIR_XY, DIR_Y2D = toward(PC, PS), toward(PS, ORIGIN)
DIR_AI, DIR_IA2 = toward(PC, PI), toward(PI, ORIGIN)

# ---- the stack, bottom to top (mm) ---------------------------------------------------------------------------------
FLOOR_T = 10 * mm  # the floor plate: bearing seats in its top
L1, L2, L3 = 12 * mm, 22 * mm, 32 * mm  # the bottoms of the three gear levels (each W thick, 3mm apart)
DECK_Z, DECK_T = 43 * mm, 10 * mm  # the deck plate: bearing seats in its underside, the tubes through it
ARM_Z, ARM_T = 73 * mm, 8 * mm  # the Earth arm: on the Earth tube's top
L5 = ARM_Z + ARM_T + 2 * mm  # the bottom of the arm's gear level: Gc, J, Gp
SUN_Z = 112 * mm  # the Sun's centre; the Earth's and the Moon's sit near it

# ---- the bought-in bearings and rods ---------------------------------------------------------------------------------
# A 6806 (30 x 42 x 7mm, the standard light series): not in aicad's catalogue, so stated here; its shoulders are the
# usual rule of thumb (bore + 3mm, outside - 3mm), typical and not from a maker's table.
_SRC = Source("stated shoulders", "the light series' usual rule: bore + 3mm, outside - 3mm; not a maker's table", "typical")
B6806 = BallBearingSpec(name="6806", bore=30 * mm, od=42 * mm, width=7 * mm,
                        shaft_shoulder=sourced(33 * mm, _SRC, typical=True),
                        housing_shoulder=sourced(39 * mm, _SRC, typical=True),
                        source="stated: ISO 15 light series, 30 x 42 x 7mm")
SHAFT = 8 * mm  # every rod is a bought 8mm steel rod
SHAFT_FLAT = 7.5 * mm  # a D-cut on it, filed or milled, across its flat (as examples/slide)

# ---- the gears' turns at the epoch (crank 0), read off the meshes: each driven gear's tooth phase -------------------
Y_TURN0 = XY.pose_b(angle_a=0 * deg, at=DIR_XY).turn  # Y2 is keyed to the same rod, so it turns with Y
D_TURN0 = Y2D.pose_b(angle_a=Y_TURN0, at=DIR_Y2D).turn  # the Earth tube's gear, from Y2
I_TURN0 = AI.pose_b(angle_a=0 * deg, at=DIR_AI).turn
A2_TURN0 = IA2.pose_b(angle_a=I_TURN0, at=DIR_IA2).turn  # the Moon tube's gear, from the idler

# ---- the turns per crank turn (a gear's turn is the signed ratio of its teeth) ---------------------------------------
EARTH_TURNS = (X.teeth / Y.teeth) * (Y2.teeth / D.teeth)  # D per crank turn: two reversals, so + (the crank's way)
MOON_TURNS = 1.0  # A2 per crank turn: A turns I the other way and I turns A2 back (equal teeth)

# ---- the epoch: crank 0 puts the Earth on +x and the Moon between the Earth and the Sun (a new moon) --------------------
MOON_HEADING0 = 180 * deg  # the Moon arm points at the Sun (-x) at the epoch
BOLTS_AT = 45 * deg  # the arm's four bolts sit at 45, 135, ... in its own frame: clear of the idler J, which lies on +x
EARTH_INSERT_START = BOLTS_AT - D_TURN0  # the Earth tube's insert circle starts here, so the arm (turn 0 at the epoch) bolts on

# ---- the dates: the crank turns once per sidereal month ------------------------------------------------------------
def crank_for(days: float):
    """The crank angle that is `days` after the epoch."""
    return days / MONTH * 360 * deg
