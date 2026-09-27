"""A fixture part that breaks the determinism contract on purpose (spec
§5.4): its height depends on `random.random()`, so two builds never match.
Used by `tests/test_determinism.py`.

Every other draw adds 10mm on top (the count lives on the `random` module,
which a fresh import of this file does not reset), so the two builds of a
determinism check always differ by far more than any rounding tolerance."""
import random

from aicad import Box, Part, mm


def _height() -> float:
    draws = getattr(random, "_wobbly_draws", 0)
    random._wobbly_draws = draws + 1
    return 5 + random.random() + (10 if draws % 2 else 0)


class Wobbly(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, _height() * mm)


__main_part__ = Wobbly
