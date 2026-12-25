"""Dimensions the head's parts share (mm), in the engine's axes (the head is placed at the engine's origin).

The head's section across x, from its face (HEAD_Z) up: the chambers in the face; the ports, their throats over the
valves' seats and the water galleries in its lower half; the valley floor (FLOOR_Z) where the buckets' bores and
the head bolts' pockets open; the cam saddles from the floor to the cam axes (CAM_Z, the caps' joint face); and the
rails round the valley up to the cam cover's face (TOP_Z)."""
import math

from model.dims import BLOCK_FRONT, BLOCK_REAR, HEAD_Z, ROOF_H

HEAD_FRONT = BLOCK_FRONT   # -188: the head's ends are the block's
HEAD_REAR = BLOCK_REAR
TOP_Z = 345.0           # the cam cover's face: 10mm over the camshafts' journals (Ø26 on CAM_Z 322), so the front
# wall holds the shafts round, under the cover's gasket
FLOOR_Z = 293.0         # the valley's floor: the lobes' circles (26mm radius) pass it by 2.6mm
# the outside, a section across x: (y, z) on the +y side, mirrored. The manifolds' faces (z 199 to 270, machined
# square: the intake's mouths reach 260.4), then out under the rails, clear of the injectors' tunnels, and on out to
# the top, where the mould parts: everything outside, the cam cover's lugs too, is drawn down from it, narrower toward
# the face
MANIFOLD_Y = 62.0       # the manifolds' faces, each side
MANIFOLD_TOP = 270.0    # their top edge
OUTLINE = ((MANIFOLD_Y, HEAD_Z), (MANIFOLD_Y, MANIFOLD_TOP), (88.8, 281.0), (93.5, TOP_Z))
VALLEY_Y = 86.0         # the valley's half width at the top (drafted 1.5deg narrower toward its floor)
VALLEY_X = 183.0        # its ends: the front and rear walls 5mm thick
VALLEY_DRAFT = 1.5      # deg
FILLET = 4.0            # the casting's inside corners
VALLEY_CORNER = 8.0     # the valley's plan corners: over the floor's fillet once drafted 37mm down
# the cam saddles (and their caps and journals) along x: (middle, width) at each main; the end ones' 19mm reach
# from the end walls (into which their saddles run on), the others' 18mm leave 1.25mm to the buckets' bores beside
SADDLES = ((-172.5, 19.0), (-86.0, 18.0), (0.0, 18.0), (86.0, 18.0), (172.5, 19.0))
SADDLE_HALF = 22.0      # its half width across, about the cam's axis
CAP_H = 20.0            # a cam cap over the joint face
CAP_BOLT_DY = 17.5      # the cap bolts either side of the cam's axis: their shanks 1.5mm clear of the journal (Ø26)
CAP_BOLT = 35.0         # ISO 4017 M6 x 35: 20 through the cap, 15 into the saddle (2.5d in aluminium)
CAP_TAP_DEPTH = 18.0
CAP_TAP_THREAD = 15.0
PLUG_TOWER_R = 16.0     # the spark plug's tower round its well, from the floor to the top (sealed by the cover)
PLUG_WELL = 24.0        # the well (the plug's 16mm hex and its socket)
PLUG_REACH = 19.0       # the plug's thread: M14x1.25, 19mm reach (its shell's seat to its end)
PLUG_GASKET = 1.5       # the plug's captive gasket, crushed: the shell's seat stands this far over the head's
PLUG_THREAD = "M14x1.25"
PLUG_SEAT_Z = HEAD_Z + ROOF_H + PLUG_REACH - PLUG_GASKET  # the head's seat: the shell's end flush with the ridge
PLUG_BOSS = PLUG_SEAT_Z - HEAD_Z - ROOF_H   # 17.5: the head's thread, its seat to the ridge
HEAD_BOLT_SEAT = 279.0  # the head bolts' heads seat here, in pockets from the floor
HEAD_BOLT_POCKET = 20.0
HEAD_BOLT = 100.0       # ISO 4014 M10 x 100 (10.9): 80.7 through the head and gasket, 19.3 (1.9d) in the block
HEAD_TAP_DEPTH = 28.0   # the block's deck tapped for them
HEAD_TAP_THREAD = 24.0
# the ports (cored): each a round tube from its valve's seat up the valve's axis (the throat), bent at PORT_S by a
# PORT_BEND radius, and straight out to the side rising RUNNER_RISE (the runner)
PORT_S = 24.0           # the throat's and the runner's lines meet on the valve's axis here
PORT_BEND = 20.0        # the bend's centreline radius
RUNNER_RISE = 24.0      # deg over the horizontal, outward
PORT_D = {"intake": 27.0, "exhaust": 23.0}
# the water galleries along x (drilled from an end, the coolant's outlet or a plug there), fed by the block's transfer
# holes through the gasket and the head's face
WATER_Y = 46.0
WATER_Z = 209.0
WATER_D = 12.0
WATER_END = 152.0       # each gallery runs from its end face to here: the intake's from the front (the coolant's
# outlet), the exhaust's from the rear, each clear of the dowel on its side
TRANSFER = 10.0
TRANSFER_Y = 48.0       # the block's transfer holes' (model/block/dims.py)
# the oil: a riser straight up from the face, a cross drilling in from the side (plugged there) through the gallery
# to the riser's top, the gallery along under the cam's journals (drilled from its end, plugged), a feed up from it to
# each journal
OIL_RISER = ((180.0, 45.8), (-180.0, -45.8))   # (x, y) at the face: the intake's at the rear, the exhaust's at the front
OIL_D = 8.0
OIL_PLUG = "DIN 908 M10x1"  # the galleries' end mouths' and the cross drillings' side mouths' plugs
OIL_RING_R = 7.0        # their sealing rings' (DIN 7603 A 10x14x1)
OIL_DY = 18.0           # each gallery outward of its cam's axis (clear of the buckets' bores)
OIL_END = 175.0         # each gallery runs from its end face past the far journal to here
OIL_Z = 288.0           # and its height, under the valley's floor
FEED_D = 5.0


