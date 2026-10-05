"""Option 2 for the VESA bracket: a bare L, the same plates with no gussets.

Not in parts/ (aicad test builds every file there): it is here to be compared,
`aicad compare parts/vesa_bracket.py --option "bare options/bare_l.py"`. The
cavity runs the full width, so there are no end ribs and no gussets."""
from parts.vesa_bracket import VesaBracket


class BareL(VesaBracket):
    gussets = False


__main_part__ = BareL
