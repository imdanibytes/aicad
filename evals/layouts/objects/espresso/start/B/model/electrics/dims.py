"""Dimensions shared by the electrics' parts (mm)."""
from model.dims import GAUGE_HOLE, SHEET, SWITCH_HOLE

PANEL_T = SHEET                 # the fascia the switch and the gauge stand in
SWITCH_NECK = SWITCH_HOLE - 1.0 # a neck through its hole, a half millimetre each side
GAUGE_NECK = GAUGE_HOLE - 2.0
FUSE = "LF218_T8A"              # the inlet's fuse: 8A time-lag, 5x20 (the machine draws about 5.4A; 75% of 8A is 6A)
