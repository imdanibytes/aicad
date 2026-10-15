from aicad import *
from parts.router import Router as R0

class Router(R0):
    def checks(self):
        x, z = self.x, self.x.z
        order = [x.mast, x.riser, z.cap_a, z.cap_b, z.cutter, z.spindle, z.nut, z.motor, z.coupler, z.plate, z.screw, z.bk, z.bf, z.carriages, z.rails]
        yield reach(z.bed.mount_taps, without=order, name="o_z")
        order2 = [x.mast, x.riser, x.z, x.nut, x.motor, x.coupler, x.screw, x.plate, x.bk, x.bf, x.carriages, x.rails]
        yield reach(x.mplate.bed_screws, without=order2, name="o_x")

__main_part__ = Router
