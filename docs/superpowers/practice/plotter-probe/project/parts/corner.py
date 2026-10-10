"""A frame corner (PETG): one tower holding a Y rod's end, with half of a crossbar (the lap joint at x = 0 joins the
two halves; each half is under the 220mm bed). Modelled in world axes, printed flat on its underside (z = 5)."""
from aicad import M4, M4_HEATSET, Box, Datum, Holes, Part, hole, min_wall, mm, xyz
from layout import *
from parts.controller import WALL_X
from parts.plates import YIdlerPlate, YMotorPlate


class Corner(Part):
    sx = -1   # -1 left, +1 right
    sy = -1   # -1 front, +1 rear
    rod = "slide"   # how the Y rod's end sits: "press" (the one fixed end) or "slide"

    def build(self):
        sx, sy = self.sx, self.sy
        y_in = Y_F_IN if sy < 0 else Y_R_IN
        cy = y_in + sy * TOWER_D / 2
        self.cy = cy
        self.tower = Box(TOWER_W, TOWER_D, TOWER_Z1 - FOOT_H).at(sx * RY, cy, FOOT_H)
        # the crossbar half: from the tower's inner side to 12.5mm past the middle (the lap)
        x_a = sx * BLK_IN
        x_b = sx * LAP / 2
        self.bar = Box(abs(x_a - x_b), TOWER_D, BAR_H).at((x_a + x_b) / 2, cy, FOOT_H)
        # the lap, a half-lap in plan: the right half takes the layer at smaller y (its screws go in from that face,
        # +y, so the heads face the front: out on the front bar, toward the paper on the rear bar, never behind the
        # controller), the left half the layer at larger y; both vertical, so both halves print flat
        half = TOWER_D / 2
        layer_dir = -1 if sx > 0 else 1
        self.lap = Box(LAP, half, BAR_H).at(0 * mm, cy + layer_dir * half / 2, FOOT_H)
        pts = [xyz(x=-LAP / 4, z=FOOT_H + BAR_H / 2), xyz(x=LAP / 4, z=FOOT_H + BAR_H / 2)]
        if sx > 0:   # screws go in through the layer's outside face (y smaller)
            self.lap_screws = Holes(hole.clearance(M4), at=pts).through(self.lap.front)
        else:        # nut traps open at the layer's face toward the other half (the lap interface, also facing -y)
            self.lap_traps = Holes(hole.nut_trap(M4), at=pts).through(self.lap.front)
        if sy > 0:   # the controller tray's wall bolts to the rear bar's rear face: an M4 insert each side of the lap
            self.rear_face = Datum.frame(at=(0 * mm, Y_R_IN + TOWER_D, 0 * mm), normal="+y")
            self.tray_inserts = Holes(hole.insert(M4_HEATSET), at=[xyz(x=sx * WALL_X, z=FOOT_H + 7 * mm)]).through(self.rear_face)
        # the front-right tower carries the Y motor's plate, the rear-right one the Y idler's
        if sx > 0:
            attach = YMotorPlate.attach if sy < 0 else YIdlerPlate.attach
            self.plate_inserts = Holes(hole.insert(M4_HEATSET), at=[xyz(x=x, y=y) for x, y in attach]).through(self.tower.top)
            self.port("plate_seat", self.tower.top, load="down")   # the plate, its motor or idler stack and slider

    def checks(self):
        yield min_wall()


class CornerFL(Corner):
    sx, sy, rod = -1, -1, "press"


class CornerFR(Corner):
    sx, sy, rod = 1, -1, "slide"


class CornerRL(Corner):
    sx, sy, rod = -1, 1, "slide"


class CornerRR(Corner):
    sx, sy, rod = 1, 1, "slide"


__main_part__ = CornerFL
