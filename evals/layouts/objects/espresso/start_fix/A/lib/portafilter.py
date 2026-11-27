"""The portafilter: the body locked under the group, the basket in its bore and the handle on its spigot (toward -y).

Axes: origin on the brew axis at the rim (the group's underside), z up, the body hanging below it; the handle points
toward -y.

Dimensions shared by the portafilter's parts (mm)."""
from aicad import Assembly, Cylinder, Extrude, Part, Sketch, mm

from lib.case import GROUP_X
from lib.group import GROUP_Y, GROUP_Z, RECESS_D, SEAT_D

BODY_D = RECESS_D     # the body's outside: as wide as the group's gasket recess, so its rim covers the gasket
BODY_H = 40.0         # rim to the body's bottom
BORE_D = SEAT_D       # the basket's seat
BORE_DEPTH = 34.0
BASKET_D = 58.4       # the basket's outside, 0.3mm each side in the bore (a 58mm basket)
SPIGOT_D = 20.0       # the handle's spigot
SPIGOT_LEN = 20.0     # from inside the body's wall
SPIGOT_Z = -20.0      # its axis below the rim
SPIGOT_START = BODY_D / 2 - 4.0    # inside the body's wall
SOCKET_DEPTH = SPIGOT_LEN - (BODY_D / 2 - SPIGOT_START)   # the handle's socket: the spigot's part outside the body
HANDLE_LEN = 74.0     # the handle's length from the body's outside; the whole machine is then 416mm deep (the inlet sticks 4mm out of the back)
HANDLE_D = 30.0

WALL = 0.8


class Basket(Part):
    """The basket: a stainless filter cup in the portafilter's bore, with a field of fine holes in its floor."""
    process = "none"      # bought: a precision-made 58mm basket
    material = "stainless_316"

    def build(self):
        self.cup = Cylinder(BASKET_D / 2 * mm, BORE_DEPTH * mm).at(0 * mm, 0 * mm, -BORE_DEPTH * mm)
        self.cavity = Extrude(Sketch.circle((BASKET_D / 2 - WALL) * mm).on(self.cup.end), (BORE_DEPTH - WALL) * mm,
                              cut=True)


class Handle(Part):
    """The portafilter's handle: a turned beech grip on the body's spigot."""
    process = "turn"
    material = "beech"

    def build(self):
        self.grip = Cylinder(HANDLE_D / 2 * mm, HANDLE_LEN * mm)
        # the socket on the spigot, 1mm over its diameter
        self.port("tip", self.grip.end)
        self.socket = Extrude(Sketch.circle((SPIGOT_D + 1) / 2 * mm).on(self.grip.start), SOCKET_DEPTH * mm, cut=True)


class PortafilterBody(Part):
    """The portafilter body: a chromed brass cup that locks under the group by two lugs, with two spouts and a spigot for
    the handle."""
    process = "cnc"
    material = "brass"

    def build(self):
        self.body = Cylinder(BODY_D / 2 * mm, BODY_H * mm).at(0 * mm, 0 * mm, -BODY_H * mm)
        self.bore = Extrude(Sketch.circle(BORE_D / 2 * mm).on(self.body.end), BORE_DEPTH * mm, cut=True)
        self.spout_left = Cylinder(5 * mm, 12 * mm).at(-12 * mm, 0 * mm, (-BODY_H - 12) * mm)
        self.spout_right = Cylinder(5 * mm, 12 * mm).at(12 * mm, 0 * mm, (-BODY_H - 12) * mm)
        self.port("spout_bottom", self.spout_left.start)    # the lowest point: what a cup's height is measured from
        self.spigot = Cylinder(SPIGOT_D / 2 * mm, SPIGOT_LEN * mm).at(
            0 * mm, -SPIGOT_START * mm, SPIGOT_Z * mm, axis="-y")


class Portafilter(Assembly):
    """The portafilter: the body locked under the group, the basket in its bore and the handle on its spigot (toward -y)."""
    def build(self):
        self.portafilter_body = PortafilterBody().at(GROUP_X * mm, GROUP_Y * mm, GROUP_Z * mm)
        self.basket = Basket().at(GROUP_X * mm, GROUP_Y * mm, GROUP_Z * mm)
        self.handle = Handle().at(GROUP_X * mm, (GROUP_Y - BODY_D / 2) * mm,
                                  (GROUP_Z + SPIGOT_Z) * mm, axis="-y")
        self.port("tip", self.handle.tip)
        self.port("spout_bottom", self.portafilter_body.spout_bottom)
