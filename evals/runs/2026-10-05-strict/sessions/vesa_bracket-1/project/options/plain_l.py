"""Option 2 for the VESA bracket: a plain 12mm L, no gusset webs (one setup fewer).
Kept out of parts/ so `aicad test` builds only the chosen design; compare reads it."""
from aicad import Length, mm
from parts.vesa_bracket import Hung, VesaBracket


class PlainL(VesaBracket):
    ribbed = False
    thick: Length = 12 * mm
    flange: Length = 12 * mm
    screw_len: Length = 24 * mm  # 12mm of thread through the thicker flange


class PlainHung(Hung):
    """The same assembly with the plain L."""

    bracket_kind = PlainL


__main_part__ = PlainHung
