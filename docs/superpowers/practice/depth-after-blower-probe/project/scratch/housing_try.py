from aicad import Assembly
from parts.housing import BackHalf, FrontHalf


class H(Assembly):
    def build(self):
        self.back = BackHalf()
        self.front = FrontHalf()
