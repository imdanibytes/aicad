"""A part file with no project.toml above it: its root is its own directory."""
from aicad import Box, Part, mm


class Solo(Part):
    def build(self):
        self.body = Box(5 * mm, 5 * mm, 5 * mm)
