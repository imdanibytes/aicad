"""The over-pressure valve (OPV): a brass spring valve set to open at 12 bar, an inline body on the pump's outlet with the
water passing straight through its 6mm bore and the relief port to the side. Drawn about its own z; the assembly lays it
along +x on the pump's spigot."""
from aicad import Cylinder, Extrude, Part, Pressure, Sketch, bar, mm

from model.dims import PIPE_ID
from model.hydraulics.dims import OPV_LEN


class Opv(Part):
    process = "none"      # bought
    material = "brass"
    opens_at: Pressure = 12.0 * bar     # the brief: 12 bar

    def build(self):
        self.body = Cylinder(9 * mm, OPV_LEN * mm)
        self.bore = Extrude(Sketch.circle(PIPE_ID / 2 * mm).on(self.body.start), OPV_LEN * mm, cut=True)
        self.cap = Cylinder(6 * mm, 14 * mm).at(0 * mm, 7 * mm, OPV_LEN / 2 * mm, axis="+y")   # the adjusting cap, up
