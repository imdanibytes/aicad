"""The crank's cam belt sprocket: sintered steel, keyed on the nose. A placeholder rim at the tooth tips for now (the
toothed belt's profile comes with the timing drive). Built along its own z from its back face (z 0) to its front, the
keyway toward +y (the key's side of the nose)."""
import math

from aicad import Cylinder, Extrude, Holes, Part, Sketch, hole, mm

from model.crank.dims import NOSE_D, SPROCKET_PITCH, SPROCKET_TEETH, SPROCKET_W
from model.crank.hub import keyway_sketch

TIP_D = SPROCKET_TEETH * SPROCKET_PITCH / math.pi - 1.4  # the tips: the pitch circle less the belt's pitch line offset


class CrankSprocket(Part):
    process = "cnc"
    material = "steel"

    def build(self):
        self.rim = Cylinder(TIP_D / 2 * mm, SPROCKET_W * mm)
        self.bore = Holes(hole.bore(NOSE_D * mm, fit="snug")).through(self.rim.start)
        self.allow("hole-edge", on=self.bore, reason="the hub's keyway opens into its bore by design")
        self.keyway = Extrude(keyway_sketch(SPROCKET_W), SPROCKET_W * mm, cut=True)
        self.allow("cnc-inside-corner", on=self.keyway, reason="broached (DIN 6885-1's hub keyway): the broach leaves "
                   "its own corner radius")
