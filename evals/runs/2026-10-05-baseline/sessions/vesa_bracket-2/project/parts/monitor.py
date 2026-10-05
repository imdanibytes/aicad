"""The 24-inch monitor as a bought-in block: what the bracket carries (a context
part, not made). Its back is the VESA MIS-D pattern, four M4 holes 100 x 100mm
(given), centred on the back (assumed). 540 x 60 x 330mm is a typical 24-inch
panel without its stand (assumed), and `[materials.monitor]` in project.toml
gives the block the user's 4kg."""
from aicad import M4, Bolt, Box, Holes, Length, Part, mm


class Monitor(Part):
    process = "none"  # bought in
    material = "monitor"
    width: Length = 540 * mm
    thick: Length = 60 * mm
    height: Length = 330 * mm
    vesa_pitch: Length = 100 * mm  # VESA MIS-D 100 x 100 (given)
    pitch: Length = 0.7 * mm  # M4's coarse pitch (ISO 261)
    hole_depth: Length = 10 * mm  # the VESA threaded holes' usable depth (typical)
    bolt: Bolt = M4

    def build(self):
        self.body = Box(self.width, self.thick, self.height)
        h = self.vesa_pitch / 2
        self.holes = Holes(self.bolt.d - self.pitch, self.hole_depth,
                           at=[(u, v) for u in (-h, h) for v in (-h, h)]).through(self.body.back)  # tapped M4 inserts
        self.port("vesa", self.holes, hardware=self.bolt)
        self.port("back", self.body.back, load="up")  # the bracket holds the monitor up, along its back
        self.port("top", self.body.top)

    def checks(self):
        yield from ()


__main_part__ = Monitor
