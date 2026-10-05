"""Option 2 for the battery box's lid: a rigid lid pressed into the case by crush ribs on its edges (a friction fit),
instead of snap arms riding into grooves. Same cells, same cavity; the lid has no slits, the case no grooves, and
the four ribs are the beads with 0.15mm of squeeze, so aicad compare shows what the fit costs."""
from aicad import Length, mm
from parts.battery_box import BatteryBox, Case, Lid


class FrictionCase(Case):
    grooves = False  # a plain wall for the ribs to press on


class FrictionLid(Lid):
    arms = False  # no slits: the plate is one rigid piece


class FrictionBox(BatteryBox):
    case_class = FrictionCase
    lid_class = FrictionLid
    catch: Length = 0.4 * mm  # the ribs stand 0.15mm past the wall (0.4mm less the 0.25mm side gap)


__main_part__ = FrictionBox
