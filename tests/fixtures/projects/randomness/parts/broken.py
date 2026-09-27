"""A part whose build() raises: the determinism check returns its error."""
from aicad import Part


class Broken(Part):
    def build(self):
        raise ValueError("nope")
