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
JOURNAL_DEV = (0.0, -0.007)   # mm: the mains and pins ground to 0/-0.007 (IT4 at 50: graded with their shells)
HOUSING_DEV = (0.008, 0.0)    # mm: the main bores line bored and the big ends honed to +0.008/0 (IT4)
PIN_L = 22.0            # a crank pin's length between its cheeks
ROD_W = 20.0            # the rod's big end, across (a 1mm side float each side of it on the pin)
BULKHEAD_W = 20.0       # a main bulkhead's (and a main cap's) width along x

# --- the gudgeon pin --------------------------------------------------------------------------------------------
GPIN_D = 20.0           # gudgeon pin outside (DIN 472 20 circlips in its bore)
GPIN_ID = 11.0          # its bore
GPIN_L = 62.0           # its length

# --- the running conditions -------------------------------------------------------------------------------------
REDLINE = 6500.0        # rpm (given)
PEAK_PRESSURE = 7.0     # MPa: peak cylinder pressure at full load (the brief's figure)
PISTON_AREA = math.pi / 4 * BORE ** 2        # mm2, 4840
PEAK_GAS_FORCE = PEAK_PRESSURE * PISTON_AREA  # N, 33,878: the rod's load at peak firing
OIL = "SAE 5W-30"
OIL_TEMP = 100.0        # C: the film's, in the bearings at full load
COMPRESSION_RATIO = 10.5

# --- the block's outline (what the crank, rods and later the head, sump and timing reach by) --------------------
BLOCK_FRONT = -188.0    # the block's front face (x): the timing cover's
BLOCK_REAR = 188.0      # its rear face: the bellhousing's
SUMP_Z = -55.0          # the block's sump face, its skirt's bottom
