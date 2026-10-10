"""Shared dimensions of the plotter, in world axes: x across (left to right), y front to back (the paper's long
side), z up from the desk. Every number is a named constant; the pen tip is at z = 0 (on the paper) when lowered."""
from aicad import mm

# --- travel (given: drawing area at least 200 x 280, plus 5mm margin each way for the pen holder's offset)
X_TRAVEL = 210 * mm
Y_TRAVEL = 290 * mm

# --- the pen carriage's x extent (bearing block 52 long centred on the pen, servo pod out to +34) fixes the blocks
CAR_X0 = -34 * mm        # the carriage's -x end (the servo pod's)
CAR_X1 = 26 * mm         # its +x end
BLK_IN = X_TRAVEL / 2 + max(-CAR_X0, CAR_X1) + 4 * mm   # the blocks' inner x face: 143mm, 4mm clear of the carriage at its limit
BLK_W = 26 * mm
RY = BLK_IN + BLK_W / 2                   # the Y rods' x: 156mm
BLK_OUT = RY + BLK_W / 2                  # the blocks' outer x face: 169mm

# --- Y guides: two 8mm rods along y at x = +-RY, axis height ZY
ZY = 28 * mm
# gantry end blocks (ride on the Y rods with 2 LM8UU each)
BLK_L = 56 * mm          # along y (the 2 LM8UU and the lip between)
BLK_Z0 = 16 * mm
BLK_Z1 = 70 * mm

# --- X guides: two 8mm rods along x at y = +-20 from the gantry centre, axis height ZX
ZX = 60 * mm
XR_DY = 20 * mm
XROD_SEAT = 10 * mm      # how far a rod's end goes into a block
XROD_LEN = 2 * BLK_IN + 2 * XROD_SEAT   # 296mm

# --- frame towers (one per rod end): the rod's end 18mm into the tower
TOWER_W = 26 * mm
TOWER_D = 30 * mm
TOWER_Z1 = 45 * mm
SEAT = 18 * mm
FOOT_H = 5 * mm          # rubber bumper thickness: the frame's underside is at z = 5
GAP_END = 4 * mm         # gantry block face to tower inner face at the travel limit
Y_F_IN = -BLK_L / 2 - GAP_END           # front tower's inner face, -30
GAP_END_R = 26 * mm      # the rear gap is wider: the gantry's X idler (z 52..70, at x = 190) must clear the Y idler's plate
Y_R_IN = Y_TRAVEL + BLK_L / 2 + GAP_END_R  # rear tower's inner face, 344
YROD_LEN = (Y_R_IN - Y_F_IN) + 2 * SEAT - 4 * mm   # 4mm of end float in the floating rod's seats

# crossbar halves (lap joint at x = 0)
BAR_H = 14 * mm
LAP = 25 * mm

# --- the pen carriage (world axes, centred on the pen at x = 0, y = 0)
CAR_Y0 = -29 * mm                # the carriage's front face (the rods at y = +-20 and their pockets, 1.5mm wall)
CAR_Y1 = 38 * mm                 # its back face: 10.5mm behind the rear pockets, for the belt clamp's inserts
CAR_Z0 = ZX - 15 * mm            # the bearing block spans z 45..75
CAR_Z1 = ZX + 15 * mm
POD_Y0 = 16.75 * mm              # the servo pod: y 16.75..52, x -34..-12, z 75..94
POD_Y1 = 52 * mm
POD_Z1 = 94 * mm
POD_XF = -12 * mm                # the pod's servo face (normal +x): the servo's flange underside rests on it
SERVO_Y = 28.5 * mm              # the servo's shaft, y (its body lies behind it, toward +y)
SERVO_Z = 84 * mm                # and z
HORN_ARM = 12 * mm
SLEEVE_D = 18 * mm
COLLAR_R = 18 * mm
COLLAR_Z0 = 83 * mm              # the collar's underside when the pen is down
RING_Z0 = 76 * mm                # the clamp boss ring's underside: 1mm over the carriage's top when down (a stop)
SLEEVE_Z0 = 12 * mm              # the sleeve's lower end when down (the pen's tip 12mm below it, at z = 0)
SLEEVE_Z1 = COLLAR_Z0 + 3 * mm   # its top: 86

# --- belts (GT2, 20-tooth pulleys: pitch diameter 12.73mm, runs 6.365mm either side of the pulleys' centres)
RUN = 6.365 * mm
BELT_T = 1.4 * mm
X_BELT_YN = CAR_Y1 + 0.9 * mm        # the X belt's near run, against the carriage's back face (strip 38.2..39.6)
X_BELT_Y = X_BELT_YN + RUN           # the X loop's centre line in y
X_BELT_Z = ZX - 3 * mm               # its height: 57
X_PULLEY_X = 190 * mm                # the X pulleys' |x| (nominal)
PLATE_T = 8 * mm
X_PLATE_Z = BLK_Z1                   # the X plates sit on the blocks' tops, z 70..78
Y_BELT_X = 190 * mm                  # the Y pulleys' x
Y_BELT_Z = TOWER_Z1 - 13 * mm        # 32: the Y pulleys hang from plates on the towers' tops (z 45..53)

# the right block's rib that the Y belt's near run presses against (its face x = Y_POST_X1), z 16..44
Y_POST_X1 = Y_BELT_X - RUN - BELT_T / 2   # 182.9
Y_POST_Z1 = 44 * mm

# --- the controller module behind the rear crossbar (tray on rubber feet, cover over the board)
CTRL_Y0 = Y_R_IN + TOWER_D + 5 * mm        # the tray plate's front edge (the tray's wall sits between it and the bar)
CTRL_W = 90 * mm
CTRL_D = 74 * mm
CTRL_YC = CTRL_Y0 + CTRL_D / 2
TRAY_T = 4 * mm
STANDOFF_H = 5 * mm
BOARD_T = 1.6 * mm
COVER_Z1 = 47 * mm
COVER_WALL = 2.4 * mm
COVER_ROOF = 3.6 * mm

# the Y motor sits 21mm forward of the front tower's middle: its screws' countersinks then end 1.4mm short of the
# gantry block's front face at the travel limit
Y_MOTOR_Y = Y_F_IN - 21 * mm