def oil_side_y() -> float:
    """The seat (y, the +y side's) milled for the plugs of the cross drillings' side mouths: the side face's at the
    sealing ring's foot, where the head is narrowest, so the ring bears all round."""
    (y0, z0), (y1, z1) = OUTLINE[2], OUTLINE[3]
    return y0 + (y1 - y0) * (OIL_Z - OIL_RING_R - z0) / (z1 - z0)


# --- the manifolds' faces: the port mouths, the bolts ------------------------------------------------------------
def port_mouth(side: int) -> tuple:
    """`(y, z)`: where a side's ports' centrelines (side +1 the intake) come out of the manifold face."""
    from model.dims import valve_line
    (y0, z0), (uy, uz) = valve_line(side)
    a = math.radians(RUNNER_RISE)
    cy, cz = y0 + PORT_S * uy, z0 + PORT_S * uz     # the throat's and the runner's lines meet here
    run = (MANIFOLD_Y - side * cy) / math.cos(a)
    return side * MANIFOLD_Y, cz + run * math.sin(a)


def manifold_bolts(side: int) -> tuple:
    """`((x, z), ...)`: a manifold's five M8s in the head's face: three at the mouths' height in the gaps between
    the cylinders' windows, two at the ends lower down (clear of the oil risers, the water galleries and the windows'
    rounded ends)."""
    _, z = port_mouth(side)
    return ((-86.0, z), (0.0, z), (86.0, z), (-170.0, 222.0), (170.0, 222.0))


MANIFOLD_TAP_DEPTH = 22.0  # the manifolds' M8 taps in the head's faces, drilled this deep
MANIFOLD_TAP_THREAD = 20.0  # 2.5d in aluminium (the intake's M8 x 35 engages all 20)
# the cam cover's lugs, cast on the head's outside under its top face, each tapped M6 from the top
COVER_LUG_Y = 102.5     # their axes, each side (the bolt's hex head clear of the cover's side by 1.2mm)
COVER_LUG_R = 12.0      # (1.5mm into the wall at the top and at the foot, drafted)
COVER_LUG_H = 26.0      # down from the top face
COVER_LUG_X = (-150.0, -50.0, 50.0, 150.0)
COVER_TAP_DEPTH = 18.0
COVER_TAP_THREAD = 15.0
