"""The CoreXY printer's frame under its belts: the whole top frame, its posts and every bracket and T-nut, with each belt's tension on
it alone (holds), as a frame of beams. The longest check in the project (the best part of an hour each belt on a busy machine; run
it with `aicad build parts/corexy_frame.py --timeout 0`), so it has a file of its own; the machine's other checks are in parts/corexy.py,
corexy_drives.py and corexy_motion.py."""
from aicad import Length, mm

from lib.machine import CoreXY


class CoreXYFrame(CoreXY):
    only: Length = 520 * mm


__main_part__ = CoreXYFrame
