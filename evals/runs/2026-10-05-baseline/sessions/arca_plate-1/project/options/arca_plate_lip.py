"""Option 2 for the Arca-Swiss plate: no pin; a 2mm lip at each end of the top,
the camera's 90mm base sitting between them, so the plate is 96mm long and cut
from 14mm bar (the lips stand 2mm above the 12mm plate). Compared with the
chosen pin plate by `aicad compare`; it stays out of parts/."""
from aicad import Assembly, Length, mm
from parts.arca_plate import Plate


class LipPlate(Plate):
    anti_twist = "lip"
    length: Length = 96 * mm  # 90mm of camera base between two 3mm lips
    stock_t: Length = 14 * mm
    stock_l: Length = 101 * mm


class ArcaPlateLip(Assembly):
    def build(self):
        self.plate = LipPlate()


__main_part__ = ArcaPlateLip
