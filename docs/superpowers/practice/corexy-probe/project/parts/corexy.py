"""A CoreXY 3D printer, 220 x 220 x 250mm: the machine (lib/machine.py) with its quick checks. The checks that take longer are in their own
files, each a subclass that runs one group: corexy_drives.py (the XY motors' torque), corexy_motion.py (the sweep of the print area, about
ten minutes) and corexy_frame.py (the whole frame under each belt, about an hour)."""
from lib.machine import CoreXY

__main_part__ = CoreXY
