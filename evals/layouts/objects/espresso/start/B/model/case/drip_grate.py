"""The drip grate: a perforated stainless plate lying on the drip tray's rim; the cup stands on it."""
from aicad import Extrude, Part, Sketch, mm
from aicad.kits import sheet

from model.case.dims import BEND_R, TRAY_LEN, TRAY_W
from model.dims import GRATE_T, SHEET


class DripGrate(Part):
    process = "sheet"
    material = "stainless_316"

    def build(self):
        inside = 2 * (SHEET + BEND_R + 2)     # the tray's walls and a clearance each side
        self.plate = Extrude(Sketch.rect((TRAY_W - inside) * mm, (TRAY_LEN - inside) * mm), GRATE_T * mm)
        self.slots = sheet.Perforation(self.plate.end, 4 * mm, 8 * mm, size=((TRAY_W - inside - 16) * mm,
                                                                              (TRAY_LEN - inside - 16) * mm))
        self.port("top", self.plate.end)
