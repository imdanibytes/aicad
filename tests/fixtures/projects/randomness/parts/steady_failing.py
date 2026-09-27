"""Deterministic, with a check that always fails and a thin wall (a
warning): neither makes the determinism check skip or report (spec §5.4)."""
from aicad import Box, Part, check, mm


class SteadyFailing(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 0.2 * mm)

    def checks(self):
        yield check("always fails", False)
