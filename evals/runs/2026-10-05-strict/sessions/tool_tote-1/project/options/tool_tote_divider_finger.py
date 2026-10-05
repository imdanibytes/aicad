"""Option for `aicad compare`: the divider tote with finger-jointed corners
(a box joint: table saw and jig, which the user does not have). The ends run
the full width, as a finger joint wants."""
from aicad.kits import wood

from options.tool_tote_divider import ToolToteDivider


class ToolToteDividerFinger(ToolToteDivider):
    def end_width(self):
        return self.width

    def corners(self):
        self.c_fl = wood.finger_joint(self.front, self.left, reason="box joint, table saw and jig")
        self.c_fr = wood.finger_joint(self.front, self.right, reason="box joint, table saw and jig")
        self.c_bl = wood.finger_joint(self.back, self.left, reason="box joint, table saw and jig")
        self.c_br = wood.finger_joint(self.back, self.right, reason="box joint, table saw and jig")


__main_part__ = ToolToteDividerFinger
