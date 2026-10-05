"""Option 2 for the Arca-Swiss plate: an anti-twist dowel pin instead of the stop lip.

The same dovetail, screw and counterbore as parts/arca_plate.py, 90mm over
all, with a 3mm H7 hole in the camera face 25mm from the screw for a dowel
that enters a matching hole in the camera. It needs a camera with that hole
(the user named no camera): kept out of parts/ and passed to aicad compare."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "parts"))
from arca_plate import ArcaPlate  # noqa: E402

from aicad import Holes, Length, check, fit, gap, mm  # noqa: E402


class ArcaPlatePin(ArcaPlate):
    pin_d: Length = 3 * mm
    pin_offset: Length = 25 * mm  # from the screw, along the plate (typical)

    @property
    def tail(self):
        return 0 * mm

    def build_stop(self, top, neck_width):
        self.pin = Holes(fit(self.pin_d, "close"), 4 * mm, at=[(self.pin_offset, 0 * mm)]).through(top)  # H7: a dowel's hole

    def stock_top(self):
        return self.plate.side["top"]

    def stop_checks(self):
        yield gap(self.pin.wall, self.hole.wall, at_least=15 * mm)
        yield check("the dowel's hole is H7: 3.00 to 3.01mm (close = +0.01mm)", fit(self.pin_d, "close") <= self.pin_d + 0.011 * mm)


__main_part__ = ArcaPlatePin
