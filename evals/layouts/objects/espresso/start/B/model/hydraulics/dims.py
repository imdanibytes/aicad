"""Dimensions shared by the hydraulics' parts (mm), apart from the boiler's."""
from model.dims import BASE_TOP, WAND_Z, WATER_IN_X

BEND = 6.0               # a tube's bend radius (centreline), the least its legs allow
LEG = 10.0               # the first leg of the pump's line, past the OPV, before it turns
PUMP_LEN = 80.0          # the vibration pump's body, along x
PUMP_R = 20.0
PUMP_SPIGOT = 10.0       # a spigot's length past the body
OPV_LEN = 25.0           # the over-pressure valve: an inline body on the pump's outlet
PUMP_X = WATER_IN_X - (PUMP_LEN / 2 + PUMP_SPIGOT + OPV_LEN + LEG)   # the pump's middle: its line turns up under the inlet
PUMP_Y = 60.0
PUMP_Z = 50.0
PUMP_BED = PUMP_Z - PUMP_R                      # the pump's underside: its pedestals stand on the chassis base
PEDESTAL = PUMP_BED - BASE_TOP                  # the pedestals' height
PUMP_TIP_X = PUMP_X + PUMP_LEN / 2 + PUMP_SPIGOT        # the pump's outlet spigot's tip: the OPV starts there
PUMP_INLET_X = PUMP_X + 10.0                    # the inlet spigot on the pump's top, and the tank's outlet over it
PUMP_INLET_TOP = PUMP_Z + PUMP_R + PUMP_SPIGOT  # the inlet spigot's tip
TANK_FLANGE_T = 3.0                             # the tank's flange, resting on the top cover
LID_T = 8.0
TANK_SPIGOT = 6.0                              # the tank's outlet spigot under its floor, where the hose pushes on
WAND_RISE = 20.0                                # the steam wand's rise before it turns forward: its run is at WAND_Z
WAND_ORIGIN_Z = WAND_Z - WAND_RISE
TANK_LIFT = 150.0                               # how far the tank is lifted clear of the machine
