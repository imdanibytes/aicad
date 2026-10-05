"""An option for `aicad compare`: the legs splay across only (a plain A-frame at each end), their faces square
along the beam. The wood kit reads a leg's thickness from its bounding box and refuses the beam's bird's mouth
in a leg with square sides, so the cuts are written out with `Cut`."""
from aicad import Angle, Cut, Length, deg, mm
from parts.sawhorse import Horse


class AcrossOnly(Horse):
    splay_along: Angle = 0 * deg
    leg_x: Length = 420 * mm  # the feet stand as near the beam's ends as the splayed legs' do

    def seat(self, leg):
        return Cut(leg, by=self.beam)

    def seat_cuts(self):
        return [self.seat_pp, self.seat_pm, self.seat_mp, self.seat_mm]

    def house(self, leg, rail):
        return Cut(leg, by=rail)


__main_part__ = AcrossOnly
