"""Dimensions the whole engine shares (mm, unless named otherwise).

The engine's axes: x along the crankshaft, the timing end (front) toward -x and the flywheel (rear) toward +x; z up
the bores; y across, the intake side +y and the exhaust side -y. The origin is on the crank's axis, in the middle of
the block (between cylinders 2 and 3, at main bearing 3). Every sub-assembly is placed at that origin and puts its
parts in these axes, but the moving ones: the crank turns about x, and each rod and piston is placed by the slider-
crank linkage in the plane square to x (`parts/engine.py`).

The engine: a 1.6 litre inline-4, the class of a 2000s family hatchback's, designed here (engine spec §2).
"""
import math

# --- the cylinders ------------------------------------------------------------------------------------------------
BORE = 78.5             # the bore (given)
STROKE = 82.0           # the stroke (given)
CRANK_R = STROKE / 2    # the crank's throw: 41
CYLINDERS = 4
BORE_PITCH = 86.0       # cylinder to cylinder along x (a siamese bore pair leaves a 7.5mm bridge)
CYL_X = tuple((i - 1.5) * BORE_PITCH for i in range(CYLINDERS))   # -129, -43, 43, 129: cylinder 1 at the front
MAIN_X = tuple((i - 2) * BORE_PITCH for i in range(CYLINDERS + 1))  # -172 ... 172: five mains between and outside
THROW = (0.0, 180.0, 180.0, 0.0)  # each crank pin's angle at crank 0 (deg, about +x from +z): 1 and 4 up, 2 and 3 down
FIRING_ORDER = (1, 3, 4, 2)

# --- the slider-crank stack: crank radius + rod centres + compression height + the crown's drop = deck height ------
ROD_LEN = 131.0         # the connecting rod's centres, big end to small end (rod/stroke 1.6)
COMP_H = 26.0           # the piston's compression height: gudgeon pin axis to crown
CROWN_DROP = 0.3        # the crown stands this far below the deck at TDC (a positive deck clearance)
DECK_Z = CRANK_R + ROD_LEN + COMP_H + CROWN_DROP   # 198.3: the block's deck over the crank's axis

# --- the bearings ------------------------------------------------------------------------------------------------
MAIN_D = 50.0           # main journal
MAIN_SHELL_W = 19.0     # a main shell's width
MAIN_WALL = 2.0         # a main shell's wall: the block's main bore is MAIN_D + 2 walls
MAIN_BORE = MAIN_D + 2 * MAIN_WALL   # 54
MAIN_JOURNAL_L = 23.0   # a main journal between its cheeks: the shell's 19 + 2 a side (1.5 clear of the bulkheads)
THRUST_MAIN = 2         # the thrust bearing: main 3 (index 2), the middle one
THRUST_JOURNAL_L = 25.0 # main 3's journal: between its thrust faces
PIN_D = 42.0            # crank pin journal
PIN_SHELL_W = 17.0      # a big-end shell's width
PIN_WALL = 1.5          # a big-end shell's wall: the rod's eye is PIN_D + 2 walls
PIN_BORE = PIN_D + 2 * PIN_WALL     # 45
CRANK_FIT = "h4"        # the mains and pins ground to IT4 (0/-0.007 at 50 and 42), measured and sorted into GRADES
BORE_FIT = "H4"         # the main bores line bored and the big ends honed to IT4 (+0.008/0 at 54, +0.007/0 at 45)
GRADES = 3              # selective assembly: journals, bores and the shells' walls each sorted into three grades, the
# shells' wall grade chosen for each journal and bore grade (mech.PlainBearing's selection)
PIN_L = 22.0            # a crank pin's length between its cheeks
ROD_W = 20.0            # the rod's big end, across (a 1mm side float each side of it on the pin)
BULKHEAD_W = 20.0       # a main bulkhead's (and a main cap's) width along x

# --- the gudgeon pin --------------------------------------------------------------------------------------------
GPIN_D = 20.0           # gudgeon pin outside (DIN 472 20 circlips in its bore)
GPIN_ID = 11.0          # its bore
GPIN_L = 62.0           # its length

# --- the running conditions -------------------------------------------------------------------------------------
REDLINE = 6500.0        # rpm (given)
IDLE = 800.0            # rpm: hot idle (the oil pump's and the cam belt's low-speed case)
PEAK_PRESSURE = 7.0     # MPa: peak cylinder pressure at full load (the brief's figure)
PISTON_AREA = math.pi / 4 * BORE ** 2        # mm2, 4840
PEAK_GAS_FORCE = PEAK_PRESSURE * PISTON_AREA  # N, 33,878: the rod's load at peak firing
OIL = "SAE 5W-30"
OIL_TEMP = 100.0        # C: the film's, in the bearings at full load
COMPRESSION_RATIO = 10.5

