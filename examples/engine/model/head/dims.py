"""Dimensions the head's parts share (mm), in the engine's axes (the head is placed at the engine's origin).

The head's section across x, from its face (HEAD_Z) up: the chambers in the face; the ports, their throats over the
valves' seats and the water galleries in its lower half; the valley floor (FLOOR_Z) where the buckets' bores and
the head bolts' pockets open; the cam saddles from the floor to the cam axes (CAM_Z, the caps' joint face); and the
rails round the valley up to the cam cover's face (TOP_Z)."""
from model.dims import BLOCK_FRONT, BLOCK_REAR, HEAD_Z

HEAD_FRONT = BLOCK_FRONT   # -188: the head's ends are the block's
HEAD_REAR = BLOCK_REAR
TOP_Z = 330.0           # the cam cover's face
FLOOR_Z = 293.0         # the valley's floor: the lobes' circles (26mm radius) pass it by 2.6mm
# the outside, a section across x: (y, z) on the +y side, mirrored. The manifolds' faces (z 199 to 260) drafted
# 1.4deg, then out under the rails to the valley's width; drawn up along +z, the parting at the top
OUTLINE = ((62.0, HEAD_Z), (63.5, 260.0), (93.5, 285.0), (92.0, TOP_Z))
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
CAP_BOLT_DY = 16.0      # the cap bolts either side of the cam's axis
CAP_BOLT = 35.0         # ISO 4017 M6 x 35: 20 through the cap, 15 into the saddle (2.5d in aluminium)
CAP_TAP_DEPTH = 18.0
CAP_TAP_THREAD = 15.0
PLUG_TOWER_R = 16.0     # the spark plug's tower round its well, from the floor to the top (sealed by the cover)
PLUG_WELL = 24.0        # the well (the plug's 16mm hex and its socket)
PLUG_REACH = 19.0       # the plug's thread: M14x1.25, 19mm reach (from its seat to the chamber's ridge)
PLUG_THREAD = "M14x1.25"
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
OIL_RISER = ((180.0, 48.0), (-180.0, -48.0))   # (x, y) at the face: the intake's at the rear, the exhaust's at the front
OIL_D = 8.0
OIL_PLUG = "DIN 908 M10x1"  # the galleries' end mouths' and the cross drillings' side mouths' plugs
OIL_DY = 18.0           # each gallery outward of its cam's axis (clear of the buckets' bores)
OIL_END = 175.0         # each gallery runs from its end face past the far journal to here
OIL_Z = 288.0           # and its height, under the valley's floor
FEED_D = 5.0


def oil_side_y() -> float:
    """The head's side face (y, the +y side's) at the oil galleries' height, where the cross drillings come out."""
    (y0, z0), (y1, z1) = OUTLINE[2], OUTLINE[3]
    return y0 + (y1 - y0) * (OIL_Z - z0) / (z1 - z0)
