from aicad import Assembly, mm
from parts.impeller import Shroud, Wheel


class W(Assembly):
    def build(self):
        self.wheel = Wheel()
        self.shroud = Shroud().at(0 * mm, 0 * mm, 18.5 * mm)
