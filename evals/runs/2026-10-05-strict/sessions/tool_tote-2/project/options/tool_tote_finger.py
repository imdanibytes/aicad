"""Option for aicad compare: the same tote with finger-jointed corners (a table saw and a jig), not rebates. It is
kept out of parts/ so aicad test builds only the chosen design."""
from aicad import Cut, mm, meeting
from parts.tool_tote import End, Side, ToolTote


class FingerSide(Side):
    SCREWED = False  # the fingers are glued; no screws


class FingerEnd(End):
    SCREWED = False


class FingerTote(ToolTote):
    SIDE, END = FingerSide, FingerEnd

    def end_width(self):
        return self.width  # a finger joint overlaps the whole board, so the end runs the full outside width

    def corners(self):
        """wood.finger_joint refuses a board whose end runs past the corner (the end's shoulders rise above the
        sides), so the finger joint is written out: the corner's overlap in odd slabs, alternately cut from each."""
        for name, side, end in (("fl", self.front, self.end_l), ("fr", self.front, self.end_r),
                                ("bl", self.back, self.end_l), ("br", self.back, self.end_r)):
            m = meeting(side, end)
            setattr(self, f"f_{name}", m)
            slabs = m.slabs(along="+z", odd=True)
            setattr(self, f"f_{name}_side", Cut(side, by=slabs[0::2]))
            setattr(self, f"f_{name}_end", Cut(end, by=slabs[1::2]))


__main_part__ = FingerTote
