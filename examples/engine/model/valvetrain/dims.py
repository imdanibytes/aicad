"""Dimensions the valvetrain's parts share (mm): the cams' lift curves and timing, the follower train stacked along
each valve's axis, the spring, and the camshafts' layout.

Along a valve's axis, s runs from its face (in the roof's plane, s 0) up toward its cam: the camshaft's axis at
`cam_s(side)` (model/dims.py); the bucket's face, where it meets the base circle, its lash and the base circle's
radius under that; the valve's tip under the bucket's crown; the retainer's flange and the spring's top under the
tip; the spring's seat (the head's spring pocket's floor) its installed length under that.

The lift curves and the timing are this engine's own design, chosen within the usual range of a 2000s 1.6 litre
twin-cam's (from memory of the class, no maker's figures): about 8.5mm of valve lift on the intake and 8mm on the
exhaust, about 205deg of crank at 1mm of valve lift and 250deg at 0.05mm (the ramps included), the intake's
centre line 105deg after top dead centre and the exhaust's 108deg before it, so the valves overlap about the
intake stroke's top dead centre."""
from aicad import deg, mm
from aicad.kits import mech
from model.dims import CYL_X, FIRE_ANGLE, cam_s, valve_x
from model.head.dims import SADDLES

# --- the cams ------------------------------------------------------------------------------------------------------
BASE = 18.0             # the base circle's radius (both cams)
INTAKE_LASH = 0.20      # the valve clearance, cold (the bucket's shim sets it)
EXHAUST_LASH = 0.30
# the lobe's lift is the valve's and the lash: 8.5 and 8.0mm at the valve; durations in cam degrees at the lobe's
# lift for 1mm at the valve (crank: twice); a constant-velocity ramp each side takes up the lash
INTAKE_CURVE = mech.LiftCurve(BASE * mm, 8.7 * mm, 104 * deg, at=1.2 * mm, ramp=(0.30 * mm, 12 * deg))
EXHAUST_CURVE = mech.LiftCurve(BASE * mm, 8.3 * mm, 102 * deg, at=1.3 * mm, ramp=(0.40 * mm, 14 * deg))
INTAKE_PEAK = 105.0     # the intake's full lift: crank degrees after the intake stroke's top dead centre
EXHAUST_PEAK = 108.0    # the exhaust's: before it
LOBE_W = 14.0           # each lobe's width along the shaft

# the drives' timing: the cam turns half the crank's angle (ratio 0.5); each lobe's phase is half its cylinder's
# firing angle, so `timing` puts cylinder 1's lobes' noses where the peaks say (the intake stroke starts at crank
# 360 for cylinder 1: its nose at crank 360 + 105, the exhaust's at 360 - 108)
CAM_RATIO = 0.5  # the cam's turn per crank degree: the drives' ties (`parts/engine.py`), the head's trains' poses
INTAKE_TIMING = -0.5 * (360.0 + INTAKE_PEAK) + 360.0     # 127.5deg (cam)
EXHAUST_TIMING = -0.5 * (360.0 - EXHAUST_PEAK)           # -126deg


def phase(cyl: int) -> float:
    """A lobe's phase (cam deg) on cylinder `cyl` (0 to 3): half its firing angle."""
    return 0.5 * FIRE_ANGLE[cyl + 1]


# --- the camshafts -------------------------------------------------------------------------------------------------
CAM_FRONT = -226.0      # the shafts' front ends (x): through the head's front wall, the cam pulleys bolted on
CAM_LENGTH = 408.0      # to x 182, the rear journal's end, 1mm short of its bore's blind end
CAM_CORE_D = 23.0
JOURNAL_D = 26.0        # the journals (e7) in the head's and caps' bores (H7, line bored): plain aluminium bearings
JOURNAL_FIT = ("e7", "H7")  # 0.040 to 0.082mm of oil clearance at 26 (the makers' 0.035 to 0.07 new, 0.1 worn)
CAM_CLEARANCE = (0.0013, 0.0033)  # a cam journal's oil clearance band in a bare aluminium bore, as a share of d: 0.034
# to 0.086mm at 26 (typical, from memory of the makers' service limits: lightly loaded, it runs looser than a crank's)

