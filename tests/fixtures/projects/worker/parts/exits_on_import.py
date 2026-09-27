"""A part file that exits the process while it is imported."""
import sys

from aicad import Box, Part, mm

sys.exit(4)


class Never(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
