"""Option 2 for the switch plate: a hollow-back plate like a moulded
commercial one, a 1.5mm face on a 5mm deep rim. Kept out of parts/ (it does
not pass its checks: that is what the comparison shows)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "parts"))
from switch_plate import SwitchPlate  # noqa: E402
from aicad import Extrude, Length, Sketch, mm  # noqa: E402


class RimmedPlate(SwitchPlate):
    thick: Length = 6.5 * mm  # 1.5mm face + 5mm rim
    seat: Length = 0.4 * mm
    rim: Length = 4 * mm  # the rim's width, on the bed

    def build(self):
        super().build()
        inside = Sketch.rect(self.width - 2 * self.rim, self.height - 2 * self.rim)
        self.pocket = Extrude(inside.on(self.plate.start), 5 * mm, cut=True)


__main_part__ = RimmedPlate
