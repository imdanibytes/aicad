"""A part whose build() spins in C code holding the GIL, as OpenCascade
can: a catastrophically backtracking regular expression (hours of work)."""
import re

from aicad import Box, Part, mm


class Spins(Part):
    def build(self):
        re.match(r"(a+)+$", "a" * 60 + "b")
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
