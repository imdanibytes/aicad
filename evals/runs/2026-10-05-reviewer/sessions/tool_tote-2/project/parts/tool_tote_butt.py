"""Option B for the tool tote: the same boards with plain butt corners
(`wood.butt`): the sides stop at the ends' inner faces, nothing is cut. Kept in
parts/ to be compared with the chosen rebated tote (`aicad compare
parts/tool_tote.py --option "butt parts/tool_tote_butt.py"`). The screws
of a butt corner would go through the end into the side's end grain; they are
not modelled here, as this option is the one the making-joints skill rules out."""
from parts.tool_tote import ToolTote


class ButtTote(ToolTote):
    corner = "butt"


__main_part__ = ButtTote
