"""Dimensions the timing drive's parts share (mm), in the engine's axes.

The cam belt: an HTD 8M belt 25mm wide (`mech.htd8m_belt`), in one plane square to the crank at x -240, round the
crank's 21-tooth sprocket, the tensioner's roller, the two camshafts' 42-tooth pulleys, the water pump's 24-tooth
pulley and a back idler, anticlockwise seen from the rear (+x): a closed loop of 137 teeth (1096mm, a stock length).
Each wheel's face is 28mm (the belt + 3mm, unflanged: Gates Table 23), from the block's side x -226 out to -254; the
rollers' 26mm, from -227 to -253. The covers stand 10mm in front of the wheels, their faces at x -264.5.

Where each wheel stands seen from the front, (y, z) (laid out in the timing spec's search: the crank's wrap 180deg,
10 teeth in mesh; the pump's 97deg, 6 teeth; the loop a stock length with the tensioner at mid-travel)."""
import math

from model.dims import CAM_Z, cam_y

BELT_W = 25.0           # the belt's width
FACE_BACK = -226.0      # the wheels' back faces (the block's side)
FACE = 28.0             # a sprocket's and a pulley's face: the belt + 3mm, unflanged
BELT_X = FACE_BACK - FACE / 2   # -240: the belt's mid-plane
ROLLER_FACE = 26.0      # a roller's face (between the wheels' planes: its bolt's head stays inside the covers)
ROLLER_BACK = BELT_X + ROLLER_FACE / 2   # -227
ROLLER_D = 60.0         # the tensioner's and the idler's rollers (smooth steel, on a 6202 each)
CRANK_TEETH = 21
CAM_TEETH = 42          # 2:1: the cams turn once to the crank's twice
PUMP_TEETH = 24

CRANK = (0.0, 0.0)
INTAKE = (cam_y(1), CAM_Z)
EXHAUST = (cam_y(-1), CAM_Z)
TENSIONER = (46.0, 155.0)   # the tensioner's roller at mid-travel, on the belt's teeth side
PUMP = (-64.0, 145.0)       # the water pump's pulley (model/cooling)
IDLER = (-32.0, 88.0)       # the back idler, on the belt's back

# the tensioner: its roller on an eccentric hub, the hub on a stud into the block's front face; a spring turns the
# eccentric to press the roller into the belt. Drawn at mid-travel; the travel is a slide along the roller's line of
# action (its arc's tangent) over +-6mm (`mech.Slide`: aicad's belt tensioner is a slide, the eccentric's arc
# approximated by its chord: 12mm of a 2 x 8mm eccentric's 16mm). The range takes up the belt's own stretch to its
# working tension (T·L/EA, 1.43mm at 400N on the 1096mm loop) and the frame's give (belt_ok's frame rule): +-4mm
# changed the path by 1.3mm only, the slide running across the belt's bisector
ECCENTRIC = 8.0         # the stud's axis off the roller's
ECC_DIR = (-0.3, -1.0)  # (y, z) from the roller's axis to the stud's: below it, so the roller swings up into the belt
TRAVEL = 6.0            # either way of mid-travel along the line of action
ACTION = (1.0, 0.0)     # (y, z): the line of action, across the belt's span from the crank to the cam
STUD = "ISO 4017 M10"
STUD_TAP = 22.0         # the studs' taps in the block's front face (2.2d in grey iron)
SPACER_D = 22.0         # the studs' spacer sleeves from the block's face to the rollers' hubs
ARM_BACK = 5.0          # the eccentric's arm: a plate behind the roller (x -227 to -222), from its boss out along -y
ARM = ((-1.0, 0.0), 28.0)   # its lug 28mm along -y from the bolt's axis
LUG = (12.0, 12.0, 19.0)    # the lug: 12 x 12 (y, z), from the roller's back face 19mm toward the block
TENSIONER_SPRING_X = -217.0  # the spring's axis (x), under the lug, standing on its post (an M8 bolt in the block)
POST_D = 8.0            # the post: an ISO 4017 M8 bolt's shank, the spring's foot on it
SPRING_LEN = 34.0       # the spring's installed length, from the post's top to the lug's underside


def spring_seat() -> tuple:
    """The tensioner spring's axis (y), its foot (z, on its post's top) and its top (z, the lug's underside)."""
    sy, sz = stud_at(TENSIONER)
    top = sz - LUG[1] / 2 - 0.5   # 0.5 under the lug: the end coil's helix rises past the spring's length
    return sy - ARM[1], top - SPRING_LEN, top


def spring_post() -> tuple:
    """The spring's post's axis (y, z), along x."""
    y, foot, _ = spring_seat()
    return y, foot - POST_D / 2


def stud_at(roller) -> tuple:
    """The stud's axis (y, z) under a tensioner roller at `roller`."""
    n = math.hypot(*ECC_DIR)
    return roller[0] + ECCENTRIC * ECC_DIR[0] / n, roller[1] + ECCENTRIC * ECC_DIR[1] / n


# the covers: two 1.5mm steel plates (upper over the cams, lower over the crank, the tensioner, the idler and the
# pump), each on spacer posts into the head's and the block's front faces and the oil pump's housing
COVER_T = 1.5
COVER_BACK = -264.5     # the plates' back faces: 10.5mm in front of the wheels' fronts (the studs' heads at -259.4)
COVER_SPLIT = 230.0     # the two covers meet along z 230
CRANK_HOLE = 60.0       # the lower cover's hole round the crank pulley's hub (Ø52)
