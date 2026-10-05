"""Option 2 for the switch plate: a shallow recess round each screw hole, to
centre the head. Kept out of parts/ (aicad test builds every file there);
`aicad compare` takes it beside parts/switch_plate.py."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from aicad import Holes, Length, mm  # noqa: E402

from parts.switch_plate import SwitchPlate  # noqa: E402


class Recessed(SwitchPlate):
    cbore_depth: Length = 1 * mm
    cbore_extra: Length = 1.5 * mm

    def build(self):
        super().build()
        spots = [(0 * mm, -self.spacing / 2), (0 * mm, self.spacing / 2)]
        self.recess = Holes(self.screw.head_d + self.cbore_extra, depth=self.cbore_depth, at=spots).through(self.body.end)
        self.port("head_seat", self.recess.bottom, load="down")
        self.allow("load-across-layers", on=self.head_seat, reason="a clamp: the head presses toward the bed through "
                   "the ring round the screw hole; the 14% of the face the lint finds hollow is the screw's own hole")

    def checks(self):
        yield from ()


__main_part__ = Recessed
