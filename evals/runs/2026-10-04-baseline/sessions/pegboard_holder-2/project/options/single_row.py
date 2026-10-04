"""Option 2 for the pegboard holder: the six screwdrivers in one row, on a shelf 211mm wide and 36mm deep.
Kept out of parts/ (aicad test builds every file there); `aicad compare` takes it by name."""
from parts.pegboard_holder import Holder
from aicad import Length, inch


class SingleRow(Holder):
    rows = 1
    cols = 6
    hook_span: Length = 7 * inch  # the hooks as far apart as a 211mm shelf wants to hang level


__main_part__ = SingleRow
