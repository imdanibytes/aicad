"""Dimensions shared by the portafilter's parts (mm). Axes: origin on the brew axis at the rim (the group's underside),
z up, the body hanging below it; the handle points toward -y."""
from model.dims import RECESS_D, SEAT_D

BODY_D = RECESS_D     # the body's outside: as wide as the group's gasket recess, so its rim covers the gasket
BODY_H = 40.0         # rim to the body's bottom
BORE_D = SEAT_D       # the basket's seat
BORE_DEPTH = 34.0
BASKET_D = 58.4       # the basket's outside, 0.3mm each side in the bore (a 58mm basket)
SPIGOT_D = 20.0       # the handle's spigot
SPIGOT_LEN = 20.0     # from inside the body's wall
SPIGOT_Z = -20.0      # its axis below the rim
SPIGOT_START = BODY_D / 2 - 4.0    # inside the body's wall
SOCKET_DEPTH = SPIGOT_LEN - (BODY_D / 2 - SPIGOT_START)   # the handle's socket: the spigot's part outside the body
HANDLE_LEN = 74.0     # the handle's length from the body's outside; the whole machine is then 416mm deep (the inlet sticks 4mm out of the back)
HANDLE_D = 30.0
