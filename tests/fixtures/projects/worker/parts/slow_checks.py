"""A part that builds at once but whose checks() hang."""
import time

from aicad import Box, Part, check, mm


class SlowChecks(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def checks(self):
        time.sleep(60)
        yield check("never", True)
