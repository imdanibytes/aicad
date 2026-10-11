from aicad import Box, Length, Part, mm


class Slab(Part):
    """A plain printed block for the option sketches (PETG)."""
    dx: Length = 10 * mm
    dy: Length = 10 * mm
    dz: Length = 10 * mm

    def build(self):
        self.body = Box(self.dx, self.dy, self.dz)
