"""The CoreXY printer's XY motors, sized. Motor A turns with x - y and B with x + y, so each moves the toolhead (and,
along Y, the gantry) along a diagonal; aicad's belt link is a Train of (belt, pulley, Slide of the part holding its
clamps), so each motor gets a diagonal Slide of the toolhead carrying the whole moving mass: a conservative load (the
hand calculation is in the report). They are kept out of the machine's own file: a Slide along a diagonal, kept in
build(), would be sampled by cables_ok together with X and Y, a pose the machine cannot reach. This file runs only the
drives' checks (the machine's other checks are in parts/corexy.py, corexy_motion.py and corexy_frame.py)."""
from aicad import Length, mm, s
from aicad.kits import mech

from lib.machine import CoreXY


class CoreXYDrives(CoreXY):
    only: Length = 1 * mm

    def build(self):
        super().build()
        moving = [self.end_l, self.end_r, self.ycar_l, self.ycar_r, self.xrail, self.xcar, self.hotend, self.fan,
                  self.axle_gl, self.g_l_b1, self.g_l_b2, self.g_l2, self.axle_gr, self.g_r, self.axle_gr2, self.g_r2_b1,
                  self.g_r2_b2, self.xbeam] + [n for k, n in self.beams.nuts.items() if "_xbeam_" in k]
        self.diag_a = mech.Slide(self.toolhead, along=(1, -1, 0), range=(-100 * mm, 100 * mm), at=0 * mm, carried=moving)
        self.diag_b = mech.Slide(self.toolhead, along=(1, 1, 0), range=(-100 * mm, 100 * mm), at=0 * mm, carried=moving)

    def xy_drives(self, accel, speed):
        yield mech.drives(self.motor_a, mech.Train([(self.belt1, self.pulley_a, self.diag_a)]), accel=accel, speed=speed)
        yield mech.drives(self.motor_b, mech.Train([(self.belt2, self.pulley_b, self.diag_b)]), accel=accel, speed=speed)


__main_part__ = CoreXYDrives
