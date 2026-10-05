"""Option 2 for compare only (kept out of parts/): the same dovetail plate, its
screw in a 14mm travel slot with its counterbore slot, and no dowel (friction
against the camera alone)."""
from aicad import Chamfer, Extrude, Length, Part, Sketch, check, clearance, min_wall, mm
from parts.plate import ARCA_BEVEL, ARCA_WIDTH, TRIPOD_SCREW


class SlottedPlate(Part):
    length: Length = 90 * mm
    width: Length = ARCA_WIDTH
    bevel: Length = ARCA_BEVEL
    thickness: Length = 12 * mm
    travel: Length = 14 * mm
    cbore_d: Length = 11 * mm

    def build(self):
        self.plate = Extrude(Sketch.rect(self.length, self.width), self.thickness)
        self.bevel_a = Chamfer(self.bevel, edges_between=(self.plate.start, self.plate.side["-v"]))
        self.bevel_b = Chamfer(self.bevel, edges_between=(self.plate.start, self.plate.side["+v"]))
        head_deep = TRIPOD_SCREW.head_h + 0.4 * mm
        self.cbore = Extrude(Sketch.slot(self.cbore_d + self.travel, self.cbore_d).on(self.plate.start), head_deep, cut=True)
        self.slot = Extrude(Sketch.slot(clearance(TRIPOD_SCREW) + self.travel, clearance(TRIPOD_SCREW)).on(self.plate.end),
                            self.thickness, cut=True)
        self.top_break = Chamfer(0.5 * mm, edges_of=self.plate.end)
        self.port("camera", self.plate.end, load="down")

    def checks(self):
        yield min_wall(0.8 * mm)


__main_part__ = SlottedPlate
