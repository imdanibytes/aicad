"""Dimensions the block's parts share (mm), in the engine's axes (the block is placed at the engine's origin)."""

import math

from aicad import Tolerance, mm
from aicad.kits import mech
from model.dims import (
    BLOCK_FRONT,
    BLOCK_REAR,
    BORE,
    BULKHEAD_W,
    DECK_Z,
    GRADES,
    MAIN_BORE,
    MAIN_D,
    MAIN_SHELL_W,
    MAIN_WALL,
    MAIN_X,
    SUMP_Z,
)

# the outside, a section across x: (y, z) on the +y side, mirrored; every cast wall drafted 1.2deg or more away from
# its parting lines (the crank's axis, z 0, for the skirt; the shoulder, z 85, for the barrel)
OUTLINE = ((90.5, SUMP_Z), (92.5, 0.0), (91.5, 45.0), (60.0, 85.0), (57.5, DECK_Z))

# the crankcase bays between the bulkheads, a section across x: (y, z) on the +y side (cored)
BAY = ((84.0, SUMP_Z), (84.0, 40.0), (62.0, 75.0), (45.0, 88.0))
BAY_TOP = 88.0          # the bays' roof: the bores open into it
BORE_BOTTOM = 64.0      # the bores run on down through the bulkheads' tops to here (the skirts at BDC reach 68)
BAYS = tuple((MAIN_X[i] + BULKHEAD_W / 2, MAIN_X[i + 1] - BULKHEAD_W / 2) for i in range(len(MAIN_X) - 1))
END_BULKHEADS = ((BLOCK_FRONT, MAIN_X[0] + BULKHEAD_W / 2), (MAIN_X[-1] - BULKHEAD_W / 2, BLOCK_REAR))

# the bores' barrels and the water jacket round them (cored: closed deck)
BORE_WALL = 5.5         # the barrel's wall round each bore
JACKET = 6.5            # the jacket's width round the barrels
BARREL_R = BORE / 2 + BORE_WALL          # 44.75: siamese (the barrels overlap between cylinders)
JACKET_R = BARREL_R + JACKET             # 51.25
DECK_T = 8.3            # the deck's thickness over the jacket
JACKET_TOP = DECK_Z - DECK_T             # 190
JACKET_BOTTOM = 110.0
TRANSFER = 10.0         # the coolant transfer holes through the deck (to the head's jacket)
TRANSFER_Y = (BARREL_R + JACKET_R) / 2   # 48: in the jacket's middle
CORE_PLUG_D = 32.0      # the core plug holes (the jacket core's prints), on the exhaust side
CORE_PLUG_X = (-86.0, 0.0, 86.0)
CORE_PLUG_Z = 150.0

# the main caps and their bolts
CAP_SEAT_Y = 48.0       # the cap's register, each side of the middle
CAP_H = 50.0            # the cap's depth under the joint (z 0): 24mm under the bore, the depth the plane-stress read
#                         of the grown cap asks for at margin 3 (40 left 13mm: a solid cap reached a margin of 2.1)
CAP_BOLT_Y = 38.0       # the cap bolts each side of the middle
CAP_SPOT = 2.0          # the rear cap's bolts' spot faces, up into its foot: their heads (6.4mm) end at z -54.4, clear
#                         of the sump's face (z -55), its gasket and its rear flange under that cap
CAP_BOLT = 70.0         # ISO 4017 M10 x 70: 50 through the cap, 20 (2d in grey iron) into the bulkhead's tap (the
#                         rear cap's 48 and 22)
CAP_TAP_DEPTH = 26.0
CAP_TAP_THREAD = 23.0   # past the bolt's 22, 3mm (2P) of drill run-out under it


def cap_x(i: int) -> float:
    """Main cap i's middle along x: on its main, but the end caps on their wider end bulkheads."""
    if i == 0:
        return (END_BULKHEADS[0][0] + END_BULKHEADS[0][1]) / 2
    if i == len(MAIN_X) - 1:
        return (END_BULKHEADS[1][0] + END_BULKHEADS[1][1]) / 2
    return MAIN_X[i]


def cap_width(i: int) -> float:
    return END_BULKHEADS[0][1] - END_BULKHEADS[0][0] if i in (0, len(MAIN_X) - 1) else BULKHEAD_W


