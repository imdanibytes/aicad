"""Option A, the chosen design, bracket only: the 80 x 80 x 8 angle and the 6mm
plate, bolted. parts/vesa_bracket.py is the same with the shelf and the monitor
placed; this file leaves them out, so `aicad compare` sets the two structures
side by side on the bracket alone."""
from aicad import Assembly, deg, joint, no_interference

from parts.vesa_bracket import Angle, Plate


class TwoPiece(Assembly):
    def build(self):
        self.angle = Angle()
        self.plate = Plate()
        joint(self.angle.leg_fixings, self.plate.bolts, turn=0 * deg)

    def checks(self):
        yield no_interference(self.angle, self.plate)


__main_part__ = TwoPiece
