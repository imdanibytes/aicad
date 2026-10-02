from aicad import Box, Part, mm


class Plate(Part):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 2 * mm)
