"""Option 2 for the battery box: the same four cells in two rows of two, end to end, instead of four side by side.
The same case, lid and snap; only the layout differs (see battery_box.py for the intake and the choice)."""
from parts.battery_box import BatteryBox, Case, Lid


class Case2x2(Case):
    rows = 2
    across = 2


class Lid2x2(Lid):
    rows = 2


class BatteryBox2x2(BatteryBox):
    rows = 2
    across = 2
    case_cls = Case2x2
    lid_cls = Lid2x2


__main_part__ = BatteryBox2x2
