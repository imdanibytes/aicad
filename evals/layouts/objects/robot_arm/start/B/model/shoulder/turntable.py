from aicad import Box, Holes, Part, mm, xyz

from model.dims import PLATE_T

TURNTABLE_R = 95 * mm  # the turntable's radius: carries the cheeks and the big J2 pulley's lower part, inside 240mm
CABLE_BORE = 20 * mm  # the hole in the turntable's middle, the large J1 pulley's bore: cables pass up through it


class Turntable(Part):
    """The 6mm aluminium plate that turns on J1, waterjet cut: a disc with the cable bore."""

    process = "cut"
    material = "aluminium_6061"

    def build(self):
        self.disc = Box(2 * TURNTABLE_R, 2 * TURNTABLE_R, PLATE_T)
        self.cable_bore = Holes(CABLE_BORE, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.disc.top)
        self.port("top", self.disc.top)
