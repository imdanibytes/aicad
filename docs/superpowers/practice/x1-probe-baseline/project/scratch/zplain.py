"""Z stage alone, as a root, at the probe pose (pos=-40)."""
from aicad import *
from aicad.parts import ONSRUD_63_620, EndMillSpec
from parts.router import ZStage


class ZAlone(ZStage):
    pos: Length = -40 * mm
    end_mill: EndMillSpec = ONSRUD_63_620


__main_part__ = ZAlone
