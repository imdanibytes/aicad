from aicad import Assembly, Box, Part, mm, no_interference


class Fin(Part):
    def build(self):
        self.body = Box(20 * mm, 0.3 * mm, 10 * mm)


class Small(Assembly):
    def build(self):
        self.fins = Fin().at_each([(i * 5 * mm, 0 * mm, 0 * mm) for i in range(2)])
        self.blocks = Fin().at_each([(i * 0.1 * mm, 20 * mm, 0 * mm) for i in range(5)])

    def checks(self):
        yield no_interference(self.blocks, self.blocks)


__main_part__ = Small
