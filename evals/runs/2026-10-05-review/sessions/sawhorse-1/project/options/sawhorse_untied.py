"""Option 2: the same sawhorse pair without the tie rails and rods (kept out of parts/: it is an option, not the
design; `aicad compare parts/sawhorse.py --option "untied options/sawhorse_untied.py"`)."""
from parts.sawhorse import Sawhorse, SawhorsePair


class UntiedSawhorse(Sawhorse):
    TIE = False


class UntiedPair(SawhorsePair):
    HORSE = UntiedSawhorse


__main_part__ = UntiedPair
