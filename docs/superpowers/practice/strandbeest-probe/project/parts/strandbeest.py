"""A Strandbeest on a desk: two of Jansen's legs on one crank axle, 180 degrees out of phase.

The upright plate stands in a floor plate. One leg is in front of the upright, one behind it, both on the same
6mm D-shaft axle (the back crank's D flat is turned 180 degrees from the front's), both pivoting on one M3
through the plate. The hand crank is the grip on the front leg's crank pin. Build it at any crank angle:
-o crank=45deg (aicad has no linkage kit: kin.py solves the loop, parts/linkage.py places the parts).
"""
from aicad import Angle, Assembly, deg, mm
from linkage import Mechanism


class TwoLegs(Mechanism):
    BACK = True


class Strandbeest(Assembly):
    crank: Angle = 0 * deg

    def build(self):
        # the linkage is drawn in x, y with z out of the upright; stand it up: y becomes up, z toward the viewer (-y)
        self.mech = TwoLegs(crank=self.crank).at(0 * mm, 0 * mm, 0 * mm, axis="-y")


__main_part__ = Strandbeest
