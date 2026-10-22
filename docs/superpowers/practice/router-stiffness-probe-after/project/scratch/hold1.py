from aicad import *
from parts.router import Router as R0

class Router(R0):
    def checks(self):
        yield holds(self.y.plate, self.y.carriages, self.y.rails, self.y.bed, self.base, self.y.nut, self.y.screw, self.y.bk, name="hold_y")
        yield holds(self.x.plate, self.x.carriages, self.x.rails, self.x.bed, self.x.mplate, self.left, self.base, name="hold_x")

__main_part__ = Router
