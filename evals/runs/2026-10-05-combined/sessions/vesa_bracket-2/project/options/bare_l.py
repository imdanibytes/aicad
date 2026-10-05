"""Option 2: the same bracket as a bare L, no cheeks (aicad compare parts/vesa_bracket.py --option "bare options/bare_l.py")."""
from parts.vesa_bracket import Bracket, Mounted


class BareBracket(Bracket):
    cheeks = False


class BareMounted(Mounted):
    bracket_cls = BareBracket


__main_part__ = BareMounted
