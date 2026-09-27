"""Nondeterministic like `wobbly.py`, and its check always fails: the
determinism check must still compare the two builds (spec §5.4)."""
import random

from aicad import Box, Part, check, mm


def _height() -> float:
    draws = getattr(random, "_wobbly_failing_draws", 0)
    random._wobbly_failing_draws = draws + 1
    return 5 + random.random() + (10 if draws % 2 else 0)


class WobblyFailing(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, _height() * mm)

    def checks(self):
        yield check("always fails", False)
