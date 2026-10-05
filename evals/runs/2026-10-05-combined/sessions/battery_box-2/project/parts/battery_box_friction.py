"""Option 2 for the battery box: the same box with a friction lid (no snap arms, no grooves).

The lid's two rails are 0.1mm clear of the long walls and hold it by friction alone;
the lid is as long as the case, not 3.8mm longer for the arms. It is built so `aicad
compare parts/battery_box.py --option "friction parts/battery_box_friction.py"` can set
it beside option 1 (the snap lid). It is not the chosen design: a printer cannot hold
0.1mm reliably, so the lid either falls off or jams, and nothing holds it positively."""
from aicad import Length, mm
from parts.battery_box import BatteryBox, Case, Lid


class FrictionCase(Case):
    grooves = False


class FrictionLid(Lid):
    arms = False
    gap: Length = 0.1 * mm


class FrictionBatteryBox(BatteryBox):
    case_cls = FrictionCase
    lid_cls = FrictionLid
    rail_gap = (0.05 * mm, 0.15 * mm)


__main_part__ = FrictionBatteryBox
