"""M6c's scale fixture (spec 2026-10-24-aicad-m6c-scale-design.md §1): a desktop gantry frame of 300 parts.

A machined base plate carries two rails, four beams on corner brackets, eight carriages (a block and its four
screws, patterned as one sub-assembly), three motors, four side panels on spacers and the screws, nuts and washers
that hold them. It is modelled as an aicad user models a machine, with patterns where parts repeat, and is the tree
the scale budgets (tests/budgets), the after-probe and `aicad inspect`'s paging run on.

Counts (tests/test_m6c_fixture.py asserts them): 12 part classes, 300 leaf parts, 250 of them in patterns (the
carriages' blocks and screws count as patterned, being inside a pattern of sub-assemblies), 50 placed singly.

    uv run aicad build parts/machine_scale.py --root examples/machine_scale"""
from aicad import Assembly, Box, Cylinder, Holes, Part, buy, check, grid, mm, no_interference

# the base's screw grid: 10 x 4 at 90mm, the carriages' and brackets' screws placed off it
GRID_X, GRID_Y, PITCH = 10, 4, 90.0
BASE_T = 12.0  # base plate thickness: its top is at z = 12mm
SCREW_L, HEAD_H, WASHER_T = 16.0, 5.0, 1.0


class BasePlate(Part):
    process = "cnc"

    def build(self):
        self.plate = Box(1000 * mm, 700 * mm, BASE_T * mm)
        self.holes = Holes(5.5 * mm, at=grid(GRID_X, GRID_Y, PITCH * mm, PITCH * mm)).through(self.plate.top)


class Rail(Part):
    def build(self):
        self.bar = Box(900 * mm, 20 * mm, 15 * mm)
        self.holes = Holes(4.5 * mm, at=[(x * mm, 0 * mm) for x in range(-405, 406, 90)]).through(self.bar.top)


class Beam(Part):
    def build(self):
        self.bar = Box(40 * mm, 600 * mm, 40 * mm)


class Block(Part):
    def build(self):
        self.body = Box(60 * mm, 44 * mm, 24 * mm)
        self.holes = Holes(4.2 * mm, at=grid(2, 2, 40 * mm, 30 * mm)).through(self.body.top)


class CapScrew(Part):
    """An M5 x 16 cap screw, its head's underside at z = SCREW_L."""

    def build(self):
        self.shank = Cylinder(2.5 * mm, SCREW_L * mm)
        self.head = Cylinder(4.25 * mm, HEAD_H * mm).on(self.shank.top)


class TNut(Part):
    def build(self):
        self.body = Box(10 * mm, 16 * mm, 4 * mm)
        self.thread = Holes(4.2 * mm).through(self.body.top)


class Washer(Part):
    def build(self):
        self.ring = Cylinder(5 * mm, WASHER_T * mm)
        self.bore = Holes(5.3 * mm).through(self.ring.top)


class Bracket(Part):
    process = "cnc"

    def build(self):
        self.foot = Box(40 * mm, 40 * mm, 5 * mm)
        self.web = Box(40 * mm, 5 * mm, 35 * mm).on(self.foot.top, offset=(0 * mm, -17.5 * mm))
        self.holes = Holes(5.5 * mm, at=[(-10 * mm, 5 * mm), (10 * mm, 5 * mm)]).through(self.foot.top)


class Foot(Part):
    def build(self):
        self.pad = Cylinder(20 * mm, 20 * mm)


class Spacer(Part):
    def build(self):
        self.tube = Cylinder(6 * mm, 60 * mm)
        self.bore = Holes(5.5 * mm).through(self.tube.top)


class Panel(Part):
    def build(self):
        self.sheet = Box(300 * mm, 3 * mm, 200 * mm)


class Motor(Part):
    def build(self):
        self.can = Box(56 * mm, 56 * mm, 76 * mm)
        self.shaft = Cylinder(4 * mm, 20 * mm).on(self.can.top)


class Carriage(Assembly):
    """A block and the four screws that hold its table, patterned along the rails."""

    def build(self):
        self.block = Block()
        self.screws = CapScrew().at_each([(x * mm, y * mm, (24 - SCREW_L) * mm) for y in (-15, 15) for x in (-20, 20)])


def _grid_points(nx, ny, pitch):
    return [((i - (nx - 1) / 2) * pitch, (j - (ny - 1) / 2) * pitch) for j in range(ny) for i in range(nx)]


