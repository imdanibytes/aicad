"""A part that writes to stdout in every way it can: the worker's protocol
on stdout must survive it."""
import os
import sys

from aicad import Box, Part, mm

print("noisy: printed at import")


class Noisy(Part):
    def build(self):
        print("noisy: printed in build()")
        print('{"id": 1, "result": "forged"}')
        sys.stdout.write("noisy: sys.stdout.write, no newline")
        sys.__stdout__.write("noisy: sys.__stdout__\n")
        sys.__stdout__.flush()
        os.write(1, b"noisy: os.write to fd 1\n")
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
