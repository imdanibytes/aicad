"""The circuit board: 60 x 35 x 1.6mm, four M2.5 mounting holes on a 52 x 27mm
rectangle, a USB-C socket on one short edge with its front flush with the
board's edge, and an envelope for the components (up to 10mm tall) on top.
A bought-in part: process none, material fr4 (defined in project.toml).

The board declares where a cable plugs in (the port `usb`, a frame at the
socket's mouth, n out of it, hardware USB_C) and where it is fastened (the
port `mount`, its hole pattern on the underside)."""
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
    hole_d: Length = 2.7 * mm  # its own M2.5 holes, their real size: no printing allowance
    bolt: Bolt = M2_5
    parts_h: Length = 10 * mm  # the tallest component (given)
    parts_inset: Length = 3 * mm  # the components' envelope keeps this far from the three free edges
    socket_l: Length = 7.4 * mm  # into the board
    overhang: Length = 0 * mm  # the socket's mouth past the board's -x edge: flush (given)

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # the USB-C receptacle's shell on the top face (u +x, v +y), its front at the board's -x edge
        self.socket = Box(self.socket_l, USB_C.socket_w, USB_C.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2 - self.overhang, 0 * mm))
        # the components' envelope: everything up to parts_h on top, clear of the socket's end and the other edges
        env_x = self.width - self.socket_l - 2 * self.parts_inset
        self.components = Box(env_x, self.depth - 2 * self.parts_inset, self.parts_h).on(
            self.board.top, offset=(self.socket_l / 2, 0 * mm))
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)
        self.port("underside", self.board.bottom, load="up")  # the standoffs push up on it: the board rests on them
        self.mouth = Datum.frame(at=(-self.width / 2 - self.overhang, 0 * mm, self.thickness + USB_C.socket_h / 2),
                                 normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)  # the mouth's face, for gap() to the case's outside
