"""Option 2, for aicad compare: the same box and cells with a plain drop-in lid, no snap tongues and no groove,
held by friction and the rim alone. Kept in parts/ because it builds and passes every check; the chosen design is
parts/battery_box.py (see its docstring for why)."""
from aicad import Length, mm
from parts.battery_box import BatteryBox, Case, Lid


class FrictionCase(Case):
    snaps = False


class FrictionLid(Lid):
    snaps = False


class FrictionBox(BatteryBox):
    case_kind, lid_kind = FrictionCase, FrictionLid


__main_part__ = FrictionBox
