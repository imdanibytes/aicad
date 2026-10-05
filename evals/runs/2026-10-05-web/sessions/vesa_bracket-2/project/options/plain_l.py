"""Option 1 of parts/vesa_bracket.py: the plain L, without cheeks.

Same plate, flange, pocket and holes; the pocket runs the whole width, so the corner between the plate's back and the
flange's underside is open at both sides and has only the rounded floor corner. Kept out of parts/ so `aicad test`
does not build it; `aicad compare parts/vesa_bracket.py --option "plain options/plain_l.py"` does."""
from parts.vesa_bracket import Bracket, VesaShelfMount


class PlainBracket(Bracket):
    cheeks = False


class PlainL(VesaShelfMount):
    bracket_part = PlainBracket


__main_part__ = PlainL
