"""The circuit board of the enclosure: 60 x 35mm, 1.6mm thick, four M2.5
mounting holes on a 52 x 27mm rectangle (given), a USB-C socket on the middle
of the -x short edge with its front flush with the board's edge (given), and a
10mm components envelope on top (given: components up to 10mm; the envelope's
footprint is assumed). Nothing underneath (given). A bought-in part:
`process = "none"`, material fr4 (declared in project.toml)."""
from aicad import M2_5, USB_C, Bolt, Box, Datum, Holes, Length, Part, mm


def corners(dx, dy, x=0 * mm, y=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle, centred on (x, y)."""
    return [(x + u, y + v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"  # bought in, not printed: no printing lints
    material = "fr4"  # defined in project.toml
    width: Length = 60 * mm
    depth: Length = 35 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 52 * mm  # hole centre to hole centre
    hole_dy: Length = 27 * mm
    bolt: Bolt = M2_5
    hole_d: Length = 2.7 * mm  # the board's own holes (assumed: its real size, no printing allowance)
    parts_h: Length = 10 * mm  # the tallest component (given)
    socket_w: Length = 8.94 * mm  # the USB-C receptacle's shell, across the board's edge
    socket_h: Length = 3.26 * mm  # and its height above the board
    socket_l: Length = 7.4 * mm  # into the board
    overhang: Length = 0 * mm  # the socket's mouth past the board's -x edge: flush (given)

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on top: u +x, v +y. The socket on the -x edge's middle, its mouth at the edge plus `overhang`.
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2 - self.overhang, 0 * mm))
        # the tallest components' envelope: behind the socket and between the mounting holes (assumed footprint)
        env_x0 = -self.width / 2 + self.socket_l + 1 * mm
        env_x1 = self.hole_dx / 2 - 3 * mm
        self.components = Box(env_x1 - env_x0, self.hole_dy - 6 * mm, self.parts_h).on(
            self.board.top, offset=((env_x0 + env_x1) / 2, 0 * mm))
        # fastened by its holes: the port is the hole pattern, on the underside that rests on the standoffs
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
        # the board is carried on the standoffs: the underside takes their push up, on a face port at the same interface
        self.port("underside", self.board.bottom, load="up")
        # where a plug goes in: the middle of the socket's mouth, n out of the socket (-x)
        self.mouth = Datum.frame(at=(-self.width / 2 - self.overhang, 0 * mm, self.thickness + self.socket_h / 2),
                                 normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)  # the mouth's face, for gap() to the case's outside
