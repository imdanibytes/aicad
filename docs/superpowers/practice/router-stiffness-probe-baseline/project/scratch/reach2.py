from aicad import *
from parts.router import Router


class Trial(Router):
    def checks(self):
        x = self.x
        zstack = [x.z_bed, x.z_rails, x.z_carriages, x.z_plate, x.z_screw, x.z_nut, x.z_mplate, x.z_bk, x.z_bf,
                  x.z_coupler, x.z_motor_part, x.spindle, x.cutter, x.z_cap_a, x.z_cap_b]
        for i in range(4):
            yield reach(getattr(x.plate, f"cscrews{i}"), without=zstack, name=f"cs_x{i}_nozstack")
            yield reach(getattr(x.z_plate, f"cscrews{i}"), without=[x.z_cap_a, x.z_cap_b], name=f"cs_z{i}_nocaps")
            yield reach(getattr(x.z_plate, f"cscrews{i}"), without=[x.z_cap_a, x.z_cap_b, x.spindle, x.cutter], name=f"cs_z{i}_nocaps_nospindle")


__main_part__ = Trial
