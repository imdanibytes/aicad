"""Option 2 for the tool tote: finger-jointed corners (a table saw and a jig).
Not in parts/: it is the comparison's other structure (`aicad compare`)."""
from parts.tool_tote import End, Side, T, Tote
from aicad import Cut, meeting


class FingerSide(Side):
    SCREWED = False


class FingerEnd(End):
    SCREWED = False


class FingerTote(Tote):
    SIDE = FingerSide
    END = FingerEnd

    def end_width(self):
        return self.width  # each wall runs the full outside size and overlaps a wall's thickness at the corner

    def corners(self):
        """A finger joint written out (the kit's finger_joint needs both boards level at the corner, and the
        end stands 160mm above the side): the corner's overlap in odd slabs up its edge, the side cut by the
        even ones and the end by the odd ones, the same as the kit."""
        for tag, side, end in (("fl", self.front, self.left), ("fr", self.front, self.right),
                               ("bl", self.back, self.left), ("br", self.back, self.right)):
            m = meeting(side, end)
            setattr(self, f"{tag}_meeting", m)
            slabs = m.slabs(pitch=T, along="+z", odd=True)
            setattr(self, f"{tag}_side", Cut(side, by=slabs[0::2]))
            setattr(self, f"{tag}_end", Cut(end, by=slabs[1::2]))


__main_part__ = FingerTote
