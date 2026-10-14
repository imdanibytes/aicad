"""Layout of the CoreXY printer (mm, floats). World: x right, y back, z up; z = 0 is the floor under the bottom frame
beams, x = 0 and y = 0 the centre of the print area (the nozzle's coordinates).

The belts. Both are GT2 6mm, each in its own horizontal plane (Z1 low, Z2 10mm above), every span parallel to a rail
and neither belt crossing itself. gy is the Y gantry's reference: the shared left idler axle's y; the nozzle is D_N in
front of it. Neither motor owns an axis: A turns with x - y, B with x + y.
  belt 1 (motor A, back left, Z1): clamp left -> G_L (F695 stack, on its back, cw) -> north up the left -> A (pulley,
        180deg ccw) -> south down the far left -> F_L (ccw) -> east along the front -> F_R (ccw) -> north up the right ->
        G_R (ccw) -> clamp right.
  belt 2 (motor B, back right, Z2): the mirror image: clamp right -> G_R2 (F695 stack, ccw) -> north -> B (180deg cw)
        -> south -> F_R2 (cw) -> west along the front -> F_L2 (cw) -> north -> G_L2 (cw) -> clamp left.
"""
from aicad.parts import Pulley

BELT_T = 20.0  # N: the belts' working tension (2.1 x Gates' minimum running 9.34N; over it by the drives' peak belt pull, 6.45N at 5000mm/s^2: 13.5N left on the slack span)
R = Pulley(20).spec.pd.value / 2  # the 20T's pitch radius, 6.366mm
RB = 6.88  # the pitch radius a belt takes on its back on an F695 stack (calibrated to belt_ok's span angle)

# the frame
H = 430.0  # top of the top beams
FX = 208.0  # the side beams' centres: x = +-FX
FYF, FYB = -150.0, 243.0  # the front and back beams' centres
BEAM = 20.0

# the XY plane
XG = 160.0  # the gantry idlers' axles: x = +-XG
XM = XG + RB + R  # the motors', and the front outer idlers', columns: x = +-XM
YF, YB = -109.0, 208.0  # the front idlers' y, the motors' y
GMIN, GMAX = -64.0, 156.0  # the gantry reference's travel: the nozzle y -110 .. 110
D_N = 46.0  # the nozzle's y is gy - D_N
Z1 = H + 32.0  # belt 1's plane: the gantry blocks' idlers stand on the axles' 6mm feet, which stand on the blocks' plates (H + 21.5)
DZ = 10.0
Z2 = Z1 + DZ
GR = R + RB  # the right idlers' y offset from gy

# the rails on top of the side beams
RAIL_Y = 300.0
Y_CARRIAGE_TOP = H + 13.0  # MGN12H's mounting face over a rail on a beam's top

# the X beam, on the gantry
XB_Z = H + 11.5  # its centre
XB_HALF = 140.0  # it runs x = +-XB_HALF
X_RAIL_Z = H + 7.5  # its rail's centre on its front face

# the hot end
NOZZLE_Z = H - 40.5  # the nozzle's tip, the bed's top at its highest


def wraps(gy: float) -> dict:
    """Every wrap's (x, y), for the gantry reference gy."""
    return {
        "G_L": (-XG, gy), "G_L2": (-XG, gy), "G_R": (XG, gy - GR), "G_R2": (XG, gy + GR),
        "A": (-XM, YB), "B": (XM, YB),
        "F_L": (-XM, YF), "F_R": (XG, YF), "F_R2": (XM, YF), "F_L2": (-XG, YF),
    }


def belt_lines(gy: float) -> tuple:
    """The two belts' clamp lines (y) at the toolhead."""
    return gy - RB, gy + R


# the bed and its Z units (three: the front posts' inner faces and the back mid post's front face)
BED_T = 6.0
BED_TOP = NOZZLE_Z - 0.5  # the bed's top, at its highest: 0.5mm under the nozzle's tip (travel 250 reaches 250.5 under it)
CARR_T = 6.0  # the carrier plate under the bed
CARR_TOP = BED_TOP - BED_T
CARR_BOT = CARR_TOP - CARR_T
FLANGE_H = 52.0  # the carrier's vertical flange against the carriage, hanging from the plate's top
Z_CH = CARR_TOP - 26.0  # the Z carriage's centre at the highest
Z_TRAVEL = 250.0
ZSX, ZSY = 16.0, 34.0  # a Z screw's distance out from the post's face and along it
Z_RAIL0, Z_RAIL_LEN = 76.0, 310.0  # the Z rails' foot and length
Z_MOTOR_FACE = 62.0  # the Z motors' faces (their plates' undersides)
Z_UNITS = {  # name: the post face's centre (x, y) and the direction the face looks (the unit's local +x)
    "l": ((-FX + 10, FYF), (1, 0)),
    "r": ((FX - 10, FYF), (-1, 0)),
    "b": ((0.0, FYB - 10), (0, -1)),
}


def z_nut(name: str) -> tuple:
    """A Z screw's (x, y) in the world: ZSX out from the post's face and ZSY along it (local +y is the face's left)."""
    (fx, fy), (nx, ny) = Z_UNITS[name]
    ux, uy = -ny, nx  # local +y in the world: the face's normal turned +90deg
    sign = 1 if name != "r" else -1  # the right unit's screw sits toward the +y interior too
    return fx + nx * ZSX + ux * ZSY * sign, fy + ny * ZSX + uy * ZSY * sign

BED_CABLE_X, BED_CABLE_Y = -30.0, 214.0  # the bed cable's vertical line, on the carrier's back tongue and the back bottom beam
