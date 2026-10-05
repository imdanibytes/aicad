"""Option 2: the same tote with finger (box) joints at the four corners, in
place of the glued and screwed rebates. Not a part of the design: it is here
to be compared (`aicad compare parts/tool_tote.py --option "finger options/finger.py"`).
The boards are plain (no screw holes), and the sides run the full 500mm."""
from parts.tool_tote import End, Side, ToolTote


class PlainSide(Side):
    screwed = False


class PlainEnd(End):
    screwed = False


class FingerTote(ToolTote):
    corner = "finger"
    side_kind = PlainSide
    end_kind = PlainEnd


__main_part__ = FingerTote
