"""Option 2, not chosen: the same adapter as one flat 8mm plate, no pad (so one
face to machine). The 115mm square bears on the monitor all over, beyond the
monitor's 92mm flat area, so the card's pad-only and flat-area conventions are
not met. Kept here, out of parts/, for `aicad compare`."""
from aicad import M4, Chamfer, Datum, Extrude, Holes, Length, Part, check, min_wall, mm
from aicad.cards import vesa

MON = vesa.MIS_D(75)
ARM = vesa.MIS_D(100)


class FlatPlate(Part):
    process = "cnc"
    material = "aluminium_6061"

    stock: Length = 8 * mm
    seat: Length = 3 * mm
    cbore_d: Length = 8 * mm
    pitch: Length = 0.7 * mm
    edge: Length = 0.5 * mm

    def build(self):
        self.plane = Datum.frame(normal="+x")
        self.body = Extrude(ARM.pad_outline().on(self.plane), self.stock)
        self.arm_edge = Chamfer(self.edge, edges_of=self.body.start)
        self.plate_edge = Chamfer(self.edge, edges_of=self.body.end)
        self.monitor_holes = Holes(MON.hole, at=MON.pattern()).through(self.body.start)
        self.counterbores = Holes(self.cbore_d, self.stock - self.seat, at=MON.pattern()).through(self.body.start)
        self.tapped_holes = Holes(M4.d - self.pitch, at=ARM.pattern()).through(self.body.start)
        self.port("arm", self.body.start, load="up")
        self.port("monitor", self.body.end, load="down")
        self.port("arm_screws", self.tapped_holes, hardware=M4)
        self.port("monitor_screws", self.monitor_holes, hardware=MON.screw)

    def checks(self):
        yield min_wall(0.8 * mm)
        yield check("the plate's 115mm face lies within the monitor's 92mm flat area (the card's flat-area convention)",
                    ARM.pad_w <= MON.flat_w)


__main_part__ = FlatPlate
