"""The bought-in electronics of the gadget: the circuit board with its OLED module, USB-C socket and slide switch
(Pcb), and a 6x6mm tactile button (Tact). Neither is printed: process "none", the board FR4.

Given: the board is 45 x 30 x 1.6mm; the OLED module is 27 x 27mm, 4mm tall, with a 12 x 22mm visible window centred
on it; the buttons are 6x6mm with a 5mm total height; a USB-C socket on one short edge (-x) and a slide switch on one
long edge (+y).
Assumed (a real board's drawing replaces these): four M2 mounting holes 40 x 24mm apart (2.5mm in from each end, 3mm
from each long edge); the OLED module at x = +4 (its edge 0.5mm clear of the right-hand screw posts); the USB-C
receptacle sunk into a notch in the board so its underside is level with the board's (a "sunk" or mid-mount
receptacle: with it on top, its plug's overmold would reach 6.8mm above the board and into the lid); the socket is
flush with the board's edge; the slide switch is a body 7 x 3.4 x 2.5mm with a 2.4 x 1.4 x 1.5mm lever on it (4mm in
all, like the OLED); the button is a 6 x 6 x 3.5mm body with a 3.5mm round cap 1.5mm tall."""
from aicad import (
    M2, USB_C, Bolt, Box, Cylinder, Datum, Holes, Length, Part, Stack, hole, mm,
)

# the board's own sizes (given)
WIDTH, DEPTH, THICKNESS = 45 * mm, 30 * mm, 1.6 * mm
OLED_SIZE, OLED_H = 27 * mm, 4 * mm
WINDOW_X, WINDOW_Y = 22 * mm, 12 * mm  # the visible window, long side along x
OLED_X = 4 * mm  # the module's centre along the board

# assumed: the mounting holes
HOLE_DX, HOLE_DY = 40 * mm, 24 * mm

# assumed: the buttons, 6x6 with a 3.5mm cap, 5mm tall in all
BUTTON_BODY_H = 3.5 * mm
BUTTON_H = 5 * mm
CAP_D = 3.5 * mm
BUTTON_AT = [(-13.5 * mm, 8 * mm), (-13.5 * mm, -8 * mm)]

# assumed: the slide switch on the +y edge
SWITCH_X = -13.5 * mm  # its centre along the board
SWITCH_L, SWITCH_W, SWITCH_H = 7 * mm, 3.4 * mm, 2.5 * mm
LEVER_L, LEVER_W, LEVER_H = 2.4 * mm, 1.4 * mm, 1.5 * mm


SIDES = {"+x": "east", "-x": "west", "+y": "north", "-y": "south"}


def holes_at():
    return [(u, v) for u in (-HOLE_DX / 2, HOLE_DX / 2) for v in (-HOLE_DY / 2, HOLE_DY / 2)]


class Pcb(Part):
    process = "none"
    material = "fr4"
    bolt: Bolt = M2
    socket_l: Length = 7.4 * mm  # the receptacle, into the board (typical)

    def build(self):
        self.board = Box(WIDTH, DEPTH, THICKNESS)
        self.mounting = Holes(hole.clearance(self.bolt, "close"), at=holes_at()).through(self.board.bottom)  # the screws come up from below
        self.oled = Box(OLED_SIZE, OLED_SIZE, OLED_H).on(self.board.top, offset=(OLED_X, 0 * mm))
        # the socket sits level with the board's underside (sunk into a notch), its front flush with the edge
        self.socket = Box(self.socket_l, USB_C.socket_w, USB_C.socket_h).at(-(WIDTH - self.socket_l) / 2, 0 * mm, 0 * mm)
        self.switch = Box(SWITCH_L, SWITCH_W, SWITCH_H).on(
            self.board.top, offset=(SWITCH_X, DEPTH / 2 - SWITCH_W / 2))
        self.lever = Box(LEVER_L, LEVER_W, LEVER_H).on(self.switch.top, offset=(0 * mm, SWITCH_W / 2 - LEVER_W / 2))  # flush with the body's outer face
        # ports
        self.port("mount", self.mounting, face=self.board.top, hardware=self.bolt)
        # the four posts clamp the board's top at its holes and the screws hold it there; the OLED, socket and switch
        # stand on the rest of the face, as parts do on any board
        self.port("top", self.board.top, load="down")
        self.allow("port-obstructed", on=self.top, reason="the posts bear at the four holes only; the rest of the top is the board's parts")
        self.mouth = Datum.frame(at=(-WIDTH / 2, 0 * mm, USB_C.socket_h / 2), normal="-x")
        self.port("usb", self.mouth, hardware=USB_C)
        self.port("socket_face", self.socket.left)
        for d, name in SIDES.items():  # the board's four edges, for the clearance checks
            self.port(f"edge_{name}", self.board.face(d))
        self.port("oled_top", self.oled.top)
        self.port("underside", self.board.bottom)
        self.port("lever_end", self.lever.face("+y"))  # what a fingertip or a nail reaches through the slot
        for i, (u, v) in enumerate(BUTTON_AT):
            frame = Datum.frame(at=(u, v, THICKNESS), normal="+z")
            setattr(self, f"seat_{i}", frame)
            self.port(f"button_{i}", frame)


class Tact(Part):
    process = "none"
    material = "fr4"

    def build(self):
        self.body = Box(6 * mm, 6 * mm, BUTTON_BODY_H)
        self.cap = Cylinder(CAP_D / 2, BUTTON_H - BUTTON_BODY_H).on(self.body.top)
        self.port("seat", self.body.bottom)


__main_part__ = Pcb
