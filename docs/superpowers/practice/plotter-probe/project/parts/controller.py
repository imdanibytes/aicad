"""The controller module (PETG): a tray that stands behind the rear crossbar on two rubber feet, bolted to the crossbar's
rear face by a wall (two M4) that also bridges the crossbar's lap joint, and a cover that screws down over the 60 x 55mm
board. The board sits on four 5mm standoffs (M3 heat-set inserts; the board's 53 x 48mm hole pattern is assumed), the
cover's four M3 countersunk screws go down through its roof into four posts of the tray (each with an insert). The
cover prints roof down; the tray flat. World axes."""
from aicad import M3, M3_FLAT, M3_HEATSET, M4, M4_HEATSET, Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, min_wall, mm, xyz
from layout import *

BOARD_PTS = [(sx * 26.5 * mm, sy * 24 * mm) for sx in (-1, 1) for sy in (-1, 1)]
POSTS = [(sx * 37.5 * mm, CTRL_YC + sy * 30 * mm) for sx in (-1, 1) for sy in (-1, 1)]
WALL_X = 58 * mm        # the tray wall's M4: 13mm outside the cover's edge so the key's hand clears the cover


class ControllerTray(Part):
    def build(self):
        self.plate = Box(CTRL_W, CTRL_D, TRAY_T).at(0 * mm, CTRL_YC, FOOT_H)
        self.wall = Box(2 * (WALL_X + 6 * mm), 5 * mm, 24 * mm).at(0 * mm, CTRL_Y0 - 2.5 * mm, FOOT_H)
        self.standoffs = Cylinder(4.5 * mm, STANDOFF_H).on(self.plate.top).at_each(
            [xyz(x=x, y=CTRL_YC + y) for x, y in BOARD_PTS])
        self.standoff_inserts = Holes(hole.insert(M3_HEATSET)).through(self.standoffs.top)
        self.posts = Cylinder(4 * mm, COVER_Z1 - COVER_ROOF - FOOT_H - TRAY_T).on(self.plate.top).at_each(
            [xyz(x=x, y=y) for x, y in POSTS])
        self.post_inserts = Holes(hole.insert(M3_HEATSET)).through(self.posts.top)
        self.port("board", self.standoff_inserts, hardware=M3_HEATSET)
        # the two M4 that bolt the wall to the rear bar: one each side of the bar's lap joint (the wall bridges it)
        self.bar_screw_l = Holes(hole.clearance(M4), at=[xyz(x=-WALL_X, z=FOOT_H + 7 * mm)]).through(self.wall.back)
        self.bar_screw_r = Holes(hole.clearance(M4), at=[xyz(x=WALL_X, z=FOOT_H + 7 * mm)]).through(self.wall.back)

    def checks(self):
        yield min_wall()


class ControllerCover(Part):
    print_direction = (0, 0, -1)

    def build(self):
        self.shell = Box(CTRL_W, CTRL_D - 0.4 * mm, COVER_Z1 - FOOT_H - TRAY_T).at(0 * mm, CTRL_YC, FOOT_H + TRAY_T)   # 0.2mm clear of the tray's wall
        self.cavity = Extrude(Sketch.rect(CTRL_W - 2 * COVER_WALL, CTRL_D - 0.4 * mm - 2 * COVER_WALL).on(self.shell.bottom, offset=xyz(x=0 * mm, y=CTRL_YC)),
                              COVER_Z1 - FOOT_H - TRAY_T - COVER_ROOF, cut=True)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"),
                            at=[xyz(x=x, y=y) for x, y in POSTS]).through(self.shell.top)
        # a vent grid over the board's parts: six 2mm slots on 4mm pitch (the roof prints on the bed: vertical cuts)
        for i in range(6):
            slot = Sketch.slot(30 * mm, 2 * mm, along="v").on(self.shell.top, offset=xyz(x=(i - 2.5) * 4 * mm, y=CTRL_YC))
            self.add(f"vent_{i}", Extrude(slot, COVER_ROOF, cut=True))
        self.cable_left = Holes(hole.bore(20 * mm, fit="slide"), COVER_WALL + 1 * mm, at=[xyz(y=CTRL_YC, z=FOOT_H + TRAY_T + 14 * mm)]).through(self.shell.left)
        self.cable_right = Holes(hole.bore(20 * mm, fit="slide"), COVER_WALL + 1 * mm, at=[xyz(y=CTRL_YC, z=FOOT_H + TRAY_T + 14 * mm)]).through(self.shell.right)

    def checks(self):
        yield min_wall()


__main_part__ = ControllerTray
