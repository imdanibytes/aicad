"""The controller board the box in controller_box.py holds: a bought-in board, 65 x 45mm and 1.6mm thick, with
an M4 mounting hole near each corner and a USB-C socket for power at the middle of one short edge.

Given: the board's size, its four mounting holes on a 58 x 38mm rectangle, 3.5mm in from each edge (the maker's
drawing), and the USB-C socket's front flush with the board's short edge. The holes were M3 (3.2mm) and are now
drilled out to 4.5mm, the ISO 273 medium clearance for M4 (given: the user will drill them; the centres, the size
and the position of the board do not change). The hole's wall is then 1.25mm from the board's edge. Assumed: components up to 12mm tall
on top, kept 4mm in from the edges, and nothing under the board but solder joints.

It is modelled as the housing-electronics skill models a board: its own part (`process = "none"`, `fr4`), its own
holes at their real size (no printing allowance: it is not printed), the socket and a components envelope as
boxes, the hole pattern as the port the case joints it by, its weight stated on its underside, and the socket's
mouth as a port carrying the connector."""
from aicad import M4, USB_C, Bolt, Box, Datum, Holes, Length, Part, mm


def corners(dx, dy, x=0 * mm, y=0 * mm):
    """The four corners of a dx by dy rectangle centred on (x, y): (-,-), (-,+), (+,-), (+,+)."""
    return [(x + u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class ControllerBoard(Part):
    process = "none"  # bought in, not printed
    material = "fr4"
    width: Length = 65 * mm  # along x, the socket's short edge at -x
    depth: Length = 45 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 58 * mm  # hole centre to hole centre, the maker's drawing
    hole_dy: Length = 38 * mm
    hole_d: Length = 4.5 * mm  # the board's own holes, drilled out from 3.2mm for M4 (ISO 273 medium)
    bolt: Bolt = M4  # the screws that hold it down
    parts_h: Length = 12 * mm  # the tallest component
    socket_w: Length = 8.94 * mm  # the USB-C receptacle across the edge (USB_C's opening)
    socket_h: Length = 3.26 * mm  # and above the board
    socket_l: Length = 7.35 * mm  # into the board

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.holes = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on the board's top u is +x and v is +y: the socket at the middle of the -x edge, its front flush with it
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2, 0 * mm))
        self.components = Box(self.width - 2 * self.socket_l - 8 * mm, self.depth - 8 * mm, self.parts_h).on(
            self.board.top, offset=(self.socket_l, 0 * mm))
        self.port("mount", self.holes, face=self.board.bottom, hardware=self.bolt)
        self.port("underside", self.board.bottom, load="up")  # its weight: the standoffs push up on it
        self.mouth = Datum.frame(at=(-self.width / 2, 0 * mm, self.thickness + self.socket_h / 2), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)  # the socket's mouth, n out of it


__main_part__ = ControllerBoard
