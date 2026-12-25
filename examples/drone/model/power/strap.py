"""A battery strap, closed round the battery and the bottom plate."""
from aicad import Extrude, Part, Sketch, Datum, g, mm
from model.airframe.plates import STRAP_AT, STRAP_SLOT
from model.dims import GAP, PAD, PLATE_T
from model.power.battery import HIGH

WIDE, THICK = 15.0, 1.5


class BatteryStrap(Part):
    """In the drone's axes, its middle at x 0. Nylon hook-and-loop with a rubber grip."""

    process, material = "none", "nylon"
    weighs = 6 * g
    designation = "battery strap, 15 x 250mm"

    def build(self):
        out = STRAP_AT[1] - STRAP_SLOT[1] / 2 + 0.3
        top, low = -GAP / 2, -GAP / 2 - PLATE_T - PAD - HIGH
        self.side = Datum.frame(at=(-WIDE / 2 * mm, 0 * mm, 0 * mm), normal="+x")
        self.far = Datum.offset(self.side, WIDE * mm)
        middle, tall = (top + low) / 2, top - low
        self.loop = Extrude(Sketch.rect(2 * (out + THICK) * mm, (tall + 2 * THICK) * mm).on(self.side, offset=(0 * mm, middle * mm)), WIDE * mm)
        self.inside = Extrude(Sketch.rect(2 * out * mm, tall * mm).on(self.far, offset=(0 * mm, middle * mm)), WIDE * mm, cut=True)
