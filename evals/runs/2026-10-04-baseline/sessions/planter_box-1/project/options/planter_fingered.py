"""The option to the planter: the same posts, floor and walls, with finger-jointed corners
instead of rebates (a table saw and a finger jig). Not in parts/ so `aicad test` builds only the
chosen design; compare it with:
    aicad compare parts/planter_box.py options/planter_fingered.py"""
from parts.planter_box import PlanterBox


class PlanterFingered(PlanterBox):
    corner = "finger"


__main_part__ = PlanterFingered
