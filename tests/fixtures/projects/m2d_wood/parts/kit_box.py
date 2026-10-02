"""A 9mm plywood box, 120 x 80 x 60mm outside, made with the wood kit: a
finger joint at each corner and a 6mm bottom in a groove in all four walls,
6mm up from the bottom edge (spec M2d criterion 3).

Every wall is the same `Wall` part: modelled along x, 9mm thick along y,
standing on z = 0, its inner face at +y. The sides are turned so their
inner faces point into the box too."""
from itertools import combinations

from aicad import Assembly, Box, Length, Part, deg, mm, no_interference
from aicad.kits import wood

LENGTH = 120 * mm  # outside, along x
WIDTH = 80 * mm  # outside, along y
HEIGHT = 60 * mm
T = 9 * mm  # the walls' plywood
BOTTOM_T = 6 * mm
BOTTOM_UP = 6 * mm  # the groove's lower edge above the walls' bottom edge
DEPTH = wood.groove_depth(T)  # 3mm: the bottom reaches this far into each wall


class Wall(Part):
    process = "none"
    material = "plywood"
    length: Length = LENGTH

    def build(self):
        self.board = Box(self.length, T, HEIGHT)


class Bottom(Part):
    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(LENGTH - 2 * T + 2 * DEPTH, WIDTH - 2 * T + 2 * DEPTH, BOTTOM_T)


class KitBox(Assembly):
    def build(self):
        self.front = Wall().at(0 * mm, -WIDTH / 2 + T / 2, 0 * mm)
        self.back = Wall().at(0 * mm, WIDTH / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = Wall(length=WIDTH).at(-LENGTH / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = Wall(length=WIDTH).at(LENGTH / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = Bottom().at(0 * mm, 0 * mm, BOTTOM_UP)
        self.fl = wood.finger_joint(self.front, self.left, reason="the strongest easy corner in plywood")
        self.fr = wood.finger_joint(self.front, self.right, reason="the strongest easy corner in plywood")
        self.bl = wood.finger_joint(self.back, self.left, reason="the strongest easy corner in plywood")
        self.br = wood.finger_joint(self.back, self.right, reason="the strongest easy corner in plywood")
        self.gf = wood.groove(self.front, self.bottom, reason="the bottom floats in a groove")
        self.gb = wood.groove(self.back, self.bottom, reason="the bottom floats in a groove")
        self.gl = wood.groove(self.left, self.bottom, reason="the bottom floats in a groove")
        self.gr = wood.groove(self.right, self.bottom, reason="the bottom floats in a groove")

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
