"""The cam cover's gasket: a moulded NBR cord (Ø4 free) in the groove round the cover's foot, drawn squeezed to the
groove's depth (3.2mm tall, 3.9 wide in the 5mm groove) on the head's top face. Bought with the cover. In the engine's
axes."""
from aicad import Extrude, Part, mm
from model.frames import frame
from model.head.dims import TOP_Z
from model.head.head_casting import rounded_rect
from model.top.dims import CORD_DRAWN, GROOVE_CORNER, GROOVE_DEPTH, GROOVE_X, GROOVE_Y


def groove_line(out: float):
    """The groove's middle line, `out` (mm) further out all round."""
    return rounded_rect(2 * (GROOVE_X + out), 2 * (GROOVE_Y + out), GROOVE_CORNER + out)


class CoverGasket(Part):
    process = "none"
    material = "nbr"

    def build(self):
        self.cord = Extrude(groove_line(CORD_DRAWN / 2).on(frame(self, "cord_at", 0, 0, TOP_Z, "+z")), GROOVE_DEPTH * mm)
        self.inside = Extrude(groove_line(-CORD_DRAWN / 2).on(frame(self, "inside_at", 0, 0, TOP_Z, "-z")),
                              GROOVE_DEPTH * mm, cut=True)

    @property
    def designation(self) -> str:
        return "cam cover gasket, moulded NBR cord Ø4"
