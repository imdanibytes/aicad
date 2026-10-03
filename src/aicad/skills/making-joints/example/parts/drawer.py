"""A small drawer box, 300 x 250 x 90mm outside: 12mm pine walls and a 6mm
plywood bottom.

Intake:
- purpose: a drawer for a desk, for stationery (given);
- what it carries: a few kilograms on its bottom (assumed);
- plain or fancy: plain, but the user wants the corners to show (given);
- constraints: 12mm pine for the walls, 6mm plywood for the bottom, a
  table saw with a finger-joint jig (given).

Options: rebated corners (the easiest, but a rebate hides the corner the
user wants to see), dovetails (the heirloom corner, by hand; tails on the
sides, pins on the front and back) and finger joints (strong, easy with the
user's jig, and they show). Chosen: finger joints (`wood.finger_joint`), the
convention for a solid-wood box with a jig. The walls' grain runs round the
drawer, horizontal on every wall, so it moves evenly (not modelled).

The bottom floats in a groove in all four walls (`wood.groove`), 10mm up
from their bottom edge, unglued, a third of the wall deep
(`wood.groove_depth`), with 0.2mm of clearance on each face and at the
groove's floor so it slides in. Plywood does not move, so it reaches the
groove's depth less that clearance (`resources/numbers.md`); a solid-wood
bottom would stop about 1mm short each side.

Every wall is one `Wall` part, modelled along x, 12mm thick along y,
standing on z = 0, its inner face +y; the sides are turned so their inner
faces point into the drawer. The walls overlap at each corner by a wall's
thickness, which the finger joint cuts into fingers and sockets."""
from itertools import combinations

from aicad import Assembly, Box, Length, Part, check, deg, mm, no_interference
from aicad.kits import wood

T = 12 * mm  # the walls' pine
BOTTOM_T = 6 * mm
FLOATS = "the bottom floats in a groove, unglued"


class Wall(Part):
    material = "pine"
    length: Length = 300 * mm
    height: Length = 90 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class Bottom(Part):
    material = "plywood"
    length: Length = 284 * mm
    width: Length = 234 * mm

    def build(self):
        self.board = Box(self.length, self.width, BOTTOM_T)


class Drawer(Assembly):
    length: Length = 300 * mm  # outside, along x
    width: Length = 250 * mm  # outside, along y
    height: Length = 90 * mm
    raised: Length = 10 * mm  # the groove's lower edge above the walls' bottom edge

    def build(self):
        l, w, h = self.length, self.width, self.height
        self.front = Wall(length=l, height=h).at(0 * mm, -w / 2 + T / 2, 0 * mm)
        self.back = Wall(length=l, height=h).at(0 * mm, w / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=w, height=h).at(-l / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=w, height=h).at(l / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        depth = wood.groove_depth(T)  # 4mm: how far the bottom reaches into each wall
        self.bottom = Bottom(length=l - 2 * T + 2 * depth, width=w - 2 * T + 2 * depth).at(0 * mm, 0 * mm, self.raised)
        self.fl = wood.finger_joint(self.front, self.left)
        self.fr = wood.finger_joint(self.front, self.right)
        self.bl = wood.finger_joint(self.back, self.left)
        self.br = wood.finger_joint(self.back, self.right)
        self.gf = wood.groove(self.front, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gb = wood.groove(self.back, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gl = wood.groove(self.left, self.bottom, clearance=0.2 * mm, reason=FLOATS)
        self.gr = wood.groove(self.right, self.bottom, clearance=0.2 * mm, reason=FLOATS)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
        yield check("the groove's lower edge is 4mm or more above the walls' bottom edge (typical)",
                    self.raised >= 4 * mm)


__main_part__ = Drawer
