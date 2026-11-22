from aicad import mm
from aicad.kits import mech

ROD_D = 6 * mm  # the gripper's guide rods
ROD_6 = mech.RodSpec(
    name="ROD6", d=ROD_D, source="a 6mm hardened steel rod, h6 (typical stock size; the mech kit lists 8, 10 and 12mm)"
)
OPENING = 44 * mm  # the jaws' open gap
JAW_T = 14 * mm  # a jaw's thickness along y
ROD_X = 27 * mm  # the rods' place in the gripper body, from the flange face
ROD_Z = 10 * mm  # the rods' height from the axis, either side
GRIPPER_W = 100 * mm  # the gripper body's width along y
