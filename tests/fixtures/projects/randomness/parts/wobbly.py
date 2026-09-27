"""A fixture part that breaks the determinism contract on purpose (spec
§5.4): its height depends on `random.random()`, so two builds never match.
Used by `tests/test_determinism.py`."""
import random

from aicad import Box, Part, mm


class Wobbly(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, (5 + random.random()) * mm)


__main_part__ = Wobbly
