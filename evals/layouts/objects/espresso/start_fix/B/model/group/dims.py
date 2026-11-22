"""Dimensions shared by the group's parts (mm). The group's own axes: origin on the brew axis at the group's
underside, z up; the arm runs toward +y (the boiler)."""
from model.dims import RECESS_D, SEAT_D

BOSS_D = 80.0        # the brew head's outside
BOSS_H = 60.0        # and its height above the underside
GASKET_T = 6.0       # the gasket's thickness (the recess's depth)
GASKET_OD = RECESS_D # fills the recess: the portafilter's rim covers it
GASKET_ID = SEAT_D   # the portafilter's rim bears on it
BORE_D = 58.0        # the bore above the gasket: the screen and the dispersion block
SCREEN_D = 56.0
SCREEN_T = 1.2
BLOCK_D = 56.0
BLOCK_T = 12.0       # the block sits on the screen
LEVER_ARM_D = 12.0     # the brew lever's arm: it lies across the boss's top
LEVER_ARM_LEN = 100.0
