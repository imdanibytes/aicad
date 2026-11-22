from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Sketch, hole, mm, xyz

from model.dims import SHAFT_D
from model.forearm.dims import J4_BEARING

FOREARM_Y = 44 * mm  # the forearm channel's width: a 35mm bearing seat and 4.5mm of wall each side
FOREARM_Z = (-22 * mm, 42 * mm)  # its height: the servo's 54mm tabs in a 56mm cavity and 4mm walls, off-centre as the servo is
TUBE_END = 111 * mm  # the end wall's outer face: the 11mm bearing sits in it


class ForearmTube(Part):
    """The forearm: a printed (PETG) channel.  Its root is a 32mm hub clamped on the J3 shaft (an 8mm bore, press) in
    the elbow housing's slot; a neck carries it out to a 44mm wide channel that holds the J4 servo (open toward +y: the
    servo goes in from the side), closed by an end wall that seats the J4 6202 bearing.  Frame: origin the J3 axis,
    x along the forearm."""

    process = "fdm"
    material = "petg"
    print_direction = (0, 1, 0)

    def build(self):
        self.hub = Cylinder(16 * mm, 26 * mm).at(0 * mm, -13 * mm, 0 * mm, axis="+y")
        self.neck = Box(45 * mm, 26 * mm, 32 * mm).at(22.5 * mm, 0 * mm, -16 * mm)
        self.body = Box(TUBE_END - 45 * mm, FOREARM_Y, FOREARM_Z[1] - FOREARM_Z[0]).at(
            (45 * mm + TUBE_END) / 2, 0 * mm, FOREARM_Z[0]
        )
        self.bay_frame = Datum.frame(at=((49 * mm + 97 * mm) / 2, 25 * mm, 10 * mm), normal="+y")
        self.bay = Extrude(Sketch.rect(48 * mm, 56 * mm).on(self.bay_frame), 43 * mm, cut=True)
        self.shaft_bore = Holes(hole.bore(SHAFT_D, fit="press")).through(self.hub.end)
        self.seat = Holes(
            hole.bore(J4_BEARING, fit="press", shoulder=True), at=[xyz(y=0 * mm, z=0 * mm)]
        ).through(self.body.right)
        self.allow(
            "potential-overhang",
            on=self.neck,
            reason="the 26mm root hub and its neck are narrower than the 44mm channel, so their flat sides stand over "
            "the bed: printed with support there (a small, flat, unloaded face)",
        )
        self.allow(
            "potential-overhang",
            on=self.seat,
            reason="the J4 bearing's 35mm seat has its axis horizontal when printed y-up: its round roof is reamed "
            "after printing, the usual way for a bearing seat",
        )
