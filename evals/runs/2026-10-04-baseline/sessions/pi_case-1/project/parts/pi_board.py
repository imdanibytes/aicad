"""The Raspberry Pi 4 Model B board, bought in (`process = "none"`, FR4), as the
housing-electronics skill models a board: its outline, its own mounting holes,
each connector's body as a box, and the port where a plug goes in.

Coordinates are the board's own, measured on the official mechanical drawing
as I remember it (the catalog has no Raspberry Pi: assumed, to be checked
against the drawing). px runs from the microSD end to the USB end, py from the
edge with the USB-C and HDMI sockets:

- the board is 85 x 56mm, 1.4mm thick; four 2.7mm holes on a 58 x 49mm
  rectangle, 3.5mm in from the SD end and from the USB-C/HDMI edge;
- on the py=0 edge: USB-C power (px 11.2), micro-HDMI 0 (26.0) and 1 (39.5),
  the 3.5mm audio jack (53.5, not used here); their fronts are flush with the
  board's edge;
- on the px=85 edge: the two stacked USB 2 sockets (py 9), the two stacked
  USB 3 sockets (py 27) and the Ethernet jack (py 45.75); their fronts
  stand out 2mm past the edge;
- the microSD socket is under the board at the px=0 end, centred on py=28,
  with its mouth flush with the edge;
- along the py=56 edge: the 2 x 20 GPIO header, 50.8 x 5.1 x 8.5mm above the board.
"""
from aicad import M2_5, USB_C, Bolt, Box, Connector, Datum, Holes, Length, Part, clearance, mm

# Plug envelopes the catalog lacks (it has USB_C only). Typical figures for the
# plug's tip (what goes into the socket) and its moulding, from plug makers' data
# sheets as I remember them: assumed, not from a document the project holds.
MICRO_HDMI = Connector(name="MICRO_HDMI", socket_w=6.5 * mm, socket_h=2.9 * mm, tip_w=6.4 * mm, tip_h=2.8 * mm,
                       tip_length=5.5 * mm, overmold_w=11.5 * mm, overmold_h=5.5 * mm, overmold_length=20 * mm,
                       max_recess=1 * mm)
# one opening for two stacked USB-A plugs: the tips are 12 x 4.5mm at a 7.5mm pitch
USB_A_STACK = Connector(name="USB_A_STACK", socket_w=13.1 * mm, socket_h=15.6 * mm, tip_w=12 * mm, tip_h=12 * mm,
                        tip_length=12 * mm, overmold_w=14 * mm, overmold_h=16 * mm, overmold_length=20 * mm,
                        max_recess=1 * mm)
RJ45 = Connector(name="RJ45", socket_w=16 * mm, socket_h=13.5 * mm, tip_w=11.7 * mm, tip_h=12 * mm,
                 tip_length=15 * mm, overmold_w=14 * mm, overmold_h=14 * mm, overmold_length=25 * mm,
                 max_recess=1 * mm)
# a microSD card (11 x 15 x 1mm) and the fingertip room round its edge
MICRO_SD = Connector(name="MICRO_SD", socket_w=12 * mm, socket_h=1.5 * mm, tip_w=11 * mm, tip_h=1 * mm,
                     tip_length=15 * mm, overmold_w=13 * mm, overmold_h=5 * mm, overmold_length=10 * mm,
                     max_recess=1 * mm)

LENGTH = 85 * mm
WIDTH = 56 * mm
HOLE_DX = 58 * mm
HOLE_DY = 49 * mm
HOLE_INSET = 3.5 * mm  # the holes' centres from the SD end and from the py=0 edge

# the sockets that stand out of the px=85 edge: name, py of the middle, width, height, length into the board
RIGHT_SOCKETS = (("usb2", 9.0, 13.1, 15.6, 17.4), ("usb3", 27.0, 13.1, 15.6, 17.4), ("eth", 45.75, 16.0, 13.5, 21.2))


def px(x):
    """A board coordinate along its length (a number of mm) as an offset from the board's centre."""
    return (x - 42.5) * mm


def py(y):
    return (y - 28) * mm


