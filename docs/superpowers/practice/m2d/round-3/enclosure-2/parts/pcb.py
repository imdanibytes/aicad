"""The circuit board of the enclosure: 60 x 35 x 1.6mm, four M2.5 mounting holes
on a 52 x 27mm rectangle, up to 10mm of components on top and nothing under it,
and a USB-C socket on one short edge (its -x end), its front flush with the
board's edge. A bought-in part: `process = "none"`, material fr4.

The board declares where a cable plugs in: the port `usb`, a frame at the middle
of the socket's mouth (n out of it, -x), with USB_C as its hardware."""
from aicad import M2_5, USB_C, Bolt, Box, Datum, Holes, Length, Part, mm


def corners(dx, dy, x=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle, centred on (x, 0)."""
    return [(x + u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"  # bought in, not printed: no printing lints
    material = "fr4"  # defined in project.toml
    width: Length = 60 * mm
    depth: Length = 35 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 52 * mm  # hole centre to hole centre (given)
    hole_dy: Length = 27 * mm
    bolt: Bolt = M2_5
    parts_h: Length = 10 * mm  # the tallest component (given)
    socket_w: Length = 8.94 * mm  # the USB-C receptacle's shell, across the board's edge
    socket_h: Length = 3.26 * mm  # and its height above the board
    socket_l: Length = 7.4 * mm  # into the board
    overhang: Length = 0 * mm  # the socket's mouth past the board's edge: flush (given)

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        # the board's own holes: M2.5 clearance, no printing allowance
        self.mounting = Holes(2.7 * mm, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # the socket stands on the board's top at its -x end, centred across it: on top, u is +x and v is +y
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2 - self.overhang, 0 * mm))
        # the components' envelope: from behind the socket to 1mm short of the far edge, 1mm in from the long edges
        env_l = self.width - self.socket_l - 1 * mm
        self.components = Box(env_l, self.depth - 2 * mm, self.parts_h).on(
            self.board.top, offset=(self.socket_l / 2 - 0.5 * mm, 0 * mm))
        # fastened by its holes: the port is the hole pattern, on the underside that rests on the standoffs
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
        # where a plug goes in: the middle of the socket's mouth, n out of the socket (-x)
        self.mouth = Datum.frame(at=(-self.width / 2 - self.overhang, 0 * mm, self.thickness + self.socket_h / 2),
                                 normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)  # the mouth's face, for gap() to the case's outside