# the oil gallery: a boss cast along the exhaust side's shoulder, drilled from the front, plugged at both ends; high
# enough that each feed, radial from its main bore, passes over the cap bolts' taps. The boss stands on the skirt's
# corner (z 45) and goes straight up from it (its outside milled flat for the switch's seat), its top sloping up into
# the barrel's wall, so a mould drawn up along +z leaves it with nothing overhanging
GALLERY_Y = -77.0
GALLERY_Z = 76.0
GALLERY_D = 11.0
SWITCH_FACE = -91.5     # the boss's outside (its side 3): over the skirt's corner, milled flat for the switch's seat
GALLERY_BOSS = ((SWITCH_FACE, 45.0), (-58.0, 85.0), (-57.0, 115.0), (SWITCH_FACE, 92.0))
GALLERY_BOSS_TOP = 2    # the boss's side sloping up into the barrel
GALLERY_BOSS_FACE = 3   # its outside
# the water pump's lug: the pump's flange reaches past the block's side, so its outer bolt (PUMP_BOLTS) is tapped into
# a lug standing on the gallery's boss at the front, its outside rising from the boss's outside edge (no corner there),
# drafted 1deg for the same mould drawn up along +z
PUMP_LUG = ((-50.0, 88.0), (-50.0, 119.0), (-91.0, 119.0), (SWITCH_FACE, 92.0))
PUMP_LUG_DRAFT = 1.0
PUMP_LUG_FILLET = 3.0   # its heel on the boss: under the boss's own 4mm root, which it runs down into
PUMP_LUG_L = 24.0       # back from the front face: the bolt's tap (15 deep) and 9 behind it
GALLERY_PLUG = "DIN 908 M14x1.5"
FEED_D = 7.0            # the feeds from the gallery to each main bore's crown (the upper shell's oil hole), each
# drilled from outside, down through the gallery's boss and the gallery (`feed_line`): nothing but a short drill gets in
# from the bore. Its mouth is plugged as the risers' cross drillings' are, on a seat milled square to it
FEED_PLUG = "DIN 908 M10x1"
FEED_SEAT_D = 16.0      # the seat's: the plug's 14 collar and its ring, 1 a side
FEED_LEAN = 4.0         # the end mains' feeds lean this far along x, toward the middle, by the gallery: 4mm and more of
# metal to the risers' cross drillings beside them, 3 to the end bays
# the head's oil: from the gallery a cross drilling at each end of the block (in from the boss's face, plugged there,
# through the gallery) to a riser up through the deck under the gasket's hole and the head's riser
RISERS = ((-180.0, -45.8), (180.0, 45.8))  # (x, y): model/head/dims.py OIL_RISER
RISER_Z = 72.0          # the cross drillings' height (into the gallery's 70.5 to 81.5, under the end feeds' mouths)
RISER_D = 8.0
RISER_PLUG = "DIN 908 M10x1"
JACKET_INLET = (-34.0, 150.0, 14.0, 24.0)  # the water pump's outlet into the jacket: (y, z), diameter, depth
SWITCH_X = 140.0        # the oil pressure switch, into the gallery boss, its hex clear of main 5's feed plug
SWITCH_THREAD = "M12x1.5"



def feed_line(i: int) -> tuple:
    """Main `i`'s oil feed: `(seat, out, length)`, its plug's seat's middle, the way out along it (a unit vector) and
    the seat's distance from the bore's crown. The seat is as far out as leaves its whole circle in the boss's
    face."""
    x = MAIN_X[i]
    lean = FEED_LEAN if i == 0 else -FEED_LEAN if i == len(MAIN_X) - 1 else 0.0
    z0 = MAIN_BORE / 2
    way = (lean, GALLERY_Y, GALLERY_Z - z0)
    out = tuple(c / math.hypot(*way) for c in way)
    length = (SWITCH_FACE + FEED_SEAT_D / 2 * math.sqrt(1 - out[1] ** 2) + 0.2) / out[1]
    return (x + length * out[0], length * out[1], z0 + length * out[2]), out, length


# the head's dowels in the deck (ISO 2338 10 m6), outside the jacket
DOWEL = "ISO 2338 10 m6"
DOWEL_LEN = 20.0
DOWEL_HOLE = 12.0       # how deep each goes into the deck
DOWELS = ((-168.0, -50.0), (168.0, 50.0))

# the engine mounts' bosses (model/mounts), one each side on the skirt at main 2's bulkhead, under the crank's axis
# (in the skirt's half of the mould: drawn down from the axis, drafted, but its top MOUNT_BOSS_TOP over the axis, drawn
# up with the barrel's); each face milled flat, square to y, and tapped for its bracket's two M10s
MOUNT_X = -86.0          # main 2's bulkhead
MOUNT_BOSS_W = 60.0      # along x: the mount bracket's thickness (model/mounts/dims.py)
MOUNT_BOSS_Y = (86.0, 106.0)  # from inside the skirt's wall (its bay at 84) out, before the face is milled
MOUNT_BOSS_Z = (-45.0, 0.0)   # from the crank's axis down
MOUNT_BOSS_TOP = 6.0     # and on up over it: a fillet along the boss's root ending on the skirt's crease at the axis
# failed (OCCT-782)
MOUNT_BOSS_DRAFT = 1.5   # deg, each way from the crank's axis, where the mould parts
MOUNT_FACE_Y = 104.0     # the milled face
MOUNT_BOLT_Z = (-35.0, -10.0)  # its two M10 taps
MOUNT_TAP_DEPTH = 18.0
MOUNT_TAP_THREAD = 15.0


# the main shells: trimetal, the upper (in the block) grooved with an oil hole and tanged into a notch in its saddle
# (`BlockCasting`), the lower (in the cap) plain; walls
# 0.013 to 0.016 under nominal in three grades, one chosen for each journal and bore grade (mech.PlainBearing)
UPPER = mech.BearingShellSpec(MAIN_D * mm, MAIN_SHELL_W * mm, MAIN_WALL * mm,
                              wall_tol=Tolerance(-0.013 * mm, -0.016 * mm), wall_grades=GRADES,
                              lining="cupb24sn4", groove=4 * mm, oil_hole=5 * mm, tang=True)
LOWER = UPPER.plain()
# the thrust washers either side of main 3's bulkhead: half rings in the block's half, 2.45mm (0/-0.03)
THRUST = mech.ThrustSpec(54 * mm, 84 * mm, 2.45 * mm, thickness_tol=Tolerance(0 * mm, -0.03 * mm), lining="cupb24sn4")
