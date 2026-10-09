"""Every number the slide shares, in one place (the frame: x along the rail, which runs toward -x from the housing;
z up; the wheel's axle is the z axis through the origin; the worm's axis is the line x = A, z = WORM_Z along y).

Numbers marked (hand) are my own arithmetic: aicad has no worm, rack or thread kit."""
import math

from aicad import deg, mm
from aicad.kits import mech

M = 1.5  # module, mm (the kit's FDM default; worm axial module, wheel and pinion transverse module)
ALPHA = math.radians(20)
BACKLASH = 0.1  # the kit's gear_backlash: every tooth thinned this much at the pitch line

WHEEL = mech.GearSpec(30, M * mm)  # 30 teeth: a single-start worm gives 30:1
PINION = mech.GearSpec(24, M * mm)  # 36mm pitch circle: 113mm of carriage per wheel turn
WHEEL_R = WHEEL.pitch_d.value / 2  # 22.5
PINION_R = PINION.pitch_d.value / 2  # 18

# worm (hand): single start, axial module M, lead = pi M, pitch diameter 14, 20deg axial flanks
LEAD = math.pi * M  # 4.712
WORM_RP = 7.0
WORM_TIP = WORM_RP + 1.0 * M
WORM_ROOT = WORM_RP - 1.25 * M
WORM_T_P = LEAD / 2 - BACKLASH  # thread thickness along the axis at the pitch radius
WORM_T_TIP = WORM_T_P - 2 * (WORM_TIP - WORM_RP) * math.tan(ALPHA)
WORM_T_ROOT = WORM_T_P + 2 * (WORM_RP - WORM_ROOT) * math.tan(ALPHA)
CENTRE = WORM_RP + WHEEL_R  # 29.5 (hand: pitch radii sum; the wheel has no profile shift)
LEAD_ANGLE = math.atan(LEAD / (2 * math.pi * WORM_RP))  # 6.1deg: the wheel's teeth twist by this
WHEEL_W = 8.0
PINION_W = 10.0

# motor: NEMA 17, 5mm D-shaft 4.5 across the flat (card nema_motor / catalog), body 42.3 square
MOTOR_BODY = 42.3
MOTOR_LEN = 40.0  # typical
SHAFT_LEN = 24.0  # typical: the stock NEMA 17 shaft

# layers (z): the motor must clear the table, so the worm axis is at least 21.15 + 1 above z = 0
FLOOR = 4.0
WORM_Z = FLOOR + 1.0 + MOTOR_BODY / 2  # 26.15: the motor's body clears the floor level by 1mm
WHEEL_Z0 = WORM_Z - WHEEL_W / 2  # 18.2
WHEEL_Z1 = WHEEL_Z0 + WHEEL_W
CARRIAGE_TOP = 32.0
PINION_Z0 = CARRIAGE_TOP  # the rack sits on the carriage's top: its plane is the pinion's
PINION_Z1 = PINION_Z0 + PINION_W
LID_Z0 = PINION_Z1 + 0.6  # 0.6mm over the pinion
LID_T = 5.0
WALL = 4.0
AXLE_D = 8.0  # a bought 8mm steel rod; the cluster turns on it

# worm in y: the motor plate's inner face, the neck, the thread
PLATE_T = 4.0
PLATE_Y0 = -(WHEEL.tip_d.value / 2 + 4.5 + PLATE_T)  # -32.5: the plate's outer (motor) face
PLATE_Y1 = PLATE_Y0 + PLATE_T  # inner face: -28.5
WORM_Y0 = PLATE_Y1 + 1.5  # the worm's neck starts 1.5 from the plate: -27
THREAD_TURNS = 4
THREAD_LEN = THREAD_TURNS * LEAD  # 18.85
THREAD_Y0 = -THREAD_LEN / 2
THREAD_Y1 = THREAD_LEN / 2
WORM_LEN = THREAD_Y1 - WORM_Y0

# rack (hand): module M, datum line PINION_R from the pinion's axle (the pinion has no shift), teeth face -y
RACK_YD = PINION_R  # datum line y
RACK_TIP_Y = RACK_YD - 1.0 * M
RACK_ROOT_Y = RACK_YD + 1.25 * M
RACK_BAR_T = 10.0
RACK_BACK_Y = RACK_ROOT_Y + RACK_BAR_T
STROKE = 150.0
PITCH = math.pi * M

# rail and carriage (hand): dovetail rail on a base plate; the carriage hangs on it
RAIL_Y = 22.0  # rail centre line in y
BASE_W = 40.0
NECK_W = 10.0
HEAD_W = 22.0
Z_NECK = 8.0
Z_FLARE = 14.0
Z_HEAD = 18.0
CLR = 0.3  # per side, a printed sliding fit
CARR_LEN = 52.0
CARR_WALL = 6.0
CARR_Z0 = FLOOR + 0.6

# housing and rail layout (x): outer faces
X_FRONT = -(WHEEL.tip_d.value / 2 + 1.5 + WALL)  # -29.5: the front (rail side) wall's outer face
X_BACK = CENTRE + WORM_TIP + 1.5 + WALL  # 43.5
Y_BACK = 31.0 + WALL  # 35: the +y wall's outer face (the rack's bar reaches y = 29.9)
END_BLOCK = 9.0  # the rail's end block, bolted on the front wall
CARR_REAR0 = X_FRONT - END_BLOCK - 1.0  # the carriage's rear face at slide = 0
RACK_OVERLAP = 16.0  # the bar's front end lies this far over the carriage
RACK_X0 = CARR_REAR0 - RACK_OVERLAP  # the bar's front end at slide = 0 (rack frame: u = x - RACK_X0 - ... )
U_C0 = -RACK_X0  # the pinion contact (x = 0) is this far from the bar's front end at slide = 0
RACK_K_FIRST = -2
RACK_K_LAST = 33
RACK_LEN = U_C0 + RACK_K_LAST * PITCH + 3.0

# housing details
PLATE_X0 = CENTRE - MOTOR_BODY / 2 - WALL  # 4.35: the motor plate spans the motor's body plus a wall each side
PLATE_X1 = CENTRE + MOTOR_BODY / 2 + WALL
PLATE_Z0 = FLOOR  # the motor plate stands on the floor's level
PLATE_Z1 = PLATE_Z0 + 2 * (WORM_Z - PLATE_Z0)  # its centre is the worm axis: 48.3
PEDESTAL_R = 8.0
PEDESTAL_TOP = WHEEL_Z0 - 0.2
EAR = 8.4  # screw ears outside the +y wall
Y_EAR = Y_BACK + EAR
POST = 8.4  # the lid posts' square: an M3 insert needs 1.6mm round its 4.2mm hole
POSTS = [(-21.5, -24.3), (39.3, -24.3), (-12.0, Y_BACK + EAR / 2), (30.0, Y_BACK + EAR / 2)]  # lid screw centres (x, y)
NOTCH_Y0, NOTCH_Y1 = RACK_TIP_Y - 0.5, RACK_BACK_Y + 0.5
NOTCH_Z0 = PINION_Z0 - 0.5
DOCK_YS = (8.0, 30.0)  # the rail's two screws
DOCK_Z = 13.0
AXLE_Z0 = 8.0
AXLE_Z1 = LID_Z0 + 2.5
WALL_ZS = (12.0, 28.0)  # the motor plate's two screws into post 0
