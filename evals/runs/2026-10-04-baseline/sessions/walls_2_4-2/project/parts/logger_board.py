"""The data-logger board the enclosure in board_enclosure.py holds: bought in, 70 x 50mm and 1.6mm thick, with
an M2.5 mounting hole near each corner and a USB-C socket at the middle of one short edge.

Given: the board's size, its four 2.7mm holes for M2.5 screws on a 63 x 43mm rectangle (3.5mm in from each edge),
and the USB-C socket standing 1.3mm out past the board's short edge (the maker's drawing). Assumed: components up
to 10mm tall on top, kept 5mm in from the edges; nothing but solder joints underneath.

Modelled as the housing-electronics skill models a board: its own part (`process = "none"`, `fr4`), its holes at
their real size, the socket and a components envelope as boxes; the hole pattern is the port the case joints it
by, its weight is stated on its underside, and the socket's mouth is a port carrying the connector."""
from aicad import M2_5, USB_C, Bolt, Box, Datum, Holes, Length, Part, mm


def rectangle(dx, dy, x=0 * mm, y=0 * mm):
    """The corners of a dx by dy rectangle centred on (x, y), in the order (-,-), (-,+), (+,-), (+,+)."""
    return [(x + sx * dx / 2, y + sy * dy / 2) for sx in (-1, 1) for sy in (-1, 1)]


class LoggerBoard(Part):
    process = "none"  # bought in
    material = "fr4"
    width: Length = 70 * mm  # along x; the socket's edge at -x
    depth: Length = 50 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 63 * mm
    hole_dy: Length = 43 * mm
    hole_d: Length = 2.7 * mm  # the maker's holes, for M2.5
    bolt: Bolt = M2_5
    overhang: Length = 1.3 * mm  # the socket's mouth past the board's edge (the maker's drawing)
    parts_h: Length = 10 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(self.hole_d, at=rectangle(self.hole_dx, self.hole_dy)).through(self.board.top)
        socket_l = 7.35 * mm  # the receptacle's length, its front the mouth
        # on top, u +x, v +y: the socket at the middle of the -x edge, standing out past it
        self.socket = Box(socket_l, 8.94 * mm, 3.26 * mm).on(
            self.board.top, offset=(socket_l / 2 - self.width / 2 - self.overhang, 0 * mm))
        self.components = Box(self.width - 20 * mm, self.depth - 10 * mm, self.parts_h).on(
            self.board.top, offset=(5 * mm, 0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)
        self.port("underside", self.board.bottom, load="up")  # the standoffs push up on it
        self.mouth = Datum.frame(at=(-self.width / 2 - self.overhang, 0 * mm, self.thickness + 3.26 * mm / 2),
                                 normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)  # the mouth's face, for a gap() to the case's outside
        self.port("socket_edge", self.board.left)  # the board's edge at the socket, for its clearance to the wall


__main_part__ = LoggerBoard
