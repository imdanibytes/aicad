"""The tank lid: a moulded lid that sits on the tank's flange."""
from aicad import Box, Part, mm

from model.dims import TANK_D, TANK_FLANGE, TANK_SEAT_GAP, TANK_W, TANK_Y, TOP_Z
from model.hydraulics.dims import LID_T, TANK_FLANGE_T as FLANGE_T


class TankLid(Part):
    process = "none"      # bought with the tank
    material = "abs"

    def build(self):
        self.lid = Box((TANK_W + 2 * TANK_FLANGE) * mm, (TANK_D + 2 * TANK_FLANGE) * mm, LID_T * mm).at(
            0 * mm, TANK_Y * mm, (TOP_Z + TANK_SEAT_GAP + FLANGE_T) * mm)
