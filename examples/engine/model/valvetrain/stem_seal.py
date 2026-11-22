"""A valve stem seal: an FKM lip seal on a steel ring, pressed over the guide's top, its lip wiping the stem. Bought.
Drawn as its body: a ring on the guide's top, its bore 0.3mm over the stem (the lip's grip on the stem is the seal
maker's, not modelled, so the stem's fit reads the guide alone). Its own axes: its bottom at z 0, up its own +z."""
from aicad import Cylinder, Extrude, Part, Sketch, mm

from model.dims import STEM_D
from model.valvetrain.dims import SEAL_D, SEAL_H


class StemSeal(Part):
    process = "none"
    material = "fkm"

    def build(self):
        self.body = Cylinder(SEAL_D / 2 * mm, SEAL_H * mm)
        self.bore = Extrude(Sketch.circle((STEM_D + 0.3) / 2 * mm).on(self.body.end), SEAL_H * mm, cut=True)

    @property
    def designation(self) -> str:
        return "valve stem seal, 5.5mm stem, 10mm guide, FKM"
