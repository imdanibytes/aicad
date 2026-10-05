"""Option 3 of parts/battery_box.py: the same box with a friction lid. The lid is a plate with a lip and no
snap beams, and the case has no grooves. Kept out of parts/, since `aicad test` builds every file there:

    aicad compare parts/battery_box.py --option "friction options/friction_box.py"
"""
from parts.battery_box import BatteryBox, Case, Lid


class PlainCase(Case):
    snaps = False


class FrictionLid(Lid):
    snaps = False


class FrictionBox(BatteryBox):
    case_cls = PlainCase
    lid_cls = FrictionLid


__main_part__ = FrictionBox
