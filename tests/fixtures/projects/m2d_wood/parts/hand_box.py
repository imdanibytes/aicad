"""The kit box made by hand, the M2c way: every board cuts its own fingers
and its own groove with `Extrude(cut=True)` from shared parameters, and the
assembly only places them. It must build to the same geometry as
kit_box.py (spec M2d criterion 3).

Each wall is modelled along x, 9mm thick along y, standing on z = 0, its
inner face at +y. A corner is the T x T x HEIGHT block where two walls
cross, cut into FINGERS slabs along z: the front and back keep the even
slabs (0, 2, 4, 6) and lose the odd ones; the sides lose the even ones."""
from itertools import combinations

from aicad import Assembly, Box, Extrude, Length, Part, Sketch, deg, mm, no_interference

LENGTH = 120 * mm
WIDTH = 80 * mm
HEIGHT = 60 * mm
T = 9 * mm
BOTTOM_T = 6 * mm
BOTTOM_UP = 6 * mm
DEPTH = 3 * mm  # the groove: a third of the wall
FINGERS = 7  # slabs per corner: 60mm / 9mm is 6.7, the nearest odd count is 7
SLAB = HEIGHT / FINGERS


class HandWall(Part):
    process = "none"
    material = "plywood"
    length: Length = LENGTH
    keeps_even = True  # the front and back keep the even slabs; the sides (HandSide) the odd ones

    def build(self):
        self.board = Box(self.length, T, HEIGHT)
        lost = range(1, FINGERS, 2) if self.keeps_even else range(0, FINGERS, 2)
        for end, x in (("l", -self.length / 2 + T / 2), ("r", self.length / 2 - T / 2)):
            for k in lost:
                notch = Sketch.rect(T, T).at(x, 0 * mm, (k + 1) * SLAB)
                setattr(self, f"slot_{end}{k}", Extrude(notch, SLAB, cut=True))
        groove = Sketch.rect(self.length - 2 * T + 2 * DEPTH, DEPTH).at(0 * mm, T / 2 - DEPTH / 2,
                                                                         BOTTOM_UP + BOTTOM_T)
        self.groove = Extrude(groove, BOTTOM_T, cut=True)


class HandSide(HandWall):
    keeps_even = False


class HandBottom(Part):
    process = "none"
    material = "plywood"

    def build(self):
        self.board = Box(LENGTH - 2 * T + 2 * DEPTH, WIDTH - 2 * T + 2 * DEPTH, BOTTOM_T)


class HandBox(Assembly):
    def build(self):
        self.front = HandWall().at(0 * mm, -WIDTH / 2 + T / 2, 0 * mm)
        self.back = HandWall().at(0 * mm, WIDTH / 2 - T / 2, 0 * mm, turn=180 * deg)
        self.left = HandSide(length=WIDTH).at(-LENGTH / 2 + T / 2, 0 * mm, 0 * mm, turn=-90 * deg)
        self.right = HandSide(length=WIDTH).at(LENGTH / 2 - T / 2, 0 * mm, 0 * mm, turn=90 * deg)
        self.bottom = HandBottom().at(0 * mm, 0 * mm, BOTTOM_UP)

    def checks(self):
        parts = [self.front, self.back, self.left, self.right, self.bottom]
        for a, b in combinations(parts, 2):
            yield no_interference(a, b)
