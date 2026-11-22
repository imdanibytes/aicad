"""The head gasket: a multi-layer steel gasket (MLS), three layers of stainless spring steel (0.25 + 0.2 + 0.25mm,
the outer two beaded and coated), 0.7mm compressed between the deck and the head's face. Bought. Drawn as one plate at
its compressed thickness, the block's deck's outline, with its openings: the four bores (its fire rings' Ø80), the
coolant's transfer holes, the ten head bolts, the two dowels and the two oil risers. In the engine's axes, on the
deck."""
from aicad import Box, Holes, Part, mm, xyz
from model.block.dims import DOWELS
from model.dims import (
    BLOCK_FRONT,
    BLOCK_REAR,
    CYL_X,
    DECK_Z,
    GASKET_BORE,
    GASKET_T,
    HEAD_BOLTS,
)
from model.head.dims import OIL_D, OIL_RISER, TRANSFER, TRANSFER_Y

DECK_HALF = 57.5   # the block's deck's half width (model/block/dims.py OUTLINE)
BOLT_HOLE = 11.0
DOWEL_HOLE = 10.5


class HeadGasket(Part):
    process = "none"
    material = "stainless_316"

    def build(self):
        self.plate = Box((BLOCK_REAR - BLOCK_FRONT) * mm, 2 * DECK_HALF * mm, GASKET_T * mm).at(
            (BLOCK_REAR + BLOCK_FRONT) / 2 * mm, 0 * mm, DECK_Z * mm)
        top = self.plate.top
        self.bores = Holes(GASKET_BORE * mm, at=[xyz(x=x * mm, y=0 * mm) for x in CYL_X]).through(top)
        self.transfer = Holes(TRANSFER * mm, at=[xyz(x=x * mm, y=s * TRANSFER_Y * mm) for x in CYL_X
                                                 for s in (1, -1)]).through(top)
        self.bolt_holes = Holes(BOLT_HOLE * mm, at=[xyz(x=x * mm, y=y * mm) for x, y in HEAD_BOLTS]).through(top)
        self.dowel_holes = Holes(DOWEL_HOLE * mm, at=[xyz(x=x * mm, y=y * mm) for x, y in DOWELS]).through(top)
        self.oil_holes = Holes(OIL_D * mm, at=[xyz(x=x * mm, y=y * mm) for x, y in OIL_RISER]).through(top)
        self.port("deck_face", self.plate.bottom)
        self.port("head_face", top)

    @property
    def designation(self) -> str:
        return f"head gasket, multi-layer steel (3 layers), {GASKET_T:g}mm compressed, bores Ø{GASKET_BORE:g}"
