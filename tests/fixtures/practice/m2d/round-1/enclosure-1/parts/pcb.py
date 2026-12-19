"""The circuit board: 60 x 35 x 1.6mm, four M2.5 holes on a 52 x 27mm rectangle,
a USB-C socket on its left short edge with its mouth flush with the edge (given),
and an envelope for components up to 10mm tall on top (given). Bought in:
process none, material fr4."""
from aicad import Bolt, Box, Datum, Holes, Length, Part, USB_C, mm

M25 = Bolt("M2.5", d=2.5 * mm, head_d=4.5 * mm, head_h=2.5 * mm, nut_af=5 * mm, nut_h=2 * mm)


def corners(dx, dy, x=0 * mm):
    """Four (u, v) offsets on a dx by dy rectangle, centred on (x, 0)."""
    return [(x + u, v) for u in (-dx / 2, dx / 2) for v in (-dy / 2, dy / 2)]


class Pcb(Part):
    process = "none"
    material = "fr4"
    width: Length = 60 * mm
    depth: Length = 35 * mm
    thickness: Length = 1.6 * mm
    hole_dx: Length = 52 * mm
    hole_dy: Length = 27 * mm
    hole_d: Length = 2.7 * mm  # M2.5 ISO 273 close/medium: the board's own holes, no printing allowance
    parts_h: Length = 10 * mm  # tallest component (given)
    socket_w: Length = 8.94 * mm
    socket_h: Length = 3.26 * mm
    socket_l: Length = 7.4 * mm

    def build(self):
        self.board = Box(self.width, self.depth, self.thickness)
        self.mounting = Holes(self.hole_d, at=corners(self.hole_dx, self.hole_dy)).through(self.board.top)
        # on top: u +x, v +y. The socket's mouth is flush with the board's left edge.
        self.socket = Box(self.socket_l, self.socket_w, self.socket_h).on(
            self.board.top, offset=(self.socket_l / 2 - self.width / 2, 0 * mm))
        # components envelope: everything behind the socket, 10mm tall
        env_l = self.width - self.socket_l - 1 * mm
        self.components = Box(env_l, self.depth - 2 * mm, self.parts_h).on(
            self.board.top, offset=((self.socket_l - 1 * mm) / 2 + 0.5 * mm, 0 * mm))
        self.port("mount", self.mounting, face=self.board.bottom, hardware=M25)
        self.mouth = Datum.frame(at=(-self.width / 2, 0 * mm, self.thickness + self.socket_h / 2), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)
