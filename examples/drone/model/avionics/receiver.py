"""The radio receiver, a bought module."""
from aicad import A, Box, Datum, Part, Power, V, g, mm
from model.power.leads import JST_GH


class Receiver(Part):
    """RadioMaster's RP1, 2.4GHz ExpressLRS, stuck under the canopy's roof: nylon lets its signal through. Its foot at z 0."""

    process, material = "none", "populated_board"
    weighs = 2.2 * g
    designation = "RadioMaster RP1 receiver, with its antenna"
    source = "radiomasterrc.com's page: 13 x 11 x 3mm, 2.2g with its antenna, 5V"

    def build(self):
        self.body = Box(13 * mm, 11 * mm, 3 * mm)
        self.port("foot", self.body.bottom)
        self.lead_at = Datum.frame(at=(6.5 * mm, 0 * mm, 1.5 * mm), normal="+x")
        self.port("lead", self.lead_at, hardware=JST_GH, power=Power.into((4.5 * V, 5.5 * V), amps=0.1 * A, basis="assumed"))
