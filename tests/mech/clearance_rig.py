"""A small rig for the closest pair and the clearance listing (one motion state, W2 spec §2.5, #66.2 and #63.3):
a 20mm car on a base plate, slid 40mm along +x (`travel`, a motion port), toward a wall.

- the car's bottom `lift` mm over the base's top (0: touching it, all the way);
- the wall's near face at `wall_x - 2.5`, so the car's +x face (x 10 as built, 50 at the stroke's end) clears it by
  `wall_x - 52.5` at the end (under 0: the sweep fails), and by `wall_x - 12.5` as built;
- `peg`: a still peg sunk 2mm into the car's +x side as built (an overlap the listing names)."""
from aicad import Assembly, Box, Part, mm
from aicad.kits import mech


class Plate(Part):
    def build(self):
        self.body = Box(200 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)  # z -10 to 0


class Car(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)  # x -10 to 10, z 0 to 10 (placed `lift` up)


class Wall(Part):
    def build(self):
        self.body = Box(5 * mm, 40 * mm, 30 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Peg(Part):
    def build(self):
        self.body = Box(4 * mm, 4 * mm, 4 * mm)  # placed at x 10, its middle: 2mm into the car


class Rig(Assembly):
    lift = 1.0
    wall_x = 80.0
    peg = False

    def build(self):
        self.base = Plate()
        self.car = Car().at(0 * mm, 0 * mm, self.lift * mm)
        self.wall = Wall().at(self.wall_x * mm, 0 * mm, 0 * mm)
        if self.peg:
            self.stud = Peg().at(10 * mm, 0 * mm, (self.lift + 3) * mm)
        self.slide = mech.Slide(self.car, "+x", (0 * mm, 40 * mm))
        self.port("travel", self.slide)

    def checks(self):
        yield mech.turns_ok(self, self.slide)


RIG_FILE = '''from aicad import Assembly, Box, Part, mm
from aicad.kits import mech


class Plate(Part):
    def build(self):
        self.body = Box(200 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Car(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


class Wall(Part):
    def build(self):
        self.body = Box(5 * mm, 40 * mm, 30 * mm).at(0 * mm, 0 * mm, -10 * mm)


class Rig(Assembly):
    def build(self):
        self.base = Plate()
        self.car = Car().at(0 * mm, 0 * mm, {lift} * mm)
        self.wall = Wall().at({wall_x} * mm, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.car, "+x", (0 * mm, 40 * mm))
        self.port("travel", self.slide)

    def checks(self):
        yield mech.turns_ok(self, self.slide)


__main_part__ = Rig
'''
"""The rig as a project's part file (`aicad build`, `aicad measure` through the CLI), `lift` and `wall_x` filled
in."""
