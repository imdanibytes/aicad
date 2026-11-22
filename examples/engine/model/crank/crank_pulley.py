"""The crank pulley: a cast-iron hub keyed on the nose and a rim for the auxiliary belt (a 6PK ribbed belt's grooves
come with the accessory drive), held by the centre bolt. Built along its own z from its hub's back face (z 0, against
the sprocket) to the rim's front."""
from aicad import Cylinder, Extrude, Holes, Part, Sketch, hole, mm

from model.crank.dims import NOSE_D, PULLEY_D, PULLEY_HUB, PULLEY_RIM
from model.crank.hub import keyway_sketch

HUB_D = 52.0
WEB_T = 8.0


class CrankPulley(Part):
    process = "cnc"
    material = "grey_iron"

    def build(self):
        # the rim and its web (a disc at the front, the rim's tube behind it), then the hub through
        base = PULLEY_HUB - PULLEY_RIM
        self.rim = Cylinder(PULLEY_D / 2 * mm, PULLEY_RIM * mm).at(0 * mm, 0 * mm, base * mm)
        self.rim_inside = Extrude(Sketch.circle((PULLEY_D / 2 - 6) * mm).at(0 * mm, 0 * mm, (PULLEY_HUB - WEB_T) * mm),
                                  (PULLEY_RIM - WEB_T) * mm, cut=True)
        self.hub = Cylinder(HUB_D / 2 * mm, PULLEY_HUB * mm)
        self.bore = Holes(hole.bore(NOSE_D * mm, fit="snug")).through(self.hub.start)
        self.allow("hole-edge", on=self.bore, reason="the hub's keyway opens into its bore by design")
        self.keyway = Extrude(keyway_sketch(PULLEY_HUB), PULLEY_HUB * mm, cut=True)
        self.allow("cnc-inside-corner", on=self.keyway, reason="broached (DIN 6885-1's hub keyway): the broach leaves "
                   "its own corner radius")
        # the centre bolt (M14x1.5, into the nose's end) bears through a thick washer on the hub's front face
