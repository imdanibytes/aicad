"""Option 2 for the tool tote: finger-jointed corners instead of rebates. Kept out of
parts/ (the compared option, not the design): the ends run the full 200mm width, so
each corner is a square overlap of side and end that is cut into fingers. The kit's
wood.finger_joint refuses it (the ends stand taller than the sides: "they must end level
along the corner"), so the fingers are written out with meeting() and slabs: odd slabs
along the corner's edge, a board thick, the side taking the even ones and the end the odd."""
from aicad import Cut, meeting, mm

from parts.tool_tote import Tote


class FingerTote(Tote):
    def end_width(self):
        return self.width

    def corners(self):
        for name, side, end in (("fl", self.front, self.left), ("fr", self.front, self.right),
                                ("bl", self.back, self.left), ("br", self.back, self.right)):
            m = meeting(side, end)
            setattr(self, f"m_{name}", m)
            slabs = m.slabs(pitch=self.side_t, along="+z", odd=True)
            setattr(self, f"c_{name}_side", Cut(side, by=slabs[0::2]))
            setattr(self, f"c_{name}_end", Cut(end, by=slabs[1::2]))


__main_part__ = FingerTote
