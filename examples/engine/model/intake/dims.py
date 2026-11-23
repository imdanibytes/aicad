"""Dimensions the intake's parts share (mm), in the engine's axes.

The air's path: the throttle body's inlet (its bore Ø50, the butterfly drawn wide open) -> the plenum along x on the
intake side -> four runners up out of its top, over and in to the head -> each runner's port block, a cored chamber
the width of its cylinder's two ports -> the gasket's window -> the head's two ports -> the two intake valves. Each
port block carries its injector's boss in its roof: the injector's twin sprays aimed down the two ports at the backs
of the valves' heads, from its tip in the boss (`tip`, `injector_axis`, the sprays' check: `model/breathing.py`). The
fuel rail stands over the four injectors' tops on two posts cast on the flange.
"""
import math

from model.dims import CYL_X, valve_point
from model.head.dims import MANIFOLD_Y, port_mouth

# --- the flange and its gasket on the head's face -------------------------------------------------------------------
GASKET_T = 1.0          # the gasket, compressed: a steel core faced with elastomer-bonded fibre (the makers' 1mm)
FLANGE_BACK = MANIFOLD_Y + GASKET_T   # 63: the flange's face on the gasket
FLANGE_T = 14.0
FLANGE_FRONT = FLANGE_BACK + FLANGE_T  # 77: where the bolts' heads seat
FLANGE_X = 182.0        # the flange's ends either side (the head's face runs to 188)
FLANGE_Z = (212.0, 268.0)  # its bottom and top edges (the head's face: 199 to 270)
MOUTH_Z = port_mouth(1)[1]   # 245.6: the head's intake ports' centres in its face
WINDOW = (62.5, 36.0)   # each cylinder's window (a slot round its two ports' mouths: 2 x 17.25 + 27 across and 1mm,
# the mouths' ellipses 29.6 high in the face), on the mouths' centres
WINDOW_Z = MOUTH_Z
BLOCK_END = 110.0       # the port blocks run out from the flange to here (y), the runners on from inside them
BLOCK_WALL = 4.0
# --- the runners and the plenum ------------------------------------------------------------------------------------
RUNNER_D = 34.0         # bore (inside its block's 36mm chamber)
RUNNER_WALL = 4.0
RUNNER_START = 96.0     # (y) the runner's bore starts inside its block's chamber
RUNNER_Y = 172.0        # out to here, then down into the plenum's top
RUNNER_BEND = 30.0
PLENUM = (-200.0, 190.0, 136.0, 215.0, 120.0, 206.0)   # its outside: x, x, y, y, z, z (6mm walls, cored; the
# front wall 16mm, the throttle body's pad; the outer (+y) wall 11mm, its top the fuel rail's posts' footing)
PLENUM_WALL = 6.0
PLENUM_FILLET = 8.0
PLENUM_Y = 173.0        # the core's middle across (y) and the throttle's axis: the outer wall thickened outward
THROTTLE_Z = 163.0      # the throttle's bore's axis on the plenum's front wall
# --- the throttle body on the plenum's front wall ------------------------------------------------------------------
PAD_T = 16.0            # the plenum's front wall: the throttle body's pad, machined flat
THROTTLE_BACK = PLENUM[0]           # -200: the throttle body's flange on the pad
THROTTLE_FLANGE_T = 12.0
THROTTLE_BODY_D = 66.0
THROTTLE_BORE = 50.0
THROTTLE_LEN = 60.0     # the body's barrel, past its flange
THROTTLE_FRONT = THROTTLE_BACK - THROTTLE_FLANGE_T - THROTTLE_LEN   # -272: the inlet's face
SHAFT_X = THROTTLE_BACK - THROTTLE_FLANGE_T - THROTTLE_LEN / 2       # -242: the butterfly's shaft (along y)
SHAFT_D = 8.0
PLATE_T = 2.0
PLATE_GAP = 0.1         # the butterfly's edge clear of the bore when shut (radially)
THROTTLE_BOLTS = ((PLENUM_Y - 31.0, THROTTLE_Z - 31.0), (PLENUM_Y + 31.0, THROTTLE_Z - 31.0),
                  (PLENUM_Y + 31.0, THROTTLE_Z + 31.0), (PLENUM_Y - 31.0, THROTTLE_Z + 31.0))   # (y, z), M6: the hex heads clear of the barrel's root fillet
