from aicad import Assembly
from aicad.parts import DcMotor


class M(Assembly):
    def build(self):
        self.motor = DcMotor("42BLF01")