# --- the head and its valves (the pent-roof chamber, the valves' axes and the camshafts' lines) ------------------
GASKET_T = 0.7          # the head gasket, compressed (a three-layer steel gasket: 0.25 + 0.2 + 0.25)
GASKET_BORE = 80.0      # its fire rings' bore (over the 78.5 bore)
HEAD_Z = DECK_Z + GASKET_T    # 199: the head's face
VALVE_ANGLE = 17.6      # each valve's axis from the bore's (deg), leaning out to its side; the roof's slope: a pent
# roof whose planes are square to the valves, so each valve's face lies in its plane (an included angle of 35.2deg),
# the slope chosen for the compression ratio (model/top_end.py)
CHAMBER_R = GASKET_BORE / 2   # the chamber's outline in the head's face: the gasket's bore, 0.75mm over the bore's
ROOF_H = CHAMBER_R * math.tan(math.radians(VALVE_ANGLE))   # 12.69: the roof's ridge over the face, along x
VALVE_DX = 17.25        # each cylinder's two valves of a side, either side of its middle along x
INTAKE_Y = 17.5         # the intake valves' faces' centres (y, on the roof; the intake side is +y)
EXHAUST_Y = 19.0        # the exhaust valves' (on -y)
INTAKE_HEAD_D = 30.0    # the valves' heads
EXHAUST_HEAD_D = 26.0
STEM_D = 5.5            # both valves' stems
CAM_Z = 322.0           # the camshafts' axes (both), the cam caps' joint face
FIRE_ANGLE = {1: 0.0, 3: 180.0, 4: 360.0, 2: 540.0}  # the crank angle of each cylinder's firing TDC (1-3-4-2):
# cylinder 1 fires at crank 0, the engine's build pose; its intake stroke starts at crank 360


def roof_z(y: float) -> float:
    """The pent roof's height at y (a plane each side of the ridge, the face at the chamber's edge)."""
    return HEAD_Z + ROOF_H * (1 - abs(y) / CHAMBER_R)


def valve_line(side: int) -> tuple:
    """`((y0, z0), (uy, uz))`: a side's valves' face centre (y and z; x is each valve's) and the unit vector up its
    axis, toward its cam: side +1 the intake (+y), -1 the exhaust."""
    y0 = side * (INTAKE_Y if side > 0 else EXHAUST_Y)
    a = math.radians(VALVE_ANGLE)
    return (y0, roof_z(y0)), (side * math.sin(a), math.cos(a))


def cam_y(side: int) -> float:
    """Where a side's camshaft's axis stands across (y): on its valves' axes at CAM_Z."""
    (y0, z0), (uy, uz) = valve_line(side)
    return y0 + (CAM_Z - z0) * uy / uz


def cam_s(side: int) -> float:
    """The camshaft's axis from the valve's face, along the valve's axis (mm)."""
    (_, z0), (_, uz) = valve_line(side)
    return (CAM_Z - z0) / uz


def valve_x(cyl: int, k: int) -> float:
    """Valve k (0 front, 1 rear) of cylinder `cyl` (0 to 3) along x."""
    return CYL_X[cyl] + (2 * k - 1) * VALVE_DX


def valve_point(cyl: int, k: int, side: int, s: float) -> tuple:
    """The point s along valve k of cylinder `cyl` on `side` (engine axes, mm)."""
    (y0, z0), (uy, uz) = valve_line(side)
    return valve_x(cyl, k), y0 + s * uy, z0 + s * uz


def valves() -> list:
    """`[(cyl, k)]`: a side's eight valves (each side alike) in their lobes' order, front to rear."""
    return [(i, k) for i in range(len(CYL_X)) for k in (0, 1)]


# the head's bolts: ten, at the five mains either side of the middle (between the camshafts, under the cam caps'
# saddles' inner edges), into tapped holes in the block's deck (each in a boss through the water jacket)
HEAD_BOLT_Y = 22.0
HEAD_BOLTS = tuple((x, s * HEAD_BOLT_Y) for x in MAIN_X for s in (1, -1))

# --- the block's outline (what the crank, rods and later the head, sump and timing reach by) --------------------
BLOCK_FRONT = -188.0    # the block's front face (x): the timing cover's
BLOCK_REAR = 188.0      # its rear face: the bellhousing's
SUMP_Z = -55.0          # the block's sump face, its skirt's bottom
