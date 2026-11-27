"""Dimensions shared by the boiler's parts (mm). The boiler lies along x; its parts are drawn about their own z (the
shell's and caps' axis) and laid along +x by the assembly."""
from model.dims import BOILER_LEN, BOILER_OD, CAP_T

BORE_D = 80.0                       # the water space's diameter: with TUBE_LEN, about 1.0 litre
WALL = (BOILER_OD - BORE_D) / 2     # the brass shell's wall (3mm)
TUBE_LEN = BOILER_LEN - 2 * CAP_T   # the shell's length between the caps (205mm)
SHELL_X0 = -TUBE_LEN / 2            # the shell's first end (machine x)
LEFT_CAP_X = SHELL_X0 - CAP_T       # the caps' outside faces: left -112.5, right +112.5
RIGHT_CAP_X = -SHELL_X0 + CAP_T
CAP_HOLE_D = 14.0                   # the centre hole in each cap: the pressurestat's stem left, the element right
ELEMENT_D = CAP_HOLE_D              # the rod fills the cap's hole: brazed in
ELEMENT_LEN = 170.0                 # the heated rod's length inside the boiler, past the right cap's inside face
SAFETY_PORT_D = 8.0                 # the safety valve's port in the shell, and its spigot's diameter
SPOT_D = 10.0                       # each port's spot-face, where a pipe's end seats
HOUSING_H = 10.0                    # the element's terminal housing, outside its flange
FLANGE_T = 4.0                      # its flange, against the right cap
WATTS = 1200.0                      # its power
