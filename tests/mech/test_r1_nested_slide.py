"""R1 batch 9 (probe c, COMPARISON.md §4 "Friction placeholder inside a moved sub-assembly"): a Slide moving a
sub-assembly that holds the carriages read "no bearing among its parts: a printed bushing's μ 0.25 (a placeholder)",
90.6N of friction against the true 5.8N, and listing the carriages in carried= was refused "inside gantry, which
does not export this motion". drives finds the bearings anywhere in what the slide moves, and carried= takes a
part of a sub-assembly the slide already moves as a unit (counted once)."""
import pytest

from aicad import Assembly, Pose, build, deg, joint, mm, s
from aicad.kits import mech
from aicad.kits.mech import BallNut, BallScrew, Carriage, Coupler, EndSupport, LinearBearing, Nema, Rail, Rod
from tests.mech.test_r1_drives import Axis, Plate, Table


class Sled(Assembly):
    """The axis' table on its four MGN12H, as one sub-assembly (probe c's gantry, holding its own carriages)."""

    def build(self):
        self.table = Table().at(0 * mm, 0 * mm, 45 * mm)
        self.carriages = Carriage("MGN12H").at_each([Pose(x, y, 0 * mm) for x in (-40 * mm, 40 * mm)
                                                     for y in (-50 * mm, 50 * mm)])


class Nested(Axis):
    """tests/mech/test_r1_drives' axis with its table and carriages in a Sled the slide moves."""

    listed = False
    sled_kind = Sled

    def build(self):
        self.base = Plate()
        self.bk = EndSupport(self.units[0]).at(200 * mm, 0 * mm, 0 * mm, **self.placed)
        self.screw = BallScrew(self.screw_name, 450 * mm)
        joint(self.bk.shoulder, self.screw.shoulder)
        self.bf = EndSupport(self.units[1])
        joint(self.screw.float_shoulder, self.bf.shoulder)
        self.nut = BallNut(self.screw_name).at(0 * mm, 0 * mm, 22 * mm, axis="+x")
        self.sled = self.sled_kind()
        self.rails = Rail("MGN12", 450 * mm).at_each([Pose(-225 * mm, y, 0 * mm) for y in (-50 * mm, 50 * mm)])
        self.motor = Nema(23, model=self.motor_model).at(260 * mm, 0 * mm, 22 * mm, axis="-x")
        self.coupler = Coupler(6.35 * mm, self.bore, kind="slit")
        joint(self.screw.motor_tip, self.coupler.seat_b)

    def slide(self):
        carried = [self.nut, self.sled.carriages] if self.listed else [self.nut]
        return mech.Slide(self.sled, along="+x", range=(-100 * mm, 100 * mm), at=0 * mm, carried=carried,
                          rides=[self.rails, self.screw])

    def checks(self):
        yield from super().checks()
        yield mech.turns_ok(self, self.slide())


def _checks(part) -> dict:
    return {c.name: c for c in build(part).checks}


@pytest.fixture(scope="module")
def flat():
    return _checks(Axis())


@pytest.fixture(scope="module")
def nested():
    return _checks(Nested())


@pytest.fixture(scope="module")
def listed():
    return _checks(type("L", (Nested,), {"listed": True})())


def _mu(c):
    return next(i for i in c.inputs if i.name == "μ").value


def test_drives_finds_the_carriages_inside_the_moved_sub_assembly(flat, nested):
    flat_c, c = flat["drives(motor)"], nested["drives(motor)"]
    assert "placeholder" not in c.message and "the blocks' seal drag typical" in c.message, c.message
    assert _mu(c) == 0.004 == _mu(flat_c)
    assert c.measured.value == pytest.approx(flat_c.measured.value, rel=1e-6), (c.message, flat_c.message)


def test_carried_takes_a_part_the_slide_moves_with_its_sub_assembly_counted_once(nested, listed):
    for name, c in listed.items():
        assert c.code != "encapsulation", (name, c.message)
    c = listed["drives(motor)"]
    assert c.measured.value == pytest.approx(nested["drives(motor)"].measured.value, rel=1e-6), c.message
    turns = next(c for n, c in listed.items() if n.startswith("turns"))
    assert turns.status == nested[turns.name].status, (turns.message, nested[turns.name].message)


class Gantry(Sled):
    """The sled carrying a second axis of its own: two 8mm rods along +x on the table, an LM8UU on each (the inner
    axis' ball bushings, which ride rods the outer slide moves too)."""

    def build(self):
        super().build()
        self.x_rod_a = Rod(8 * mm, length=120 * mm).at(-60 * mm, -30 * mm, 70 * mm, axis="+x")
        self.x_rod_b = Rod(8 * mm, length=120 * mm).at(-60 * mm, 30 * mm, 70 * mm, axis="+x")
        self.x_bushing_a = LinearBearing("LM8UU").at(-12 * mm, -30 * mm, 70 * mm, axis="+x")
        self.x_bushing_b = LinearBearing("LM8UU").at(-12 * mm, 30 * mm, 70 * mm, axis="+x")


class Carrying(Nested):
    sled_kind = Gantry


@pytest.fixture(scope="module")
def carrying():
    return _checks(Carrying())


def test_an_inner_axis_bearings_carried_along_are_not_the_outer_slides(carrying):
    """R1 batch 9 review: a bearing inside the moved sub-assembly is the slide's own only where it rides a part the
    slide does not move; the inner axis' LM8UUs on the inner rods (both moved) charged the outer MGN12 axis the ball
    bushings' μ and 0.3N of seal drag each."""
    c = carrying["drives(motor)"]
    assert _mu(c) == 0.004, c.message  # HIWIN's μ for the MGN12 blocks, not the ball bushings'
    assert "the blocks' seal drag typical" in c.message and "LMF13" not in c.message, c.message
    seal = next(i for i in c.inputs if i.name == "seal drag").value
    assert seal.startswith("4 blocks"), seal
