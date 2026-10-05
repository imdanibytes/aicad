"""A break-check for `aicad build`: the same horse with the joints' cuts left out, so every leg overlaps the beam
and its rail, and `no_interference` must fail."""
from aicad import meeting
from parts.sawhorse import Horse


class Uncut(Horse):
    def seat(self, leg):
        return meeting(leg, self.beam)

    def seat_cuts(self):
        return []

    def house(self, leg, rail):
        return meeting(leg, rail)


__main_part__ = Uncut
