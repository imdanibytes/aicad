"""A valve seat insert: a sintered steel ring pressed into the head's roof (r6 in its H7), its 45deg seat face cut
after pressing. Its bore is its valve's head over the margin, then the seat face, then the throat. Bought, two sizes
(`head_d` and `throat`). Its own axes: its bottom (in the roof's plane) at z 0, up its own +z along the valve's
axis."""
from aicad import Datum, Length, Part, Revolve, Sketch, mm

from model.valvetrain.dims import SEAT_FACE, SEAT_FIT, SEAT_INSERT_H, SEAT_MARGIN


class SeatInsert(Part):
    process = "none"
    material = "sintered_iron"
    head_d: Length = 30 * mm
    throat: Length = 26 * mm

    def build(self):
        rh, rt = self.head_d.value / 2, self.throat.value / 2
        ro = rh + 0.5
        path = (Sketch.path(start=(rh * mm, 0 * mm))
                .line_to((ro * mm, 0 * mm))
                .line_to((ro * mm, SEAT_INSERT_H * mm))
                .line_to((rt * mm, SEAT_INSERT_H * mm))
                .line_to((rt * mm, (SEAT_MARGIN + SEAT_FACE) * mm))
                .line_to((rh * mm, SEAT_MARGIN * mm))
                .close())
        self.xz = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="-y")
        self.ring = Revolve(path.on(self.xz))
        self.fit(self.ring.side[1], SEAT_FIT[0], needs="interference")
        self.port("seat", self.ring.side[4])

    @property
    def designation(self) -> str:
        return f"valve seat insert {self.head_d.value + 1:g} x {self.throat.value:g} x {SEAT_INSERT_H:g}mm, 45deg, sintered steel"
