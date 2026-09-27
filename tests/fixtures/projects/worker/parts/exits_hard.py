"""A part whose build() ends the process with os._exit(3), past any
Python handler: the worker exits, it is not killed by a signal."""
import os

from aicad import Box, Part, mm


class ExitsHard(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        os._exit(3)
