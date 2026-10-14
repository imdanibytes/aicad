"""The base: a floor plate, a deck on four columns above it, and the crank's handle.

The floor and the deck carry the crank shaft's and the countershaft's 608s (the floor's from above, the deck's from
below), the floor the post's and the idler's pins, and the deck's central hole passes the Earth tube.
"""
from aicad import (BEARING_608, M3_FLAT, M3_HEATSET, Cylinder, Extrude, Holes, Part, Pose, Sketch, hole, mm, xyz)

from lib.dims import DECK_T, DECK_Z, FLOOR_T, PC, PI, PS, SHAFT, SHAFT_FLAT
from lib.gears import D8

SIZE = 200 * mm  # the plate: inside the 220mm bed
COLUMN_AT = 87 * mm  # the columns' and floor screws' x and y, plus and minus
COLUMN_D = 16 * mm
COLUMN_H = DECK_Z - FLOOR_T
EARTH_HOLE_D = 54 * mm  # 3mm a side round the 48mm Earth tube
POST_SOCKET = 8 * mm  # how deep the floor holds the post, the idler's pin


CORNERS = [(sx * COLUMN_AT, sy * COLUMN_AT) for sx in (-1, 1) for sy in (-1, 1)]


def corners():
    return [xyz(x=x, y=y) for x, y in CORNERS]


class Floor(Part):
    """The floor, printed bottom down: seats for the two 608s the crank shaft and countershaft stand in, press sockets
    for the post at the axis and the idler's pin, and four countersunk M3 holes up into the columns' inserts."""

    def build(self):
        self.plate = Extrude(Sketch.rect(SIZE, SIZE), FLOOR_T)
        self.post_socket = Holes(hole.bore(SHAFT, fit="press"), at=[xyz(x=0 * mm, y=0 * mm)],
                                 depth=POST_SOCKET).through(self.plate.end)
        self.pin_socket = Holes(hole.bore(SHAFT, fit="press"), at=[xyz(x=PI[0] * mm, y=PI[1] * mm)],
                                depth=POST_SOCKET).through(self.plate.end)
        self.seats = Holes(hole.bore(BEARING_608, fit="press", shoulder=True),
                           at=[xyz(x=PC[0] * mm, y=PC[1] * mm), xyz(x=PS[0] * mm, y=PS[1] * mm)]).through(self.plate.end)
        self.screws = Holes(hole.clearance(M3_FLAT, seat="countersink"), at=corners()).through(self.plate.start)
        self.port("screws", self.screws, hardware=M3_FLAT)


class Deck(Part):
    """The deck, modelled as assembled (its columns hang from it) and printed top down: seats for the two 608s from
    below, the hole for the Earth tube, and an M3 heat-set insert in the foot of each column."""

    print_direction = (0, 0, -1)

    def build(self):
        self.plate = Extrude(Sketch.rect(SIZE, SIZE), DECK_T)
        self.columns = Cylinder(COLUMN_D / 2, COLUMN_H).at_each(
            [Pose(x, y, -COLUMN_H) for x, y in CORNERS])
        self.earth_hole = Extrude(Sketch.circle(EARTH_HOLE_D / 2).on(self.plate.end), None, cut=True)
        self.seats = Holes(hole.bore(BEARING_608, fit="press", shoulder=True),
                           at=[xyz(x=PC[0] * mm, y=PC[1] * mm), xyz(x=PS[0] * mm, y=PS[1] * mm)]).through(self.plate.start)
        self.inserts = Holes(hole.insert(M3_HEATSET)).through(self.columns.bottom)
        self.port("inserts", self.inserts, hardware=M3_HEATSET)


HANDLE_R = 32 * mm  # the knob's radius about the crank shaft: its orbit stays 3mm outside the Earth tube's flange (r 36mm)


class Handle(Part):
    """The crank: an arm 32mm long on the crank shaft (a D-bore), a knob 14mm across standing on its end.
    It prints flat, the arm on the bed."""

    ARM = 6 * mm

    def build(self):
        self.arm = Extrude(Sketch.slot(length=HANDLE_R + 18 * mm, width=18 * mm).at(HANDLE_R / 2, 0 * mm), self.ARM)
        self.knob = Cylinder(7 * mm, 8 * mm).at(HANDLE_R, 0 * mm, self.ARM)
        self.bore = Holes(hole.bore(D8, fit="snug"), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.arm.end)  # at the shaft, not the slot's middle
