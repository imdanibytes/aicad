"""Option B for the planter: a finger-jointed cedar box, 900 x 400 x 400mm outside, its 12mm
cedar floor in a groove in the four walls, on four 45mm leg blocks, 100mm tall. Not the chosen
design (see parts/planter_box.py); kept out of parts/ so aicad test does not build it, and built
here only to compare with the posts-and-slats design. A wall is modelled as one 25mm board 400mm
tall: a maker would glue a wide panel up from three boards (not modelled)."""
from itertools import combinations

from aicad import Assembly, Box, Length, Part, check, deg, mm, no_interference
from aicad.kits import wood

T = 25 * mm
FLOOR_T = 12 * mm


class Wall(Part):
    length: Length = 900 * mm
    height: Length = 400 * mm

    def build(self):
        self.board = Box(self.length, T, self.height)


class Floor(Part):
    length: Length = 842 * mm
    width: Length = 342 * mm

    def build(self):
        self.board = Box(self.length, self.width, FLOOR_T)


class Leg(Part):
    def build(self):
        self.block = Box(45 * mm, 45 * mm, 100 * mm)


class PlanterBoxed(Assembly):
    width: Length = 900 * mm
    depth: Length = 400 * mm
    height: Length = 400 * mm
    leg: Length = 100 * mm
    raised: Length = 20 * mm  # the groove's lower edge above the walls' bottom edge

    def build(self):
        w, d, h, leg = self.width, self.depth, self.height, self.leg
        self.front = Wall(length=w, height=h).at(0 * mm, -d / 2 + T / 2, leg)
        self.back = Wall(length=w, height=h).at(0 * mm, d / 2 - T / 2, leg, turn=180 * deg)
        self.left = Wall(length=d, height=h).at(-w / 2 + T / 2, 0 * mm, leg, turn=-90 * deg)
        self.right = Wall(length=d, height=h).at(w / 2 - T / 2, 0 * mm, leg, turn=90 * deg)
        depth = wood.groove_depth(T)
        self.floor = Floor(length=w - 2 * T + 2 * depth, width=d - 2 * T + 2 * depth).at(0 * mm, 0 * mm, leg + self.raised)
        self.legs = Leg().at_each([(w / 2 - 22.5 * mm, d / 2 - 22.5 * mm), (-w / 2 + 22.5 * mm, d / 2 - 22.5 * mm),
                                   (-w / 2 + 22.5 * mm, -d / 2 + 22.5 * mm), (w / 2 - 22.5 * mm, -d / 2 + 22.5 * mm)])
        self.fl = wood.finger_joint(self.front, self.left, reason="a box corner, a jig")
        self.fr = wood.finger_joint(self.front, self.right, reason="a box corner, a jig")
        self.bl = wood.finger_joint(self.back, self.left, reason="a box corner, a jig")
        self.br = wood.finger_joint(self.back, self.right, reason="a box corner, a jig")
        for name in ("front", "back", "left", "right"):
            setattr(self, f"groove_{name}", wood.groove(getattr(self, name), self.floor, clearance=0.2 * mm,
                                                        reason="the floor floats in a groove, unglued"))

    def checks(self):
        for a, b in combinations([self.front, self.back, self.left, self.right, self.floor], 2):
            yield no_interference(a, b)


__main_part__ = PlanterBoxed
