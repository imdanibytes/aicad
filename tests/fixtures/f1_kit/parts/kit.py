"""F1 Task 10's fixture: a cnc base, a printed bracket and a cnc cap on it, a 200mm MGN12 with a carriage, two screw
joints (the bracket's declared, the cap's derived), a `buy`, a `step_note`, a `build_order`, and no cable."""
from aicad import (M3, M5, Assembly, Box, Holes, Part, build_order, buy, hole, joint, mm, screw_fits, step_note, xyz)
from aicad.parts import Carriage, Rail


class Plate(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 16 * mm).at(0 * mm, 0 * mm, -16 * mm)
        self.taps = Holes(hole.tapped(M5), 12 * mm, at=[xyz(x=-30 * mm, y=0 * mm), xyz(x=30 * mm, y=0 * mm)]) \
            .through(self.body.top)
        self.small = Holes(hole.tapped(M3), 8 * mm, at=[xyz(x=0 * mm, y=30 * mm)]).through(self.body.top)
        self.allow("cnc-tap-depth", reason="drilled to the thread end: the fixture's taps are short on purpose")


class Bracket(Part):
    process = "fdm"
    material = "petg"

    def build(self):
        self.body = Box(80 * mm, 20 * mm, 6 * mm)
        self.holes = Holes(hole.clearance(M5), at=[xyz(x=-30 * mm, y=0 * mm), xyz(x=30 * mm, y=0 * mm)]) \
            .through(self.body.top)


class Cap(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(30 * mm, 20 * mm, 5 * mm)
        self.holes = Holes(hole.clearance(M3), at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)


class Kit(Assembly):
    def build(self):
        self.plate = Plate()
        self.bracket = Bracket()
        self.cap = Cap().at(0 * mm, 30 * mm, 0 * mm)
        self.rail = Rail("MGN12", 200 * mm).at(0 * mm, -30 * mm, 0 * mm)
        self.car = Carriage("MGN12H")
        joint(self.rail.top, self.car.rail)

    def checks(self):
        yield screw_fits(M5, 16 * mm, through=self.bracket.holes, into=self.plate.taps)
        yield buy("Loctite 243", 10, unit="ml", why="the bracket's screws")
        yield step_note(self.bracket, "the inserts first")
        yield build_order(self)


__main_part__ = Kit
