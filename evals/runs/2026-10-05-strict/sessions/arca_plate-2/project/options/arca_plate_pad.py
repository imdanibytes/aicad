"""Option 1 for the Arca-Swiss plate: no dowel, a cork pad's recess in the top instead (friction only).
Kept out of parts/ (aicad test builds every file there); compared with
aicad compare parts/arca_plate.py --option "pad options/arca_plate_pad.py"."""
from parts.arca_plate import ArcaPlate, Plate


class PadPlate(Plate):
    anti_twist = "pad"


class ArcaPlatePad(ArcaPlate):
    plate_class = PadPlate
    has_dowel = False


__main_part__ = ArcaPlatePad
