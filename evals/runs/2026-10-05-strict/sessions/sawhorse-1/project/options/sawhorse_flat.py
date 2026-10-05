"""Option B for `aicad compare`: the same horse with its top laid flat (89mm wide, 38mm deep) on the legs'
square-cut tops, no saddle and no ear screws, to put its numbers beside the chosen design's
(`parts/sawhorse.py`, option A: the top on edge, the legs notched round it). Both are built; the answer cites
`aicad compare`."""
from aicad import Box, Length, mm
from parts.sawhorse import Horse, SawhorsePair, T, W, Top


class FlatTop(Top):
    """The top laid flat: a 2x4 along x, 89mm wide across, 38mm deep."""

    def build(self):
        self.board = Box(self.length, W, T)
        self.port("upper", self.board.top, load="down")
        self.port("under", self.board.bottom, load="up")


class FlatHorse(Horse):
    ON_EDGE = False
    TOP = FlatTop
    ear: Length = 0 * mm  # the legs stop at the top's underside


class FlatPair(SawhorsePair):
    HORSE = FlatHorse


__main_part__ = FlatPair
