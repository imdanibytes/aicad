"""Option for the battery box: the four cells as a 2 x 2 block in a flat pocket, not a row in cradles.

Kept out of `parts/` (it is only compared, `aicad compare parts/battery_box.py --option "block
options/battery_box_2x2.py"`). The same lid, snap and cells as the chosen design, a squarer and taller case."""
from aicad import Box, Chamfer, Datum, Extrude, Holes, Length, Sketch, fit, gap, mm, no_interference
from parts.battery_box import (CELL_LEN, MARGIN, NOTCH_DEPTH, GROOVE_LEN, GROOVE_PROFILE, NIB_HEIGHT_BELOW_RIM, BatteryBox, Case,
                               cradle_d, profile)


class BlockCase(Case):
    """Two layers of two cells in one rectangular pocket down to a flat floor."""

    cradled = False

    def dims(self):
        dc = cradle_d()
        width = 2 * dc + 2 * MARGIN
        length = CELL_LEN + 2 * self.end_room
        height = self.floor_t + 2 * dc + self.top_gap
        return dc, width, length, height

    def cells(self):
        dc = cradle_d()
        return [(y, self.floor_t + dc * (0.5 + k)) for k in (0, 1) for y in (-dc / 2, dc / 2)]

    def build(self):
        dc, width, length, height = self.dims()
        self.body = Box(length + 2 * self.wall, width + 2 * self.wall, height)
        self.bed_edge = Chamfer(0.4 * mm, edges_of=self.body.bottom)
        self.pocket = Extrude(Sketch.rect(length, width).on(self.body.end), height - self.floor_t, cut=True)
        hole = fit(2 * self.wire_d, "clearance")
        self.wire_hole = Holes(hole, depth=self.wall + 1 * mm,
                               at=[(0 * mm, self.floor_t + dc - height / 2)]).through(self.body.left)
        for i, s in enumerate((1, -1)):
            frame = self.add(f"groove_frame_{i}", Datum.frame(
                at=(GROOVE_LEN / 2, s * width / 2, height - NIB_HEIGHT_BELOW_RIM), normal="+x"))
            self.add(f"groove_{i}", Extrude(profile(GROOVE_PROFILE, s).on(frame), GROOVE_LEN, cut=True))
        self.notch = Extrude(Sketch.rect(12 * mm, 1.8 * mm).on(self.body.right, offset=(0 * mm, height / 2 - 0.9 * mm)),
                             1.2 * mm, cut=True)
        self.rim_plane = Datum.offset(self.origin, height)
        self.port("rim", self.rim_plane)
        self.port("inside_front", self.pocket.side["-v"])
        self.port("inside_left", self.pocket.side["-u"])
        self.port("inside_right", self.pocket.side["+u"])
        self.port("cradle", self.pocket.end, load="down")


class BatteryBlock(BatteryBox):
    case_cls = BlockCase

    def checks(self):
        yield no_interference(self.lid, self.case)
        for i in range(4):
            cell = getattr(self, f"cell_{i}")
            yield no_interference(self.case, cell)
            yield no_interference(self.lid, cell)
        for i in (2, 3):  # the upper cells
            yield gap(getattr(self, f"cell_{i}").side, self.lid.underside, at_least=0.1 * mm, at_most=0.5 * mm,
                      name=f"the lid is 0.1 to 0.5mm over the upper cell {i}")
        yield gap(self.lid.lip_front, self.case.inside_front, at_least=0.2 * mm, at_most=0.3 * mm,
                  name="the lid's lip 0.2 to 0.3mm clear of the case's long wall (typical)")


__main_part__ = BatteryBlock
