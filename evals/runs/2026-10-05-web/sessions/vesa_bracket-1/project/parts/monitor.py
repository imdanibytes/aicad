"""The user's 24-inch monitor, as a context part: a block of its outside size
with its four VESA M4 holes in the back. It is bought, not made; it is here so
the bracket's pattern, the clearance under the shelf and the weight are
measured against something."""
from aicad import M4, Bolt, Box, Holes, Length, Part, check, mm


class Monitor(Part):
    process = "none"
    material = "monitor"  # project.toml: the density that makes this block weigh 4kg
    width: Length = 540 * mm  # assumed: a 24in 16:9 panel is 531 x 299mm (thesize.net); with the bezel
    height: Length = 325 * mm  # assumed: panel, bezel and the lower chin
    thickness: Length = 45 * mm  # assumed: the panel's body without its stand
    vesa: Length = 100 * mm  # given
    thread_depth: Length = 8 * mm  # assumed: the monitor's M4 threads; screws must not reach further
    pitch: Length = 0.7 * mm  # M4 coarse pitch (ISO 261)
    screw: Bolt = M4

    def build(self):
        self.body = Box(self.width, self.thickness, self.height)
        # the back face: n +y, u -x, v +z; the pattern is at its middle (assumed: the VESA centre is the panel's)
        pat = [(u, v) for u in (-self.vesa / 2, self.vesa / 2) for v in (-self.vesa / 2, self.vesa / 2)]
        self.threads = Holes(self.screw.d - self.pitch, self.thread_depth, at=pat).through(self.body.back)
        self.port("pattern", self.threads, face=self.body.back, hardware=self.screw)
        self.port("top", self.body.top)

    def checks(self):
        yield check("the VESA pattern is 100 x 100mm, given", self.vesa == 100 * mm)


__main_part__ = Monitor
