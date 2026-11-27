"""A valve spring retainer: a steel cap, its flange the spring's top seat, its bore a 10deg cone that wedges the
collets onto the stem. Bought. Its own axes: its top at z 0, down its own -z."""
from aicad import Datum, Part, Revolve, Sketch, mm
from model.valvetrain.dims import (
    COLLET_BOTTOM_D,
    COLLET_TOP_D,
    RETAINER_D,
    RETAINER_FLANGE,
    RETAINER_H,
)

BOSS_D = 17.0  # the boss under the flange, inside the spring's coils


class Retainer(Part):
    process = "none"
    material = "steel"

    def build(self):
        path = (Sketch.path(start=(COLLET_TOP_D / 2 * mm, 0 * mm))
                .line_to((RETAINER_D / 2 * mm, 0 * mm))
                .line_to((RETAINER_D / 2 * mm, -RETAINER_FLANGE * mm))
                .line_to((BOSS_D / 2 * mm, -RETAINER_FLANGE * mm))
                .line_to((BOSS_D / 2 * mm, -RETAINER_H * mm))
                .line_to((COLLET_BOTTOM_D / 2 * mm, -RETAINER_H * mm))
                .close())
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.body = Revolve(path.on(self.xz))
        self.port("spring_seat", self.body.side[2])

    @property
    def designation(self) -> str:
        return f"valve spring retainer {RETAINER_D:g}mm, 5.5mm stem, 10deg collet cone"
