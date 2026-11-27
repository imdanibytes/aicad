"""The front fascia: a stainless sheet between the side panels; it holds the power switch and the pressure gauge and
lets the group's arm, the steam wand and the drip tray through."""
from aicad import Box, Extrude, Holes, Part, Sketch, mm, xyz

from model.case.dims import FASCIA_W, SLOT_W
from model.dims import (BASE_TOP, FASCIA_Y, GAUGE_HOLE, GAUGE_X, GAUGE_Z, GRATE_T, GROUP_ARM_D, GROUP_FEED_Z, GROUP_X,
                        PIPE_OD, SHEET, STEAM_X, SWITCH_HOLE, SWITCH_X, SWITCH_Z, TOP_Z, TRAY_H, WAND_Z)


class FrontFascia(Part):
    process = "sheet"
    material = "stainless_316"

    def build(self):
        height = TOP_Z - SHEET - BASE_TOP
        self.plate = Box(FASCIA_W * mm, SHEET * mm, height * mm).at(0 * mm, (FASCIA_Y + SHEET / 2) * mm, BASE_TOP * mm)
        self.switch = Holes(SWITCH_HOLE * mm, SHEET * mm, at=[xyz(x=SWITCH_X * mm, z=SWITCH_Z * mm)]).through(self.plate.front)
        self.gauge = Holes(GAUGE_HOLE * mm, SHEET * mm, at=[xyz(x=GAUGE_X * mm, z=GAUGE_Z * mm)]).through(self.plate.front)
        self.arm = Holes((GROUP_ARM_D + 4) * mm, SHEET * mm, at=[xyz(x=GROUP_X * mm, z=GROUP_FEED_Z * mm)]).through(self.plate.front)
        self.wand = Holes((PIPE_OD + 4) * mm, SHEET * mm, at=[xyz(x=STEAM_X * mm, z=WAND_Z * mm)]).through(self.plate.front)
        # the drip tray's slot, open at the bottom edge: a notch the tray and its slides go through
        notch_h = TRAY_H + GRATE_T + 1 + 4    # the tray and its grate, a millimetre over, and 4mm under the edge
        self.slot = Extrude(Sketch.rect(SLOT_W * mm, notch_h * mm).on(
            self.plate.front, offset=xyz(x=0 * mm, z=(BASE_TOP - 4 + notch_h / 2) * mm)), SHEET * mm, cut=True)
