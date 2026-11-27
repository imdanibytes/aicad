"""The drip tray: a stainless sheet tray, one blank bent up on four sides; it slides out of the front on the chassis."""
from aicad import Extrude, Part, Sketch, mm
from aicad.kits import sheet

from model.case.dims import BEND_R, TRAY_LEN, TRAY_W
from model.dims import SHEET, TRAY_H


class DripTray(Part):
    process = "sheet"
    material = "stainless_316"

    def build(self):
        out = 2 * (BEND_R + SHEET)    # the bends and legs stand outside the blank's edge
        self.base = Extrude(Sketch.rect((TRAY_W - out) * mm, (TRAY_LEN - out) * mm), SHEET * mm)
        self.front = sheet.Flange(self.base.side["-v"], height=TRAY_H * mm, toward=self.base.end)
        self.back = sheet.Flange(self.base.side["+v"], height=TRAY_H * mm, toward=self.base.end)
        self.left = sheet.Flange(self.base.side["-u"], height=TRAY_H * mm, toward=self.base.end)
        self.right = sheet.Flange(self.base.side["+u"], height=TRAY_H * mm, toward=self.base.end)
