"""Option B for the sawhorse pair (parts/sawhorse.py is option A, the chosen): the beam is a plain 2x4 on edge, the
legs housed in its two faces, nothing over them and no cap. Fewer pieces and screws, the simplest horse; but the
legs' heads bear on nothing (the web's housings carry them by their slope and the screws), and the board across
rests on a 38mm edge. Kept in parts/ because it builds; `aicad compare` sets it beside option A."""
from parts.sawhorse import Horse, Sawhorses


class EdgeBeamHorse(Horse):
    CAPPED = False


class EdgeBeamSawhorses(Sawhorses):
    HORSE = EdgeBeamHorse


__main_part__ = EdgeBeamSawhorses
