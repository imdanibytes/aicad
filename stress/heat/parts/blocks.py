"""Heat with an answer by hand. Every case is a block or a rod in 25 C still air."""
from aicad import Assembly, Box, Length, Part, W, mm
from aicad.kits import thermal

__main_part__ = None
AIR = thermal.convection(10, 10, 10)

EXPECT = {
    # 100mm cube: 0.06 m2 x (10 + 4 e sigma T^3), black (0.95): 5.72 -> 15.72 W/m2K: 20W -> 21.2K rise, 46.2 C
    "Cube": dict(ok=True, level="heavy", note="46.2 C by hand; asked for below 48"),
    "Cube2": dict(ok=False, level="heavy", note="46.2 C by hand; asked for below 45"),
    # rod 10x10x500 steel (45 W/mK) with 20W in one end block: conduction 1D: far end cold, the hot end hundreds of K
    "Rod": dict(ok=False, level="heavy", note="20W through 100mm2 of steel 500 long: the hot end passes 300 C, the mean is far lower; one node per part hides it"),
}


class Cubelet(Part):
    emissivity = 0.95

    def build(self):
        self.body = Box(100 * mm, 100 * mm, 100 * mm)


class Cube(Assembly):
    limit = 48

    def build(self):
        self.block = Cubelet()

    def checks(self):
        yield thermal.source(self.block, 20 * W)
        yield thermal.network(ambient=25, convection=AIR)
        yield thermal.temps_ok(self.block, below=self.limit)


class Cube2(Cube):
    limit = 45


class Heater(Part):
    material = "copper"
    emissivity = 0.05

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 10 * mm)
        self.port("out", self.body.right)


class Bar(Part):
    material = "steel"
    emissivity = 0.5

    def build(self):
        self.body = Box(500 * mm, 10 * mm, 10 * mm).at(255 * mm, 0 * mm, 0 * mm)


class Rod(Assembly):
    """A 20W cartridge on the end of a long steel bar: 1D fin, m = sqrt(h P / k A), T_hot = q / sqrt(h P k A)."""

    def build(self):
        self.heater = Heater()
        self.bar = Bar()

    def checks(self):
        yield thermal.source(self.heater, 20 * W)
        yield thermal.network(ambient=25, convection=AIR)
        yield thermal.temps_ok(self.heater, below=200)
        yield thermal.temps_ok(self.bar, below=200)


