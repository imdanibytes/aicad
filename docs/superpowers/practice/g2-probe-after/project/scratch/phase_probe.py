from aicad import Angle, Assembly, deg, joint, mm, no_interference
from parts.carriage import Carriage, ThumbScrew


class Probe(Assembly):
    phase: Angle = 0*deg
    lift: float = 1.5

    def build(self):
        self.carriage = Carriage()
        self.screw = ThumbScrew()
        joint(self.carriage.lock, self.screw.seat, offset=(0*mm, 0*mm, 1.5*mm), turn=self.phase)

    def checks(self):
        yield no_interference(self.screw, self.carriage)


__main_part__ = Probe
