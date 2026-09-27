"""A child part in its own file, so its sources name another file."""
from aicad import Box, Part, mm


class Block(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
