from aicad import Assembly, Length, mm, deg
from scratch.y1 import YAxis


class Both90(Assembly):
    def build(self):
        self.y = YAxis().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)


__main_part__ = Both90
