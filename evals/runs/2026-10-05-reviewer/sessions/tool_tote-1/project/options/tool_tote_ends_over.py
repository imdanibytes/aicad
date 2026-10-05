"""Option 2 for the tool tote: the end panels run the full outside width and are rebated for the sides (the sides'
ends are covered by the end panels' outer lips, screwed through them into the sides' end grain), instead of the
sides' lips covering the end panels' edges."""
from aicad import Length, deg
from aicad.kits import wood
from parts.tool_tote import T, End, Side, ToolTote


class OverSide(Side):
    screws = False
    pilots_in_ends = True


class OverEnd(End):
    screws = False
    screws_across = True


class EndsOverTote(ToolTote):
    side_kind = OverSide
    end_kind = OverEnd

    def end_width(self) -> Length:
        return self.width

    def side_length(self) -> Length:
        return self.length - 2 * (T - wood.rebate_depth(T))  # the sides stop short, reaching into the ends' rebates

    def corners(self):
        for hand, side in (("l", self.left), ("r", self.right)):
            for end_name, end in (("f", self.front), ("b", self.back)):
                setattr(self, f"corner_{hand}{end_name}",
                        wood.rebate(end, side, reason="the side's end sits in a rebate in the end panel's edge"))


__main_part__ = EndsOverTote
