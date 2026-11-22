"""Dimensions that more than one sub-assembly reads (mm).

The machine's axes: x across (+x to the right), y from the front (-y) to the back (+y), z up; the origin is the
middle of the case on the floor. Every sub-assembly is placed at that origin and puts its parts in these axes.
"""
# --- the case -----------------------------------------------------------------------------------------------------
W = 280.0            # the case's outside width (the brief: at most 300mm for the whole machine)
D = 260.0            # the case's outside depth; the portafilter and its handle stand out in front of it
HALF_W = W / 2
HALF_D = D / 2
FOOT_H = 10.0        # the feet's height: the chassis's underside
SHEET = 1.2          # stainless sheet thickness (assumed: the usual 1.2mm for a domestic machine's case)
BASE_TOP = FOOT_H + SHEET    # the chassis base's top face: what the tray and the pump stand on
TOP_Z = 340.0        # the top cover's top face
SIDE_LIP = 20.0      # the chassis side lips' outside height above the base's underside (the side panels start there)

# --- the group, on the front, and the cup under it ----------------------------------------------------------------
GROUP_X = 0.0
GROUP_Y = -172.0     # the brew axis: far enough forward that the group's boss (R 40) clears the fascia (y -130)
GROUP_Z = 190.0      # the group's underside, where the portafilter's rim seats
TRAY_H = 30.0        # the drip tray's height
GRATE_T = 3.0        # the drip grate's thickness
GRATE_TOP = BASE_TOP + TRAY_H + GRATE_T     # what a cup stands on
RECESS_D = 72.0      # the group's gasket recess, and the portafilter's outside diameter: its rim covers the gasket
SEAT_D = 59.0        # the gasket's inside, and the portafilter's bore: the basket's seat

# --- the boiler: a horizontal brass cylinder along x behind the group ------------------------------------------------
BOILER_X = 0.0
BOILER_Y = -60.0
BOILER_Z = 215.0
BOILER_OD = 86.0     # outside diameter of the shell
BOILER_LEN = 225.0   # the shell and its two end caps, end to end
CAP_T = 10.0         # each end cap's thickness
BOILER_TOP = BOILER_Z + BOILER_OD / 2
BOILER_BOTTOM = BOILER_Z - BOILER_OD / 2
BOILER_FRONT = BOILER_Y - BOILER_OD / 2

# --- where the boiler's ports leave its shell (x along the boiler) -------------------------------------------------------
WATER_IN_X = -10.0   # the pump's water enters at the bottom
STEAM_X = 90.0       # the steam wand's valve on top; the wand goes straight forward from it
WAND_Z = 285.0       # the wand's height where it passes the fascia
SAFETY_X = -70.0     # the safety valve on top
THERMOSTAT_X = 30.0  # the thermostat's pocket on the bottom
GROUP_FEED_Z = BOILER_Z      # the group's feed leaves the front of the shell at the boiler's axis
FEED_NIPPLE = 17.0   # the nipple between the group's arm and the boiler's shell
PORT_FLAT = 0.3      # each port's spot-face: a flat this deep into the round shell, where a pipe's end seats

# --- the tank -----------------------------------------------------------------------------------------------------
TANK_W, TANK_D, TANK_H = 196.0, 112.0, 104.0    # the tank's outside; 2.1 litres inside at 2mm walls
TANK_Y = 66.0        # the tank's middle, at the back, clear of the boiler (y -103 to -17)
TANK_WALL = 2.0
TANK_FLANGE = 6.0    # the flange stands this far out round the body: the lid's seat, and what carries the tank on the cover
TANK_SEAT_GAP = 0.1  # the flange stands this far over the cover (a felt strip, not modelled), so lifting it is a clean stroke

# --- the mains ---------------------------------------------------------------------------------------------------
MAINS_V = 230.0      # UK mains, volts

# --- what the case, the hydraulics, the group and the electrics each reach by ------------------------------------------------
PIPE_OD = 8.0        # the tube between the parts: 8mm outside, 6mm inside
PIPE_ID = 6.0
GROUP_ARM_D = 40.0   # the group's arm, through the fascia
FASCIA_Y = -HALF_D   # the fascia's outside face
SWITCH_X, SWITCH_Z = -90.0, 300.0     # the power switch, a 22mm panel hole
SWITCH_HOLE = 22.0
GAUGE_X, GAUGE_Z = 0.0, 300.0         # the pressure gauge, a 52mm panel hole
GAUGE_HOLE = 52.0
MAINS_INLET_X, MAINS_INLET_Z = 90.0, 70.0   # the mains inlet in the back panel
STUD_X, STUD_Y = 100.0, 96.0          # the earth stud on the chassis base
