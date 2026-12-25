"""The satellite receiver and compass, a bought module."""
from aicad import A, Box, Datum, Part, Power, V, g, mm
from model.power.leads import JST_GH

LONG, WIDE, HIGH = 34.0, 28.0, 11.0


class Gps(Part):
    """Holybro's Micro M10 in its case, stuck to the canopy's roof: as far from the battery's current as the drone allows,
    since its compass reads that too. Its foot at z 0."""

    process, material = "none", "abs"
    weighs = 16 * g
    designation = "Holybro Micro M10 GPS with compass"
    source = "holybro.com's page: 34 x 28 x 11mm and 16g in its case, 4.7 to 5.2V, under 200mA"

    def build(self):
        self.body = Box(LONG * mm, WIDE * mm, HIGH * mm)
        self.port("foot", self.body.bottom)
        self.lead_at = Datum.frame(at=(LONG / 2 * mm, 5 * mm, 5 * mm), normal="+x")
        self.port("lead", self.lead_at, hardware=JST_GH, power=Power.into((4.7 * V, 5.2 * V), amps=0.2 * A, basis="maker"))
