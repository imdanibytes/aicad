"""The circuit board of the enclosure example: 50 x 30 mm, with an M3 mounting
hole in each corner and a USB-C socket at its left end. A bought-in part:
`process = "none"` and its own material, as the housing-electronics skill
models a board (`aicad skill housing-electronics`; it was the
fdm-enclosures guide's, now deprecated).

The socket's front overhangs the board's edge by `overhang`, and the board
declares where a cable plugs in: the port `usb`, a frame at the middle of the
socket's mouth, n pointing out of it, with the connector as its hardware.
The case puts a `Plug` there and cuts its opening with it."""
from aicad import M3, USB_C, Bolt, Box, Datum, Holes, Length, Part, clearance, mm


def corners(dx, dy, x=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle, centred on (x, 0)."""
    return [(x + u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"  # bought in, not printed: no printing lints
    material = "fr4"  # defined in project.toml
    width: Length = 50 * mm
    depth: Length = 30 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 43 * mm  # hole centre to hole centre
    hole_dy: Length = 23 * mm
    bolt: Bolt = M3
    overhang: Length = 1.3 * mm  # the socket's mouth past the board's left edge
    socket_w: Length = 8.94 * mm  # the USB-C receptacle's shell, across the board's edge
    socket_h: Length = 3.26 * mm  # and its height above the board
    socket_l: Length = 7.4 * mm  # into the board

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(clearance(self.bolt), at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # the socket stands on the board's top at its left end: on top, u is +x and v is +y
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2 - self.overhang, 0 * mm))
        # The board is fastened by its holes: the port is the hole pattern, on
        # the underside that rests on the standoffs.
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
        # The pattern takes no load: the board's weight is stated on the same
        # underside, where the standoffs push up on it.
        self.port("underside", self.board.bottom, load="up")
        # where a plug goes in: the middle of the socket's mouth, n out of the socket (-x)
        self.mouth = Datum.frame(at=(-self.width / 2 - self.overhang, 0 * mm, self.thickness + self.socket_h / 2),
                                 normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)  # the mouth's face, for gap() to the case's outside
