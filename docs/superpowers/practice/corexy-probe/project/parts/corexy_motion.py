"""The CoreXY printer's sweep: the toolhead over the whole 220 x 220mm of the print area (X -110..110 by Y -110..110) with the belts,
the cables and every moving part re-solved at each step, nothing touching (mech.turns). Only this check runs here; the machine's
others are in parts/corexy.py, corexy_drives.py and corexy_frame.py."""
from aicad import Length, mm

from lib.machine import CoreXY


class CoreXYMotion(CoreXY):
    only: Length = 4 * mm


__main_part__ = CoreXYMotion