class PiBoard(Part):
    process = "none"  # bought in, not printed
    material = "fr4"
    thickness: Length = 1.4 * mm
    overhang: Length = 2 * mm  # the USB and Ethernet fronts past the px=85 edge
    bolt: Bolt = M2_5

    def holes_at(self):
        return [(px((HOLE_INSET + i * HOLE_DX) / mm), py((HOLE_INSET + j * HOLE_DY) / mm))
                for i in (0, 1) for j in (0, 1)]

    def build(self):
        t = self.thickness
        self.board = Box(LENGTH, WIDTH, t)
        # its own holes, 2.7mm, the board maker's size (no printing allowance)
        self.mounting = Holes(2.7 * mm, at=self.holes_at()).through(self.board.top)

        # the sockets on the top: a Box each, its front at the edge or past it. On the top, u is +x and v is +y.
        # USB-C, micro-HDMI: flush with the py=0 edge (the front is the box's -y face)
        for name, x, w, h, length in (("usbc", 11.2, 8.94, 3.26, 7.4), ("hdmi0", 26.0, 6.5, 2.9, 5.8),
                                       ("hdmi1", 39.5, 6.5, 2.9, 5.8)):
            self.add(f"sock_{name}", Box(w * mm, length * mm, h * mm).on(
                self.board.top, offset=(px(x), py(0) + length * mm / 2)))
        # the USB stacks and the Ethernet jack: their fronts stand out past the px=85 edge
        for name, y, w, h, length in RIGHT_SOCKETS:
            self.add(f"sock_{name}", Box(length * mm, w * mm, h * mm).on(
                self.board.top, offset=(px(85) + self.overhang - length * mm / 2, py(y))))
        self.audio = Box(6.5 * mm, 12 * mm, 6 * mm).on(self.board.top, offset=(px(53.5), py(0) + 6 * mm))
        self.header = Box(50.8 * mm, 5.1 * mm, 8.5 * mm).on(self.board.top, offset=(px(32.5), py(52.5)))
        self.soc = Box(15 * mm, 15 * mm, 3 * mm).on(self.board.top, offset=(px(29), py(27)))
        # the microSD socket under the board at the px=0 end, its mouth flush with the edge
        self.sd_socket = Box(12 * mm, 12 * mm, 1.5 * mm).at(px(0) + 6 * mm, py(28), -1.5 * mm)

        # the board is fastened by its holes: the port is the hole pattern on its underside
        self.port("mount", self.mounting, face=self.board.bottom, hardware=self.bolt)

        # where a plug goes in: the middle of each socket's mouth, n out of the socket
        self.m_usbc = Datum.frame(at=(px(11.2), py(0), t + 3.26 * mm / 2), normal="-y")
        self.m_hdmi0 = Datum.frame(at=(px(26.0), py(0), t + 2.9 * mm / 2), normal="-y")
        self.m_hdmi1 = Datum.frame(at=(px(39.5), py(0), t + 2.9 * mm / 2), normal="-y")
        x_front = px(85) + self.overhang
        self.m_usb2 = Datum.frame(at=(x_front, py(9.0), t + 15.6 * mm / 2), normal="+x")
        self.m_usb3 = Datum.frame(at=(x_front, py(27.0), t + 15.6 * mm / 2), normal="+x")
        self.m_eth = Datum.frame(at=(x_front, py(45.75), t + 13.5 * mm / 2), normal="+x")
        self.m_sd = Datum.frame(at=(px(0), py(28), -0.75 * mm), normal="-x")
        self.port("usbc", self.m_usbc, hardware=USB_C)
        self.port("hdmi0", self.m_hdmi0, hardware=MICRO_HDMI)
        self.port("hdmi1", self.m_hdmi1, hardware=MICRO_HDMI)
        self.port("usb2", self.m_usb2, hardware=USB_A_STACK)
        self.port("usb3", self.m_usb3, hardware=USB_A_STACK)
        self.port("eth", self.m_eth, hardware=RJ45)
        self.port("sd", self.m_sd, hardware=MICRO_SD)
        # the mouths' faces, for gap() to the case's outside
        self.port("usbc_face", self.sock_usbc.front)
        self.port("hdmi0_face", self.sock_hdmi0.front)
        self.port("hdmi1_face", self.sock_hdmi1.front)
        self.port("usb2_face", self.sock_usb2.right)
        self.port("usb3_face", self.sock_usb3.right)
        self.port("eth_face", self.sock_eth.right)
        self.port("sd_face", self.sd_socket.left)
        # the board's four edges, for gap() to the case's inner walls
        self.port("edge_left", self.board.left)
        self.port("edge_right", self.board.right)
        self.port("edge_front", self.board.front)
        self.port("edge_back", self.board.back)
