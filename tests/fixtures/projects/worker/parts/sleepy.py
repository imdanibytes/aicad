"""A part whose build() takes far longer than a short worker timeout."""
import time

from aicad import Box, Part, mm


class Sleepy(Part):
    def build(self):
        time.sleep(60)
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
