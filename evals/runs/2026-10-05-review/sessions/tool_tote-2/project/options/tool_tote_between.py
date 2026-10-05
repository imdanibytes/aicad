"""Option 2 for the tool tote: the ends sit between the sides. The sides run the full
500mm and are rebated in their inner halves at each end; the ends are 182mm wide,
9mm into each side's rebate, their outer faces flush with the sides' ends. Kept out of
parts/: `aicad compare` builds it beside the design (ends over the sides' end grain).

A finger joint, the third structure considered, is refused by the kit for this tote
(bad-joinery: the ends are taller than the sides, and a finger joint needs both boards
to end level along the corner), and it needs a jig the user does not have. No screws:
the rebates are glued and pinned."""
from aicad import Length, mm
from aicad.kits import wood
from parts.tool_tote import LENGTH, T, WIDTH, End, Side, ToolTote


class BetweenEnd(End):
    screwed = False
    width: Length = WIDTH - T  # between the sides, 9mm into each rebate


class LongSide(Side):
    screwed = False
    length: Length = LENGTH  # the full outside length


class BetweenTote(ToolTote):
    END = BetweenEnd
    SIDE = LongSide

    def corners(self):
        for end in ("end_a", "end_b"):
            for side in ("side_a", "side_b"):
                setattr(self, f"rebate_{end[-1]}{side[-1]}", wood.rebate(
                    getattr(self, side), getattr(self, end), reason="a saw-and-chisel corner, glued and pinned"))


__main_part__ = BetweenTote
