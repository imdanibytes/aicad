"""Option 2 for the tool tote: the end panels housed in a dado across each side
(`wood.dado`), set in from the sides' ends by a board's thickness, so the sides
run past the ends. The same boards, screws, bottom and handle; only the corners
differ. Kept out of parts/ so `aicad test` builds the one tote.

A finger joint (the other plausible corner) was tried first and the kit refuses
it: `bad-joinery`, "front runs past the overlap ... a finger joint needs both
boards to end level along the corner": the end panel is taller than the side,
because it rises into the handle post. A finger-jointed tote would need the end
boards as tall as the sides and the posts as separate pieces: another design.

    aicad compare parts/tool_tote.py --option "dado options/tote_dado.py" """
from aicad import mm
from aicad.kits import wood
from parts.tool_tote import T, Tote


class DadoTote(Tote):
    setback = T  # the sides run one board's thickness past each end

    def reach(self):
        return wood.dado_depth(T)  # a third of the side

    def corners(self):
        for side, wall in (("f", self.front), ("b", self.back)):
            for hand, end in (("l", self.left), ("r", self.right)):
                setattr(self, f"c{side}{hand}", wood.dado(
                    wall, end, reason="the end is housed in a dado across the side, set in from its end"))


__main_part__ = DadoTote
