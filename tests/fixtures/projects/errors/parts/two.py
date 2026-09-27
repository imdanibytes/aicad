from aicad import Box, Part, mm


class Alpha(Part):
    def build(self):
        self.body = Box(1 * mm, 1 * mm, 1 * mm)


class Beta(Part):
    def build(self):
        self.body = Box(1 * mm, 1 * mm, 1 * mm)


def helper():
    return 1
