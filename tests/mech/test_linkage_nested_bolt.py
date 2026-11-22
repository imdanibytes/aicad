"""A `mech.LinkPin`'s `bolt=` may be a part inside its link `a` at any depth (the engine's big-end shells, inside the
rod's sub-assembly): the bearing that link `b` turns in, kept out of `turns` against `b` only, and never carried a
second time. A bush whose bore is the pin's diameter touches the pin all round: without it as the pin's bolt the
sweep fails on that touch; with it, it passes."""
from aicad import Assembly, Box, Cylinder, Extrude, Part, Sketch, build, deg, mm
from aicad.kits import mech


class Bed(Part):
    def build(self):
        self.bar = Box(60 * mm, 12 * mm, 5 * mm).at(-25 * mm, 0 * mm, 0 * mm)
        self.pin = Cylinder(4 * mm, 20 * mm)


class Bush(Part):
    def build(self):
        self.body = Cylinder(7 * mm, 5 * mm).at(0 * mm, 0 * mm, 8 * mm)
        self.bore = Extrude(Sketch.circle(4 * mm).on(self.body.end), 5 * mm, cut=True)


class Plate(Part):
    def build(self):
        self.bar = Box(50 * mm, 12 * mm, 5 * mm).at(32 * mm, 0 * mm, 8 * mm)


class Arm(Assembly):
    def build(self):
        self.plate = Plate()
        self.bush = Bush()


class Swing(Assembly):
    declared = True

    def build(self):
        self.bed = Bed()
        self.arm = Arm()
        bolt = self.arm.bush if self.declared else None
        self.lk = mech.Linkage(self.bed, [mech.LinkPin("pivot", self.arm, (0, 0), self.bed, (0, 0), bolt=bolt)],
                               drive="pivot", range=(0 * deg, 90 * deg), name="swing")

    def checks(self):
        yield mech.turns_ok(self, self.lk)


class Undeclared(Swing):
    declared = False


def _sweep(result):
    return next(c for c in result.checks if c.name == "turns(swing)")


def test_a_bush_inside_the_link_is_its_pins_bolt():
    sweep = _sweep(build(Swing()))
    assert sweep.passed, sweep.message


def test_without_it_the_bush_touches_the_pin():
    sweep = _sweep(build(Undeclared()))
    assert not sweep.passed
    assert "bush" in sweep.message and "bed" in sweep.message, sweep.message

