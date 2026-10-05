"""Option for `aicad compare`: the divider tote. The handle is a board along
the middle with a hand hole, housed in a dado in each end, instead of a round
rail between two tall ends. The ends stop at the rim, so the box is a plain
box (and its corners can be finger-jointed: see tool_tote_divider_finger.py).
Corners are the same hand-sawn rebates as the chosen design."""
from aicad import Box, Datum, Extrude, Length, Part, Sketch, check, mm
from aicad.kits import wood

from parts.tool_tote import SOFTWOOD_BENDING, LOAD_KG, DYNAMIC, G, ToolTote


class Divider(Part):
    """The handle board, along x, 18mm thick along y, with a hand hole through it."""
    material = "pine"
    length: Length = 476 * mm
    height: Length = 190 * mm  # from the floor of the box to the grip's top
    wall: Length = 18 * mm
    hand_len: Length = 120 * mm
    hand_w: Length = 35 * mm
    hand_z: Length = 150 * mm  # the hand hole's centre above the divider's foot

    def build(self):
        self.board = Box(self.length, self.wall, self.height)
        self.plane = Datum.frame(at=(0 * mm, self.wall / 2, self.hand_z), normal="+y")
        self.hand = Extrude(Sketch.slot(self.hand_len, self.hand_w).on(self.plane), self.wall, cut=True)
        self.port("grip", self.hand.side["+v"], load="up")  # the hand lifts the hole's roof
        self.allow("load-unsupported", on=self.grip, reason="the hand that lifts the hole's roof is not modelled as a part")


class ToolToteDivider(ToolTote):
    grip_above: Length = 70 * mm  # the divider's top above the rim

    def end_top(self):
        return self.height  # the ends stop at the rim

    def make_handle(self):
        depth = wood.dado_depth(self.wall)
        foot = self.raised + self.bottom_t  # the divider stands on the bottom panel
        self.divider = Divider(length=self.inner_l + 2 * depth, height=self.height + self.grip_above - foot, wall=self.wall,
                               hand_z=self.height - foot + 30 * mm).at(0 * mm, 0 * mm, foot)
        self.d_left = wood.dado(self.left, self.divider, reason="the divider is housed in each end")
        self.d_right = wood.dado(self.right, self.divider, reason="the divider is housed in each end")

    def checks(self):
        yield from self.box_checks([self.front, self.back, self.left, self.right, self.bottom, self.divider])
        # the hand hole sits above the rim, and the board's wood above it carries the lift
        above = (self.divider.height - self.divider.hand_z - self.divider.hand_w / 2) / mm
        yield check("the divider's grip: 15mm or more of wood over the hand hole (typical)", above >= 15)


__main_part__ = ToolToteDivider
