"""One Strandbeest leg on its upright: Jansen's linkage at 2x, printed bars on M3 pins, turned by a hand crank.

The leg is built at the crank angle `crank` (-o crank=45deg): aicad has no linkage kit, so kin.py solves
the closed loop and the parts are placed from the solution (parts/linkage.py: Mechanism).
"""
from aicad import Angle, Assembly, deg, mm
from linkage import Mechanism


class OneLeg(Assembly):
    crank: Angle = 0 * deg

    def build(self):
        # the linkage is drawn in x, y with z out of the upright; stand it up: y becomes up, z toward the viewer (-y)
        self.mech = Mechanism(crank=self.crank).at(0 * mm, 0 * mm, 0 * mm, axis="-y")


__main_part__ = OneLeg
