"""A valve collet (a split cone, one of a pair): a half ring whose bore sits in the stem's groove and whose cone the
retainer wedges onto it. Bought. Its own axes: the stem's along z, its top at z 0, the half on +y (revolved 180deg from
the xz plane; the pair's other turned 180deg)."""
from aicad import Datum, Part, Revolve, Sketch, deg, mm
from model.valvetrain.dims import (
    COLLET_BOTTOM_D,
    COLLET_GROOVE_D,
    COLLET_L,
    COLLET_TOP_D,
)


class Collet(Part):
    process = "none"
    material = "steel"

    def build(self):
        path = (Sketch.path(start=(COLLET_GROOVE_D / 2 * mm, 0 * mm))
                .line_to((COLLET_TOP_D / 2 * mm, 0 * mm))
                .line_to((COLLET_BOTTOM_D / 2 * mm, -COLLET_L * mm))
                .line_to((COLLET_GROOVE_D / 2 * mm, -COLLET_L * mm))
                .close())
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.body = Revolve(path.on(self.xz), angle=180 * deg)

    @property
    def designation(self) -> str:
        return "valve collet, 5.5mm stem, single bead (a half)"
