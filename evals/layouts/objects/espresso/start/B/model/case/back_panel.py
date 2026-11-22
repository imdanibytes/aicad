"""The back panel: a stainless sheet between the side panels; it holds the mains inlet."""
from aicad import Box, Extrude, Holes, Part, Sketch, mm, xyz
from aicad.kits.devices import inlet

from model.case.dims import FASCIA_W
from model.dims import BASE_TOP, HALF_D, MAINS_INLET_X as INLET_X, MAINS_INLET_Z as INLET_Z, SHEET, TOP_Z

IEC = inlet("SCHURTER_KD")


class BackPanel(Part):
    process = "sheet"
    material = "stainless_316"

    def build(self):
        height = TOP_Z - SHEET - BASE_TOP
        self.plate = Box(FASCIA_W * mm, SHEET * mm, height * mm).at(0 * mm, (HALF_D - SHEET / 2) * mm, BASE_TOP * mm)
        cw, ch = IEC.cutout
        # the inlet's cut-out (its long side across) and its two M3 screws, from the part's catalogue row
        self.inlet_cut = Extrude(Sketch.rect(ch * mm, cw * mm).on(
            self.plate.back, offset=xyz(x=INLET_X * mm, z=INLET_Z * mm)), SHEET * mm, cut=True)
        self.inlet_screws = Holes(3.2 * mm, SHEET * mm, at=[xyz(x=INLET_X * mm, z=(INLET_Z + u * IEC.screws / 2) * mm)
                                                            for u in (-1, 1)]).through(self.plate.back)
        self.port("outer", self.plate.back)
