"""The heating element: a 1200W stainless-sheathed rod through the right cap, with a flange on the cap's outside and a
terminal housing outside it. Drawn with its terminals at z 0, the flange at z 10 to 14 and the rod beyond; the assembly
lays it along -x."""
from aicad import Cylinder, Datum, Part, Power, V, W, mm

from model.dims import CAP_T, MAINS_V
from model.hydraulics.boiler.dims import ELEMENT_D, ELEMENT_LEN, FLANGE_T, HOUSING_H, WATTS

HOUSING_D = 24.0
FLANGE_D = 30.0


class Element(Part):
    process = "none"      # bought: a 230V sheathed heating element
    material = "stainless_316"

    def build(self):
        self.housing = Cylinder(HOUSING_D / 2 * mm, HOUSING_H * mm)
        self.flange = Cylinder(FLANGE_D / 2 * mm, FLANGE_T * mm).at(0 * mm, 0 * mm, HOUSING_H * mm)
        self.rod = Cylinder(ELEMENT_D / 2 * mm, (FLANGE_T + CAP_T + ELEMENT_LEN) * mm).at(0 * mm, 0 * mm,
                                                                                         HOUSING_H * mm)
        self.supply_frame = Datum.frame(at=(-5 * mm, 0 * mm, 0 * mm), normal="-z")
        self.pe_frame = Datum.frame(at=(5 * mm, 0 * mm, 0 * mm), normal="-z")
        self.port("supply", self.supply_frame, power=Power.into(MAINS_V * V, watts=WATTS * W, ac=True,
                                                                source="the element's rating, 1200W at 230V"))
        self.port("pe", self.pe_frame, power=Power.earth())
