"""The boiler's pressure switch (pressurestat): a switch on a stem in the left cap's centre hole that cuts the element
when the steam pressure reaches its setting. Drawn with its stem at z -10 to 0 and its body at z 0 to 24; the assembly
lays it along -x so the stem goes into the cap."""
from aicad import A, Cylinder, Datum, Part, Power, Pressure, bar, mm

from model.dims import CAP_T
from model.hydraulics.boiler.dims import CAP_HOLE_D


class Pressurestat(Part):
    process = "none"      # bought
    class_ii = True       # a plastic body: double insulated, so no earth lug
    material = "pa66"
    cuts_out_at: Pressure = 1.5 * bar      # the brief: the boiler works at 1.5 bar

    def build(self):
        self.stem = Cylinder(CAP_HOLE_D / 2 * mm, CAP_T * mm).at(0 * mm, 0 * mm, -CAP_T * mm)
        self.body = Cylinder(17 * mm, 24 * mm)
        self.line_frame = Datum.frame(at=(-6 * mm, 0 * mm, 24 * mm), normal="+z")
        self.load_frame = Datum.frame(at=(6 * mm, 0 * mm, 24 * mm), normal="+z")
        self.port("line", self.line_frame, power=Power.into(None, feeds=("load",), share=1.0, ac=True,
                                                            source="a pass-through: its contacts carry the load"))
        self.port("load", self.load_frame, power=Power.out(None, 10 * A, passes="line", ac=True,
                                                           source="a pressurestat's contacts, 10A at 250V"))
