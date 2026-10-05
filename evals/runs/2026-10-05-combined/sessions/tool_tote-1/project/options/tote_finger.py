"""Option 2 for the tool tote: finger (box) joints at the four corners instead of rebates.

The sides and the ends all run the full outside size and overlap by a board's
thickness at each corner, which is cut into seven fingers and sockets, glued,
no screws (so no screw holes). `wood.finger_joint` refuses a corner whose
boards end at different heights (the ends rise 150mm above the sides: "make
them the same height"), so the joint is written out, as making-joints says for
a joint the kit lacks: `meeting(side, end)`, its `slabs` along the corner's
edge, the even ones cut from the side and the odd ones from the end. Everything
else is the tote in `parts/tool_tote.py`. Compared with it by `aicad compare`;
kept out of `parts/` because it is an option, not the design."""
from aicad import Cut, meeting, mm
from parts.tool_tote import ToolTote


class ToolToteFingered(ToolTote):
    end_trim = 0 * mm  # the ends run the full outside width
    corner_reason = "a box joint: glued, the strongest corner, but each finger is cut by hand"
    FINGERS = 7  # an odd count, a board thick or so (140mm / 18mm)

    def corner(self, name, side, end):
        m = self.add(f"{name}_meeting", meeting(side, end))
        fingers = m.slabs(count=self.FINGERS, along="+z")
        self.add(f"{name}_side", Cut(side, by=fingers[0::2]))  # the side's sockets
        self.add(f"{name}_end", Cut(end, by=fingers[1::2]))  # the end's sockets

    def fasten(self):
        pass  # a finger joint is glued, not screwed


__main_part__ = ToolToteFingered