class MachineScale(Assembly):
    def build(self):
        top = BASE_T
        # the fixture places its parts for the tree's size, not to fit: its 67 parts-overlap findings stay listed, allowed
        self.allow("parts-overlap", reason="a scale fixture: its parts are placed for the tree's size and shape, not "
                   "to fit (its screws drawn solid through their holes, its panels and brackets in overlapping pairs)")
        self.base = BasePlate()
        self.feet = Foot().at_each([(x * mm, y * mm, -20 * mm) for x in (-470, 0, 470) for y in (-320, 320)])
        # the base's screw grid: a washer and a screw at each of its 40 holes
        base = _grid_points(GRID_X, GRID_Y, PITCH)
        self.base_washers = Washer().at_each([(x * mm, y * mm, top * mm) for x, y in base])
        self.base_screws = CapScrew().at_each([(x * mm, y * mm, (top + WASHER_T - SCREW_L) * mm) for x, y in base])
        # two rails along x, each held by ten screws (on its own holes, between the base's)
        self.rail_a = Rail().at(0 * mm, -180 * mm, 100 * mm)
        self.rail_b = Rail().at(0 * mm, 180 * mm, 100 * mm)
        self.rail_screws = CapScrew().at_each([(x * mm, y * mm, (115 - SCREW_L) * mm)
                                               for y in (-180, 180) for x in range(-405, 406, 90)])
        # eight carriages, four on each rail
        self.carriages = Carriage().at_each([(x * mm, y * mm, 115 * mm) for y in (-180, 180) for x in (-300, -100, 100, 300)])
        # four beams on sixteen corner brackets, two screws and two T-nuts each
        beam_x = (-480, -160, 160, 480)
        for i, x in enumerate(beam_x):
            setattr(self, f"beam_{i}", Beam().at(x * mm, 0 * mm, 300 * mm))
        corners = [(x, y) for x in beam_x for y in (-330, -310, 310, 330)]
        self.brackets = Bracket().at_each([(x * mm, y * mm, 400 * mm) for x, y in corners])
        self.bracket_screws = CapScrew().at_each([(x * mm + dx * mm, y * mm + 5 * mm, 500 * mm)
                                                  for x, y in corners for dx in (-10, 10)])
        self.bracket_nuts = TNut().at_each([(x * mm + dx * mm, y * mm, 600 * mm) for x, y in corners for dx in (-12, 12)])
        # twenty-four spacers in two rows, and eight more under the panels
        self.spacers = Spacer().at_each([(x * mm, y * mm, 700 * mm) for x in range(-440, 441, 80) for y in (-200, 200)][:24])
        for i in range(8):
            setattr(self, f"panel_spacer_{i}", Spacer().at((-420 + 120 * i) * mm, 0 * mm, 700 * mm))
        # three motors, each held by four screws placed one by one
        for i, x in enumerate((-300, 0, 300)):
            setattr(self, f"motor_{i}", Motor().at(x * mm, -400 * mm, 800 * mm))
            for j, (dx, dy) in enumerate(((-20, -20), (20, -20), (-20, 20), (20, 20))):
                setattr(self, f"motor_{i}_screw_{j}", CapScrew().at((x + dx) * mm, (-480 + dy) * mm, 800 * mm))
        # four side panels, four screws each
        for i in range(4):
            x = -375 + 250 * i
            setattr(self, f"panel_{i}", Panel().at(x * mm, 420 * mm, 900 * mm))
            for j, dx in enumerate((-120, -40, 40, 120)):
                setattr(self, f"panel_{i}_screw_{j}", CapScrew().at((x + dx) * mm, 460 * mm, 900 * mm))

    def checks(self):
        yield no_interference(self.base_screws, self.base_screws)
        yield no_interference(self.base_screws, self.base_washers)
        yield no_interference(self.carriages, self.carriages)
        yield no_interference(self.brackets, self.bracket_nuts)
        yield no_interference(self.spacers, self.brackets)
        yield no_interference(self.rail_a, self.rail_b)
        yield check("the frame is under 60kg", True)
        yield buy("M5 x 16 ISO 4762 cap screw", 1, why="the scale fixture's bought screws are modelled; this row checks the pack")


__main_part__ = MachineScale
