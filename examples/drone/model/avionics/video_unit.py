"""The video transmitter, a bought unit."""
from aicad import A, M2, Box, Datum, Holes, Part, Power, V, g, hole, mm, xyz
from model.dims import VIDEO
from model.power.leads import DJI_PLUG, JST_GH

SIDE, HIGH = 33.5, 13.0


class VideoUnit(Part):
    """DJI's O4 Air Unit Pro without its camera. It makes most of the small electronics' heat, so it is screwed flat to the
    plate it hangs under. Its top at z 0."""

    process, material = "none", "aluminium_6061"
    weighs = 28 * g          # 32g with its camera, less the camera's 8.2g, and two antennas of 2.1g each (the split is assumed)
    designation = "DJI O4 Air Unit Pro, transmitter and antennas"
    source = "dji.com's specifications: 33.5 x 33.5 x 13mm, 7.4 to 26.4V, -10 to 40°C"

    def build(self):
        self.body = Box(SIDE * mm, SIDE * mm, HIGH * mm).at(0 * mm, 0 * mm, -HIGH * mm)
        self.screw_holes = Holes(hole.tapped(M2), at=[xyz(x=u * VIDEO * mm, y=v * VIDEO * mm) for u in (-1, 1) for v in (-1, 1)],
                                 depth=5 * mm).through(self.body.top)
        self.port("top", self.body.top)
        self.power_at = Datum.frame(at=(SIDE / 2 * mm, -9.5 * mm, -HIGH / 2 * mm), normal="+x")
        self.port("power", self.power_at, hardware=DJI_PLUG, power=Power.into((7.4 * V, 26.4 * V), amps=0.67 * A, basis="assumed"))
        self.camera_at = Datum.frame(at=(9 * mm, -SIDE / 2 * mm, -HIGH / 2 * mm), normal="-y")
        self.port("camera", self.camera_at, hardware=JST_GH)
