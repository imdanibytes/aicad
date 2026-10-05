"""Option 2 for the tool tote: finger (box) joints at the four corners instead of rebates, no screws. The wood kit
refuses it (bad-joinery: the end panels stand above the sides, and a finger joint needs both boards to end level),
so this file stays out of parts/ and does not build: the refusal is the evidence."""
from aicad import Length
from aicad.kits import wood
from parts.tool_tote import End, Side, ToolTote


class PlainSide(Side):
    screws = False


class PlainEnd(End):
    screws = False


class FingerTote(ToolTote):
    side_kind = PlainSide
    end_kind = PlainEnd

    def end_width(self) -> Length:
        return self.width  # each end runs the full outside width, overlapping a side's thickness

    def corners(self):
        for hand, side in (("l", self.left), ("r", self.right)):
            for end_name, end in (("f", self.front), ("b", self.back)):
                setattr(self, f"corner_{hand}{end_name}",
                        wood.finger_joint(side, end, reason="a box corner: finger joints, long grain to long grain"))


__main_part__ = FingerTote
