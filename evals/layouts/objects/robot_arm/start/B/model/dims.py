import dataclasses
import math

from aicad import N, deg, g, m, mm, s
from aicad.kits import mech

PLATE_T = 6 * mm  # the aluminium plates' thickness (base plate, turntable): the brief's 6mm


def gt2_spec(teeth, *, bore, hub_d, hub_l, belt=6 * mm):
    """A GT2 pulley of `teeth` teeth for the 6mm belt, sized by the profile's own rule (pitch 2mm: pitch diameter
    = teeth x 2 / pi, tooth tips 0.51mm under it, as the catalogue's 16T and 20T rows are): the catalogue sells
    only 16T and 20T, the big pulleys are machined or printed ones of this form (typical)."""
    pd = teeth * 2.0 / math.pi * mm
    od = pd - 0.51 * mm
    return mech.PulleySpec(
        name=f"GT2_{teeth}T_{int(belt.value)}",
        teeth=teeth,
        belt=belt,
        bore=bore,
        pd=pd,
        od=od,
        face=belt + 1 * mm,
        flange_d=od + 4 * mm,
        flange_t=1 * mm,
        hub_d=hub_d,
        hub_l=hub_l,
        grub_z=3.25 * mm,
        source="the GT2 2mm profile (pitch diameter = teeth x 2 / pi; tips 0.51mm under it, as the catalogue's 20T row); "
        "a large pulley of this form is machined or printed (typical, no catalogue row)",
    )


SHAFT_D = 8 * mm  # the J2 and J3 steel shafts
LU = 200 * mm  # J2 to J3: the upper arm's length
J5_FROM_J3 = 150 * mm  # J3 to the wrist's pitch axis J5, along the forearm: the roll housing's end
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
REACH = 450 * mm  # the brief: shoulder axis to the tool flange, the arm stretched out level
MOUNT = 12 * mm  # the gripper's four M3 screws sit at (+-12, +-12)mm on the flange: 17mm out, inside its 22mm radius
