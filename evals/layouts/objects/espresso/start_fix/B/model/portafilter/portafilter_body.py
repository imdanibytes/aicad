"""The portafilter body: a chromed brass cup that locks under the group by two lugs, with two spouts and a spigot for
the handle."""
from aicad import Cylinder, Extrude, Part, Sketch, mm

from model.portafilter.dims import (BODY_D, BODY_H, BORE_D, BORE_DEPTH, SPIGOT_D, SPIGOT_LEN, SPIGOT_START,
                                    SPIGOT_Z)


class PortafilterBody(Part):
    process = "cnc"
    material = "brass"

    def build(self):
        self.body = Cylinder(BODY_D / 2 * mm, BODY_H * mm).at(0 * mm, 0 * mm, -BODY_H * mm)
        self.bore = Extrude(Sketch.circle(BORE_D / 2 * mm).on(self.body.end), BORE_DEPTH * mm, cut=True)
        self.spout_left = Cylinder(5 * mm, 12 * mm).at(-12 * mm, 0 * mm, (-BODY_H - 12) * mm)
        self.spout_right = Cylinder(5 * mm, 12 * mm).at(12 * mm, 0 * mm, (-BODY_H - 12) * mm)
        self.port("spout_bottom", self.spout_left.start)    # the lowest point: what a cup's height is measured from
        self.spigot = Cylinder(SPIGOT_D / 2 * mm, SPIGOT_LEN * mm).at(
            0 * mm, -SPIGOT_START * mm, SPIGOT_Z * mm, axis="-y")
