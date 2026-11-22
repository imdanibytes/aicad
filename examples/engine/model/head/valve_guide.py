"""A valve guide: a sintered iron sleeve (a Cu-infiltrated sintered steel, the makers' standard grade), pressed into
the head (r6 in its H7), reamed after pressing (F8 for the stem). Bought. Its own axes: its bottom (in the port) at
z 0, up its own +z along the valve's axis."""
from aicad import Cylinder, Extrude, Part, Sketch, mm

from model.dims import STEM_D
from model.valvetrain.dims import GUIDE_BORE_FIT, GUIDE_D, GUIDE_FIT, GUIDE_L


class ValveGuide(Part):
    process = "none"
    material = "sintered_iron"

    def build(self):
        self.body = Cylinder(GUIDE_D / 2 * mm, GUIDE_L * mm)
        self.bore = Extrude(Sketch.circle(STEM_D / 2 * mm).on(self.body.top), GUIDE_L * mm, cut=True)
        self.fit(self.body.side, GUIDE_FIT[0], needs="interference")
        self.fit(self.bore, GUIDE_BORE_FIT)
        self.port("top", self.body.top)

    @property
    def designation(self) -> str:
        return f"valve guide {GUIDE_D:g} x {STEM_D:g} x {GUIDE_L:g}mm, sintered iron"
