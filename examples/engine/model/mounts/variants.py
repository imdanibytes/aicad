"""The three mount brackets grown from one brief (`model/mounts/bracket.py`) side by side, for comparison: cast
"soft", milled "boxy", printed "smooth", each 130mm further along y (`aicad render model/mounts/variants.py --views
along-x` shows their sections side by side)."""
from aicad import Assembly, mm
from model.mounts.bracket import MilledMountBracket, MountBracket, PrintedMountBracket

STEP = 130.0  # mm along y between them (each spans about 111mm)


class MountVariants(Assembly):
    def build(self):
        self.cast = MountBracket().at(0 * mm, 0 * mm, 0 * mm)
        self.milled = MilledMountBracket().at(0 * mm, STEP * mm, 0 * mm)
        self.printed = PrintedMountBracket().at(0 * mm, 2 * STEP * mm, 0 * mm)


__main_part__ = MountVariants
