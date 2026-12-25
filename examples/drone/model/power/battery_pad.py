"""The soft pad the battery is strapped against."""
from aicad import Box, Part, mm
from model.dims import PAD


class BatteryPad(Part):
    """Cut from foam sheet, thicker than the heads of the screws under the bottom plate, so that they never press on the cells."""

    process, material = "cut", "eva_foam"

    def build(self):
        self.body = Box(60 * mm, 44 * mm, PAD * mm)
