"""The lamp's range of motion: the lamp without its springs, both arms swept over their whole range.

turns_ok sweeps the links as rigid bodies; a spring between a still anchor and a moving tail stretches, which no
rigid sweep can follow, so the springs are left out here and their lines are checked against the nuts in their
layers by lamp.py's own checks."""
from aicad.kits import mech
from parts.lamp import Lamp


class LampSweep(Lamp):
    """The lamp, springs left out: its two arms' ranges swept."""

    DRAW_SPRINGS = False

    def checks(self):
        yield mech.turns_ok(self, self.lower)
        yield mech.turns_ok(self, self.upper)


__main_part__ = LampSweep