# --- the follower train (a bucket tappet with its shim in its crown, the valve, the retainer and two collets) ------
BUCKET_D = 31.0
BUCKET_H = 26.0
BUCKET_CROWN = 4.0      # the crown and its shim: the valve's tip under it
BUCKET_WALL = 1.5
BUCKET_FIT = ("f7", "H7")
RETAINER_D = 24.0
RETAINER_TOP = 1.5      # the retainer's top under the valve's tip
RETAINER_FLANGE = 2.5   # its flange, the spring's seat on its underside
RETAINER_H = 7.0
COLLET_L = 7.0          # the collets' length, from RETAINER_TOP down; they sit in the stem's groove
COLLET_GROOVE_D = 4.5   # the stem's groove under them
COLLET_TOP_D = 8.6      # their cone, outside: wide at the top, wedged into the retainer by the spring
COLLET_BOTTOM_D = 7.0
STEM_FIT = {"intake": "e7", "exhaust": "d8"}  # in the guides' F8: 0.030 to 0.060, 0.040 to 0.076mm (the makers'
# 0.02 to 0.05 intake, 0.03 to 0.06 exhaust new; the exhaust stem runs hotter and grows more, so a d shaft)
GUIDE_BORE_FIT = "F8"

# the valve spring: a music-wire (EN 10270-1 DH) helix, ground ends; valve springs are oil-tempered Si-Cr (EN 10270-2
# VDSiCr) in practice, which aicad's springs do not list
SPRING = mech.CompressionSpring(3.4 * mm, 21.5 * mm, 5.5, 44 * mm, material="music_wire")
SPRING_INSTALLED = 36.0  # its length with the valve shut

# --- the head's guides, seats and seals (the head's parts, sized for the valves) -----------------------------------
GUIDE_D = 10.0          # the guide's outside (s6 in the head's H7: pressed into the aluminium)
GUIDE_FIT = ("s6", "H7")  # 0.008 to 0.032mm of interference at 10
SEAT_FIT = ("u6", "H7")   # the seat inserts shrunk in harder: u6 in H7
GUIDE_L = 39.0
GUIDE_PROUD = 9.0       # how far it stands up out of the spring pocket's floor
SEAL_D = 12.0
SEAL_H = 8.0
SEAT_INSERT_H = 6.0     # the seat inserts (pressed into the roof): outside each valve's head by 2mm
SEAT_MARGIN = 1.0       # the valve's margin, the insert's bore at the head's diameter
SEAT_FACE = 2.0         # the 45deg seat face's height
THROAT = {"intake": 26.0, "exhaust": 22.0}   # the port's throat over the seat (the seat face's small end)


def lash(side: int) -> float:
    return INTAKE_LASH if side > 0 else EXHAUST_LASH


def face_s(side: int) -> float:
    """The bucket's face along the valve's axis, the valve shut (on the base circle, its lash off it)."""
    return cam_s(side) - BASE - lash(side)


def valve_length(side: int) -> float:
    """The valve, its face to its tip."""
    return face_s(side) - BUCKET_CROWN


def retainer_seat_s(side: int) -> float:
    """The spring's top (the retainer's flange's underside), the valve shut."""
    return face_s(side) - BUCKET_CROWN - RETAINER_TOP - RETAINER_FLANGE


def spring_seat_s(side: int) -> float:
    """The spring's seat: the floor of the head's spring pocket."""
    return retainer_seat_s(side) - SPRING_INSTALLED


def lobe_z(x: float) -> float:
    """A lobe centred at x (the engine's) as the shaft's own z of its near end."""
    return x - CAM_FRONT - LOBE_W / 2


def journals() -> list:
    """`[(z, d, width)]` along the shaft: one in each saddle (model/head/dims.py SADDLES)."""
    return [((x - w / 2 - CAM_FRONT) * mm, JOURNAL_D * mm, w * mm) for x, w in SADDLES]


def lobes(curve) -> list:
    """The eight lobes of a shaft: each cylinder's two valves, at their x, phased by its firing angle."""
    return [mech.Lobe(curve, width=LOBE_W * mm, z=lobe_z(valve_x(i, k)) * mm, phase=phase(i) * deg)
            for i in range(len(CYL_X)) for k in (0, 1)]
