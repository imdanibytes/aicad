"""Dimensions the cooling's parts share (mm), in the engine's axes.

The coolant's path: the radiator's return hose -> the water pump's inlet spigot -> its cavity, round the impeller ->
the outlet hole in its back plate (an O-ring face gland on the block) -> the block's inlet drilling -> the block's
jacket round the four barrels -> the deck's eight transfer holes -> the head gasket's -> the head's two water
galleries (the intake side's plugged at its front mouth) -> the exhaust gallery's rear mouth -> the thermostat
(drawn open) -> its housing's outlet spigot -> the radiator's hose."""
from model.dims import BLOCK_FRONT, BLOCK_REAR
from model.timing.dims import FACE, FACE_BACK, PUMP

PUMP_Y, PUMP_Z = PUMP
PLATE_T = 4.0           # the pump's back plate (steel), on the block's front face
HOUSING_BACK = BLOCK_FRONT - PLATE_T     # -192
CAVITY_D = 64.0
CAVITY_FRONT = HOUSING_BACK - 12.0       # -204
WALL_FRONT = CAVITY_FRONT - 8.0          # -212: the front wall (the seal's bore in it)
BOSS_FRONT = -224.0     # the bearing's boss: a 6202 in it, from its front
BOSS_D = 48.0
FLANGE_R = 46.0         # the housing's flange round the axis
SHAFT_D = 15.0
SHAFT_FRONT = FACE_BACK - FACE           # -254: flush with the pulley's front
IMPELLER = (58.0, 6.0, 4.0)  # its disc's diameter, thickness; its vanes' height (toward the plate)
IMPELLER_FRONT = CAVITY_FRONT + 1.0      # -203: 1mm off the cavity's front wall
OUTLET = (-34.0, 150.0)  # (y, z): the outlet hole in the plate (over the cavity's rim) and the block's inlet
# drilling into the jacket: clear (3mm) of the block's front oil riser at y -45.8
OUTLET_D = 14.0
EAR = (-142.0, -80.0, 127.0, 163.0)     # the inlet's ear off the flange's side: y, y, z, z
POCKET = (-136.0, -88.0, 131.0, 159.0)  # its pocket, machined from the back face into the cavity's side
INLET = (-122.0, 145.0)  # the inlet spigot, forward (-x) from the ear, past the belt's side
INLET_FRONT = -240.0
SPIGOT = (28.0, 22.0)   # the hose spigots' outside and bore
PUMP_BOLTS = ((-53.8, 183.2), (-83.5, 110.7), (-36.1, 117.1))   # M6 through the housing's flange and the plate: on
# a 39.5 radius at 75, 240 and -45deg (the second into the block's PUMP_LUG), clear of the cavity, the ear's pocket, the
# outlet's gland and the block's front oil riser
PUMP_TEETH = 24

# the thermostat's housing on the head's rear face over the exhaust gallery's mouth
STAT_Y, STAT_Z = -46.0, 209.0     # the head's exhaust water gallery (model/head/dims.py WATER_Y, WATER_Z)
STAT_BACK = BLOCK_REAR            # 188: the head's rear face
STAT_BODY = 31.0        # the housing's body along +x, its chamber open at the end
COVER_T = 8.0           # the cover's plate over it
STAT_NECK = 8.0         # its back: the gallery's Ø12 on through it, an O-ring face gland round the mouth
STAT_CHAMBER = 36.0     # the thermostat's chamber (cored), from the neck to the cover
STAT_OUT = 33.0         # the outlet spigot's end past the body, the cover's plate in it
STAT_OUTLINE = ((-74.0, 184.0), (-14.0, 184.0), (-14.0, 250.0), (-74.0, 250.0))  # its back face, (y, z)
STAT_BOLTS = ((-22.0, 238.0), (-56.0, 240.0))
PRESSURE = 1.4          # bar: the cooling system's cap (gauge), the glands' and the walls' pressure
