"""Option 2 for the battery box: the same box and cells, the lid held by friction alone.

No snap beams and no grooves: the lid's two lip rails sit 0.1mm off the inner walls and hold it by
friction (a tighter lip than the 0.2mm of the chosen design). Kept out of parts/ so `aicad test` does not
build it; `aicad compare parts/battery_box.py --option "friction options/friction_lid.py"` sets the
two side by side."""
from aicad import Length, mm
from parts.battery_box import BatteryBox, Case, Lid


class FrictionCase(Case):
    snaps = False


class FrictionLid(Lid):
    snaps = False
    lip_gap: Length = 0.1 * mm


class FrictionBox(BatteryBox):
    case_cls = FrictionCase
    lid_cls = FrictionLid


__main_part__ = FrictionBox
