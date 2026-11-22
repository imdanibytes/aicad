"""The chassis: the case's base pan, one stainless blank with two side lips bent up (the side panels stand on them)."""
from aicad import Extrude, Holes, Part, Sketch, mm, xyz
from aicad.kits import sheet

from model.case.dims import FOOT_X, FOOT_Y
from model.dims import D, SIDE_LIP, SHEET, STUD_X, STUD_Y, W


class Chassis(Part):
    process = "sheet"
    material = "stainless_316"

    def build(self):
        self.base = Extrude(Sketch.rect(W * mm, D * mm), SHEET * mm)
        self.left = sheet.Flange(self.base.side["-u"], height=SIDE_LIP * mm, toward=self.base.end)
        self.right = sheet.Flange(self.base.side["+u"], height=SIDE_LIP * mm, toward=self.base.end)
        feet = [xyz(x=x * mm, y=y * mm) for x in (-FOOT_X, FOOT_X) for y in (-FOOT_Y, FOOT_Y)]
        self.feet = Holes(5.5 * mm, SHEET * mm, at=feet).through(self.base.end)
        self.stud = Holes(5.5 * mm, SHEET * mm, at=[xyz(x=STUD_X * mm, y=STUD_Y * mm)]).through(self.base.end)
        self.port("left_outer", self.left.outer)
        self.port("right_outer", self.right.outer)
