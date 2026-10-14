"""Trial: holds() across the gantry with a tip load."""
from aicad import *
from parts.router import Router, CUT


class Trial(Router):
    def checks(self):
        tip = self.x.cutter.tip
        x, z = self.x, self.x
        yield holds(x.z_plate, x.z_carriages, x.z_rails, x.z_bed, x.plate, x.carriages, x.rails, x.bed,
                    self.left, x.mplate, self.brackets_l, self.brackets_r, self.base, loads=Load(tip, (0 * N, 30 * N, 0 * N), kind="short"),
                    supports=Support(self.base, "feet"), name="gantry-y")


__main_part__ = Trial
