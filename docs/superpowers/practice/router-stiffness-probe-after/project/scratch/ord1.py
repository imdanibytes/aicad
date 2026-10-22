from aicad import *
from parts.router import Router as R0

class Router(R0):
    def checks(self):
        y = self.y
        clips = [self.y_back, self.x_cable_c1, self.x_left, self.x_corner, self.x_drop, self.foot, self.drop]
        order = clips + [self.board, self.tray, self.x, self.brackets_r, self.brackets_l, self.left,
                         y.spoil, y.nut, y.motor, y.coupler, y.screw, y.plate, y.carriages, y.bk, y.bf, y.mplate, y.rails]
        yield reach(y.bed.mount_taps, without=order, name="o_all")

__main_part__ = Router
