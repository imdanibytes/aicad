"""A side panel: a flat stainless sheet, the case's wall; the same part on both sides."""
from aicad import Extrude, Part, Sketch, mm

from model.dims import D, FOOT_H, SHEET, SIDE_LIP, TOP_Z


class SidePanel(Part):
    process = "sheet"
    material = "stainless_316"

    def build(self):
        height = TOP_Z - SHEET - FOOT_H - SIDE_LIP   # from the chassis lip's top to the top cover's underside
        self.sheet = Extrude(Sketch.rect(SHEET * mm, D * mm), height * mm)
