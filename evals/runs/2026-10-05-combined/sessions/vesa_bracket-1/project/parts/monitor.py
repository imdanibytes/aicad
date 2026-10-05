"""The 24-inch monitor, as a block: a context part, bought in, only there to
show the bracket's load and clearances. 540 x 45 x 330mm is a typical 24-inch
panel in its bezel (assumed); its density is set in project.toml so it weighs
the 4kg the user gave. Its back carries the VESA 100 x 100 pattern, four M4
threaded holes (the monitor's own thread), centred on the block (assumed)."""
from aicad import M4, Bolt, Box, Holes, Length, Part, mm

from parts.bracket import VESA_PITCH


class Monitor(Part):
    process = "none"  # bought in
    material = "monitor_standin"  # 0.5g/cm3: this block weighs 4kg
    width: Length = 540 * mm
    depth: Length = 45 * mm
    height: Length = 330 * mm
    thread_depth: Length = 10 * mm  # the monitor's tapped depth (typical, VESA: 8 to 10mm)
    screw: Bolt = M4

    def build(self):
        self.body = Box(self.width, self.depth, self.height)
        half = VESA_PITCH / 2
        # the back's frame: n +y, u -x, v +z, at the middle; the pattern is symmetric
        self.threads = Holes(self.screw.d - 0.7 * mm, self.thread_depth,
                             at=[(u, v) for u in (-half, half) for v in (-half, half)]).through(self.body.back)
        self.port("vesa", self.body.back, load="up")  # the bracket holds it up, along the face
        self.port("vesa_screws", self.threads, hardware=self.screw)
        self.port("top", self.body.top)


__main_part__ = Monitor
