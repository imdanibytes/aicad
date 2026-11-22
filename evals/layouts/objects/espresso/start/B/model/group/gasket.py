"""The group gasket: a silicone ring in the brew head's recess, the portafilter's rim presses on it to seal."""
from aicad import Datum, Part, Revolve, Sketch, mm

from model.group.dims import GASKET_ID, GASKET_OD, GASKET_T


class Gasket(Part):
    process = "none"      # bought: a moulded silicone ring
    material = "silicone"
    traits = frozenset({"seal"})

    def build(self):
        ring = Sketch.polygon(points=[(GASKET_ID / 2 * mm, 0 * mm), (GASKET_OD / 2 * mm, 0 * mm),
                                      (GASKET_OD / 2 * mm, GASKET_T * mm), (GASKET_ID / 2 * mm, GASKET_T * mm)])
        self.axial = Datum.axial("+z")
        self.ring = Revolve(ring.on(self.axial))
