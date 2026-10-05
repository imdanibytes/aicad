"""Option 1, the plain A-frame trestle: the same horse without the rail and the two diagonals.

It is kept in parts/ because it builds, so that `aicad compare parts/sawhorse.py --option
"plain parts/sawhorse_plain.py"` puts the two structures side by side (parts, mass, checks).
Every end frame is the same; only the lengthwise bracing is left out, which is what the
comparison is about (see parts/sawhorse.py for the intake and the choice)."""
from parts.sawhorse import Sawhorse, Sawhorses


class PlainHorse(Sawhorse):
    BRACED = False


class PlainSawhorses(Sawhorses):
    HORSE = PlainHorse


__main_part__ = PlainSawhorses
