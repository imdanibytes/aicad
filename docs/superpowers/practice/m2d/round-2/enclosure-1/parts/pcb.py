"""The circuit board of the case in enclosure.py: 60 x 35mm, 1.6mm thick, four M2.5
mounting holes on a 52 x 27mm rectangle, components up to 10mm tall on top, nothing
underneath, and a USB-C socket in the middle of one short edge, its front flush with
the board's edge.

A bought-in part: `process = "none"`, material fr4 (defined in project.toml). The
board declares where a cable plugs in (the port `usb`, a frame at the middle of the
socket's mouth, n out of the socket) and how it is fastened (the port `mount`, the
hole pattern, on its underside)."""
from aicad import M2_5, USB_C, Bolt, Box, Datum, Holes, Length, Part, mm


def corners(dx, dy, x=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle, centred on (x, 0)."""
    return [(x + u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"  # bought in, not printed: no printing lints
    material = "fr4"
    width: Length = 60 * mm  # along x, the socket at the -x end
    depth: Length = 35 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 52 * mm  # hole centre to hole centre
    hole_dy: Length = 27 * mm
    hole_d: Length = 2.7 * mm  # the board's own M2.5 holes (its real size: no printing allowance)
    bolt: Bolt = M2_5
    parts_h: Length = 10 * mm  # the tallest component above the board
    parts_from: Length = 9 * mm  # the components start this far from the socket end
    parts_to: Length = 3 * mm  # and stop this far short of the far end
    overhang: Length = 0 * mm  # the socket's mouth past the -x edge: flush
    socket_w: Length = 8.94 * mm  # the USB-C receptacle's shell, across the board's edge
    socket_h: Length = 3.26 * mm  # and its height above the board
    socket_l: Length = 7.4 * mm  # into the board

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on the board's top, u is +x and v is +y: the socket at the middle of the -x edge
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2 - self.overhang, 0 * mm))
        # the components' envelope: the lid has to clear it
        length = self.width - self.parts_from - self.parts_to
        self.components = Box(length, self.depth - 6 * mm, self.parts_h).on(
            self.board.top, offset=(-self.width / 2 + self.parts_from + length / 2, 0 * mm))
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
        # where a plug goes in: the middle of the socket's mouth, n out of the socket (-x)
        self.mouth = Datum.frame(at=(-self.width / 2 - self.overhang, 0 * mm, self.thickness + self.socket_h / 2),
                                 normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)  # the mouth's face, for gap() to the case's outside
        # the board's edges, for gap() to the case's inner walls
        self.port("usb_edge", self.board.left)
        self.port("far_edge", self.board.right)
        self.port("front_edge", self.board.front)
        self.port("back_edge", self.board.back)
