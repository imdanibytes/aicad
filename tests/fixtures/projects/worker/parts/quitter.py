"""Parts whose user code tries to end the process: a build must turn that
into a `user-code-error`, never a dead worker (spec §5.6)."""
import sys

from aicad import Box, Part, mm


class Quitter(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        sys.exit(3)


class CheckQuitter(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)

    def checks(self):
        sys.exit("bye")


class Interrupted(Part):
    def build(self):
        raise KeyboardInterrupt
