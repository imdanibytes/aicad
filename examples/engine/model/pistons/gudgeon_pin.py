"""The gudgeon pin: a case-hardened 16MnCr5 tube, fully floating (in the piston's bosses and the rod's small end),
held by a circlip at each end. Built along its own z, centred."""
from aicad import Cylinder, Holes, Part, mm

from model.dims import GPIN_D, GPIN_ID, GPIN_L


class GudgeonPin(Part):
    process = "turn"
    material = "steel_16mncr5"

    def build(self):
        self.pin = Cylinder(GPIN_D / 2 * mm, GPIN_L * mm).at(0 * mm, 0 * mm, -GPIN_L / 2 * mm)
        self.bore = Holes(GPIN_ID * mm).through(self.pin.start)
        self.fit(self.pin, "h5")