THROTTLE_BOLT = 25.0    # ISO 4017 M6 x 25: the flange's 12, 13 into the pad's tap (2d in aluminium)
# --- the injectors and the fuel rail -------------------------------------------------------------------------------
TIP = (122.0, 297.0)    # (y, z): each injector's tip, at its cylinder's x: its sprays' line passes 3.3mm inside the
# port's wall round its bend and 9.4mm under the head's shoulder (searched; checked in `model/breathing.py`)
AIM_S = 2.0             # the sprays aim at each intake valve's head, this far up its axis from its face (its back)
INJECTOR_L = 49.0       # the injector, its tip to its top (the rail cup's floor)
BOSS_D = 24.0           # the injector's boss round its Ø14 bore
INJECTOR_BORE = 14.0    # the boss's bore, the lower O-ring's (the makers' standard for EV1/EV14 bodies)
CUP_BORE = 14.0         # the rail cups' bores, the upper O-ring's
CUP_D = 22.0
CUP_DEPTH = 16.0        # the cup's bore, from its mouth up; the injector's top 2mm short of its floor
RAIL_D = 20.0           # the rail's tube (8mm bore), along x over the cups
RAIL_BORE = 8.0
RAIL_X = (-170.0, 175.0)
POST_X = (-102.0, 102.0)  # the rail's two posts, cast on the plenum's outer edge between the runners, straight up
# to its lugs: off the flange's middle bolts' lines (x +-86, out along +y from their heads) and past their sockets'
# reach (y 192), so each bolt and its socket come straight out (the posts at y 200: `model/intake/manifold.py`)
POST_D = 16.0
RAIL_BOLT = 20.0        # ISO 4017 M6 x 20 through each lug (8), 12 into its post's tap (2d in aluminium)
LUG_T = 8.0
FUEL_PRESSURE = 3.0     # bar: the rail's (gauge, port injection, a returnless rail's regulator in the tank)
MANIFOLD_VACUUM = 1.0   # bar: the most the intake's pressure stands below the air's (closed throttle, overrun)
FLANGE_BOLT = 35.0      # ISO 4017 M8 x 35: the flange's 14, the gasket's 1, 20 into the head (2.5d in aluminium)
FLANGE_TORQUE = 20.0    # N m: the flange's M8s (8.8, into aluminium; assumed, a maker's figure governs)


def unit(v):
    n = math.sqrt(sum(c * c for c in v))
    return tuple(c / n for c in v)


def tip(cyl: int) -> tuple:
    """Cylinder `cyl`'s (0 to 3) injector tip (engine axes)."""
    return CYL_X[cyl], TIP[0], TIP[1]


def aim(cyl: int, k: int) -> tuple:
    """Where cylinder `cyl`'s spray k (0 the front valve, 1 the rear) aims: the back of its intake valve's head."""
    return valve_point(cyl, k, 1, AIM_S)


def injector_axis() -> tuple:
    """The injectors' axis, up from the tip toward the rail (the same for all four): from the middle of the two
    sprays' aims to the tip."""
    a, b = aim(0, 0), aim(0, 1)
    mid = tuple((p + q) / 2 for p, q in zip(a, b))
    return unit(tuple(t - m for t, m in zip(tip(0), mid)))


def along(p, d, s):
    return tuple(a + s * b for a, b in zip(p, d))


CUP_FLOOR = INJECTOR_L + 2.0           # along the axis from the tip: the cup's floor (the injector's top 2mm short)
CUP_MOUTH = CUP_FLOOR - CUP_DEPTH
RAIL_S = CUP_FLOOR + RAIL_D / 2 - 3.0   # the rail's axis, along the injectors' axis (the tube 3mm into the cups)
BOSS_FACE = 14.0        # the boss's face, along the axis from the tip (its bore Ø14 from there down past the tip)
TUNNEL = (24.0, 8.0)    # the sprays' tunnel from the tip down into the port block's chamber: a slot (x, across)
TUNNEL_WALL = 4.0
TUNNEL_L = 60.0


def rail_axis_yz() -> tuple:
    """The rail's axis (y, z): RAIL_S up the injectors' axis from their tips."""
    a = injector_axis()
    return TIP[0] + RAIL_S * a[1], TIP[1] + RAIL_S * a[2]


def mouths(cyl: int) -> list:
    """The two port mouths' centres (x, z) of cylinder `cyl` in the head's face."""
    return [(CYL_X[cyl] + dx, MOUTH_Z) for dx in (-17.25, 17.25)]
