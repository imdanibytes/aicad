"""Option: the chosen stool's structure with the treads in rebates across the tops of the sides (the side
flush with the tread, no lip) instead of dados under a lip. Kept out of parts/ to be compared with the chosen
design (`aicad compare`); see parts/step_stool.py."""
from aicad import Length, mm

from parts.step_stool import StepStool


class StepStoolRebated(StepStool):
    lip: Length = 0 * mm
    joint = "rebate"


__main_part__ = StepStoolRebated
