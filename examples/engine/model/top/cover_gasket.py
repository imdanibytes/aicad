"""The cam cover's gasket: a moulded NBR cord (Ø4 free) in the groove round the cover's foot, drawn squeezed to the
groove's depth (3.2mm tall, 3.9 wide in the 5mm groove) on the head's top face. Bought with the cover. In the engine's
axes."""
from aicad import Box, Part, mm
from model.head.dims import TOP_Z
from model.top.dims import CORD_DRAWN, GROOVE_DEPTH, GROOVE_X, GROOVE_Y


class CoverGasket(Part):
    process = "none"
    material = "nbr"

    def build(self):
        w, h = CORD_DRAWN, GROOVE_DEPTH
        self.side_in = Box((2 * GROOVE_X + w) * mm, w * mm, h * mm).at(0 * mm, GROOVE_Y * mm, TOP_Z * mm)
        self.end_front = Box(w * mm, 2 * GROOVE_Y * mm, h * mm).at(-GROOVE_X * mm, 0 * mm, TOP_Z * mm)
        self.side_ex = Box((2 * GROOVE_X + w) * mm, w * mm, h * mm).at(0 * mm, -GROOVE_Y * mm, TOP_Z * mm)
        self.end_rear = Box(w * mm, 2 * GROOVE_Y * mm, h * mm).at(GROOVE_X * mm, 0 * mm, TOP_Z * mm)

    @property
    def designation(self) -> str:
        return "cam cover gasket, moulded NBR cord Ø4"
