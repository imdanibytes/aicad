"""Option B for the tool tote: the same box with finger (box) joints at its
corners instead of rebates (`parts/tool_tote.py` is the chosen option A).

A finger joint is the strongest easy corner but wants a table saw and a jig,
which the user has not (a saw, a drill and clamps): it is modelled only to be
compared (`aicad compare parts/tool_tote.py parts/tool_tote_finger.py`). The
ends run the full 240mm outside width so they overlap each side by a board's
thickness at every corner, which the kit cuts into fingers; there are no
corner screws, the fingers' long grain glued to long grain holds it.

aicad's `wood.finger_joint` refuses the tote's tall end (`bad-joinery`: "make
them the same height and line up their ends"), so this option has ends cut to
the sides' height and no handle: it compares the corner only, a plain box.
"""
from aicad import Length, mm
from aicad.kits import wood

from parts.tool_tote import Tote


class FingerTote(Tote):
    screw_height: Length = 0 * mm
    end_top: Length = 140 * mm  # aicad's finger joint refuses an end taller than the side (see above): no handle

    def end_width(self, step):
        return self.width

    def corners(self, step):
        why = "a finger joint: the strongest easy corner, with a table saw and a jig"
        self.finger_fl = wood.finger_joint(self.front, self.left, reason=why)
        self.finger_fr = wood.finger_joint(self.front, self.right, reason=why)
        self.finger_bl = wood.finger_joint(self.back, self.left, reason=why)
        self.finger_br = wood.finger_joint(self.back, self.right, reason=why)


__main_part__ = FingerTote
