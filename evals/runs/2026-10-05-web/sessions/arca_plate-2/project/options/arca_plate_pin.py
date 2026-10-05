"""Option 2 for the Arca-Swiss plate (parts/arca_plate.py): no stop lip, a 3mm
dowel pressed into the top face 7mm from the front end, standing proud to
engage a hole in the camera's base. The full 90mm of flat top; but it needs the
camera to have the hole, which many do not. Kept out of parts/ so aicad test
builds only the chosen design; `aicad compare` builds both."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from parts.arca_plate import ArcaPlate  # noqa: E402

from aicad import Holes, Length, check, fit, min_wall, mm  # noqa: E402


class ArcaPlatePin(ArcaPlate):
    lip_h: Length = 0 * mm
    lip_t: Length = 0 * mm
    pin_d: Length = 3 * mm  # the anti-twist dowel, a standard 3mm, pressed in
    pin_x: Length = -38 * mm  # 7mm from the front end

    def build(self):
        super().build()
        self.pin_hole = Holes(fit(self.pin_d, "close"), 4 * mm, at=[(self.pin_x, 0 * mm)]).through(self.plate.top)  # H7 dowel hole (close, +0.01mm)

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("the dowel hole is H7: 3.0 to 3.010mm (the project's close fit)", fit(self.pin_d, "close") == 3.01 * mm)


__main_part__ = ArcaPlatePin
