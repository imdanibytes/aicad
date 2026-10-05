"""Option 2 for the Arca-Swiss plate: no pin; a 1mm cork pad bonded in a shallow
recess on the camera face, so friction under the screw's preload stops the
twist. Kept out of parts/ (options/ is not built by `aicad test`); it is compared
with the pinned plate by `aicad compare parts/arca_plate.py --option "cork options/cork_pad.py"`."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from parts.arca_plate import ArcaPlate  # noqa: E402

from aicad import Extrude, Length, Sketch, gap, mm  # noqa: E402


def rounded_rect(w, h, r):
    x, y = w / 2, h / 2
    return (Sketch.path(start=(-x, -y)).line_to((x, -y)).fillet(r).line_to((x, y)).fillet(r)
            .line_to((-x, y)).fillet(r).close(fillet=r))


class CorkPlate(ArcaPlate):
    pad_w: Length = 22 * mm
    pad_l: Length = 76 * mm
    pad_d: Length = 0.8 * mm  # the recess's depth: the 1mm cork stands 0.2mm proud
    corner: Length = 4 * mm  # about 1.3 times a 6mm cutter's radius (typical)

    def anti_twist(self, p):
        self.recess = Extrude(rounded_rect(self.pad_w, self.pad_l, self.corner).on(p.side["top"]), self.pad_d, cut=True)

    def screw_exit(self, p):
        return self.recess.end  # the screw's hole opens in the recess's floor

    def anti_twist_checks(self):
        yield gap(self.recess.end, self.plate.side["top"], at_least=self.pad_d - 0.05 * mm,
                  at_most=self.pad_d + 0.05 * mm)
