"""The blower's shared numbers: one place for every size two parts agree on.

Axis +z, the impeller turning counterclockwise seen from the front (+z, the inlet side).
z = 0 is the back face of the impeller's hub disc. The motor is behind (-z).
"""
import math

from aicad import Shaft, mm

__main_part__ = None

# --- the impeller (given: about 120mm across, 12 to 16 backward-curved blades)
R_TIP = 60 * mm          # the blades' and discs' outer radius
R_EYE = 30 * mm          # the shroud's inlet eye
R_ROOT = 31 * mm         # where the blades start (the leading edge), just outside the eye
BLADES = 14
BLADE_T = 2 * mm         # a printed blade: five perimeters at 0.4mm
DISC_T = 3 * mm          # the hub disc, z 0..3
BLADE_H = 16 * mm        # the blades' axial height, z 3..19
SHROUD_T = 2.5 * mm      # the front shroud, z 19..21.5
BETA_IN = 25.0           # blade angle at the leading edge, from the tangent (deg)
BETA_OUT = 40.0          # at the tip (deg): backward-curved, under 90
HUB_R = 11 * mm          # the hub boss
HUB_H = 15 * mm          # z 0..15

# --- the shaft (assumed: a 42BLF-class BLDC's Ø5 shaft with a 0.5mm flat)
SHAFT_5D = Shaft(name="BLDC_5_D", d=5 * mm, flat=4.5 * mm,
                 source="42BLF01-class 24V BLDC, Ø5 shaft with a flat, 4.5mm across it (typical; check your motor)")

# --- the housing
WALL = 3 * mm
Z_BACK_OUT = -8 * mm     # the back wall's outer face: the motor's flange face
Z_BACK_IN = -4 * mm      # its inner face: 4mm behind the hub disc
Z_SPLIT = 16 * mm        # the two halves meet here
Z_FRONT_IN = 36 * mm     # the cavity is 40mm wide axially: the outlet's 40 x 40
Z_FRONT_OUT = 39 * mm
R_CUT = 64 * mm          # the scroll's start radius at the tongue: 4mm clear of the tips
VOLUTE_GROW = 40 * mm    # the scroll's radius grows 40mm round the turn: the outlet's 40mm
TONGUE_R = 3 * mm        # the cut-off's nose radius
OUTLET_L = 90 * mm       # the outlet duct runs +y to here
FLANGE_T = 8 * mm


def tongue():
    """The cut-off: its nose circle's centre (x, y) in mm and the angle (deg) where it meets the scroll."""
    rc, rho = R_CUT.to(mm), TONGUE_R.to(mm)
    cx = rc - rho                      # tangent to the duct's inner wall x = rc
    cy = math.sqrt((rc + rho) ** 2 - cx ** 2)   # tangent to the circle r = rc
    return cx, cy, math.degrees(math.atan2(cy, cx))


def scroll_r(phi_deg, extra=0.0):
    """The scroll's radius (mm) at angle phi (deg, from +x counterclockwise), from the tongue to 360."""
    _, _, phi_t = tongue()
    return R_CUT.to(mm) + VOLUTE_GROW.to(mm) * (phi_deg - phi_t) / (360.0 - phi_t) + extra
