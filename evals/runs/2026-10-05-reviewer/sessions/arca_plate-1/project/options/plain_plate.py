"""Option 1, not chosen: a plain Arca-Swiss plate, one round 6.6mm hole for the
tripod screw (counterbored for the head), metal on metal, no pad. Kept out of
parts/ (aicad test builds every file there); compared with the chosen
slotted plate by aicad compare. The same dovetail, thickness and length."""
from aicad import (Bolt, Chamfer, Datum, Extrude, Holes, Length, Part, Sketch, check, clearance, deg, min_wall, mm)

UNC_1_4 = Bolt(name="UNC_1_4", d=6.35 * mm, head_d=9.53 * mm, head_h=6.35 * mm, nut_af=11.1 * mm, nut_h=5.6 * mm,
               clearances={"close": 6.4 * mm, "normal": 6.6 * mm, "loose": 7.0 * mm})


class PlainPlate(Part):
    process = "cnc"
    material = "aluminium_6061"
    length: Length = 90 * mm
    width: Length = 38 * mm
    thick: Length = 12 * mm
    land: Length = 5 * mm
    cbore_d: Length = 11 * mm
    screw: Bolt = UNC_1_4

    def build(self):
        w, t = self.width / 2, self.thick
        z_land = t - self.land
        x_foot = w - z_land
        self.section = Datum.frame(at=(-self.length / 2, 0 * mm, 0 * mm), normal="+x")
        self.body = Extrude(
            Sketch.path(start=(-x_foot, 0 * mm))
            .line_to((x_foot, 0 * mm), key="bottom")
            .line_to((w, z_land), key="bevel_r")
            .line_to((w, t), key="land_r")
            .line_to((-w, t), key="top")
            .line_to((-w, z_land), key="land_l")
            .close(key="bevel_l").on(self.section),
            self.length)
        self.cbore = Holes(self.cbore_d, self.screw.head_h + 0.4 * mm).through(self.body.side["bottom"])
        self.hole = Holes(clearance(self.screw)).through(self.body.side["bottom"])
        self.port("camera", self.body.side["top"], load="down")
        self.port("clamp_r", self.body.side["bevel_r"], load=(0, -1, 1))
        self.port("clamp_l", self.body.side["bevel_l"], load=(0, 1, 1))
        self.port("tripod_screw", self.hole, hardware=self.screw)

    def checks(self):
        yield min_wall(0.8 * mm)


__main_part__ = PlainPlate
