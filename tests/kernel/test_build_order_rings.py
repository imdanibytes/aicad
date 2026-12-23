"""Parts a build order used to fuse or trap: a circlip in its groove (GitHub #279), pins jointed to the part they carry
(#42), a screw in a tapped hole of a part that stands far past it (#21)."""
import pytest

from aicad import M5, Assembly, Box, Cylinder, Datum, Holes, Part, build, build_order, hole, joint, mm, xyz
from aicad.kernel.build_order import orders_of
from aicad.parts import Circlip, Screw, circlip_groove


def _order(cls):
    r = build(cls(), level="heavy")
    assert r.built is not None, r.diagnostics
    [c] = [c for c in r.checks if c.name.startswith("build_order")]
    assert c.passed, c.message
    [plan] = orders_of(r)
    return plan


class Shaft(Part):
    process = "turn"
    material = "steel"

    def build(self):
        self.collar = Cylinder(8 * mm, 5 * mm)
        self.body = Cylinder(4 * mm, 40 * mm)
        circlip_groove(self, "groove", "DIN 471 8", z=25 * mm, end=40 * mm)


class Wheel(Part):
    process = "turn"
    material = "steel"

    def build(self):
        self.body = Cylinder(15 * mm, 19.9 * mm)
        self.bore = Holes(hole.bore(8 * mm, fit="slide"), until="all").through(self.body.top)


class Placed(Assembly):
    def build(self):
        self.shaft = Shaft()
        self.wheel = Wheel().at(0 * mm, 0 * mm, 5 * mm)
        self.clip = Circlip("DIN 471 8")
        self.clip.at(0 * mm, 0 * mm, 25 * mm)

    def checks(self):
        yield build_order(self)


class Jointed(Placed):
    def build(self):
        self.shaft = Shaft()
        self.wheel = Wheel().at(0 * mm, 0 * mm, 5 * mm)
        self.clip = Circlip("DIN 471 8")
        joint(self.shaft.groove_seat, self.clip.bottom)


@pytest.mark.parametrize("cls", [Placed, Jointed])
def test_a_circlip_goes_on_last_along_its_shaft(cls):
    plan = _order(cls)
    assert [s.part for s in plan.steps] == ["shaft", "wheel", "clip"]
    clip = plan.steps[-1]
    assert clip.way == "-z" and clip.how == "sprung into its groove in shaft"
    assert any("circlip pliers" in n for n in clip.notes)
    assert clip.travel == pytest.approx(40 - 25 + 5, abs=0.1)  # past the shaft's end, not its own 0.8mm


class Housing(Part):
    process = "turn"
    material = "steel"

    def build(self):
        self.body = Cylinder(20 * mm, 30 * mm)
        self.pocket = Holes(22 * mm, 25 * mm).through(self.body.top)
        circlip_groove(self, "groove", "DIN 472 22", z=20 * mm, end=30 * mm)


class Bearing(Part):
    def build(self):
        self.body = Cylinder(10.9 * mm, 14.9 * mm)


class InBore(Assembly):
    def build(self):
        self.housing = Housing()
        self.bearing = Bearing().at(0 * mm, 0 * mm, 5 * mm)
        self.clip = Circlip("DIN 472 22")
        self.clip.at(0 * mm, 0 * mm, 20 * mm)

    def checks(self):
        yield build_order(self)


def test_an_internal_circlip_closes_to_pass_its_bore():
    plan = _order(InBore)
    assert [s.part for s in plan.steps] == ["housing", "bearing", "clip"]


class Frame(Part):
    """Two walls on a base, a 10mm hole through each on one axis along x."""

    def build(self):
        self.base = Box(100 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, -40 * mm)
        self.left = Box(10 * mm, 40 * mm, 60 * mm).at(-45 * mm, 0 * mm, -40 * mm)
        self.right = Box(10 * mm, 40 * mm, 60 * mm).at(45 * mm, 0 * mm, -40 * mm)
        self.roof = Box(100 * mm, 40 * mm, 5 * mm).at(0 * mm, 0 * mm, 20 * mm)
        self.side = Datum.frame(at=(-50 * mm, 0 * mm, 0 * mm), normal="-x")
        self.holes = Holes(10 * mm, until="all", at=[xyz(y=0 * mm, z=0 * mm)]).through(self.side)


class Cradle(Part):
    def build(self):
        self.body = Box(60 * mm, 20 * mm, 20 * mm).at(0 * mm, 0 * mm, -10 * mm)
        self.port("left", self.body.left)
        self.port("right", self.body.right)


class Pin(Part):
    def build(self):
        self.body = Cylinder(4 * mm, 30 * mm)
        self.port("foot", self.body.bottom)


class Tilt(Assembly):
    def build(self):
        self.frame = Frame()
        self.cradle = Cradle()
        self.pin_l, self.pin_r = Pin(), Pin()
        joint(self.cradle.left, self.pin_l.foot)
        joint(self.cradle.right, self.pin_r.foot)

    def checks(self):
        yield build_order(self)


def test_pins_jointed_to_what_they_carry_come_off_by_their_own_way():
    plan = _order(Tilt)
    assert [s.part for s in plan.steps][:2] == ["frame", "cradle"], [(s.part, s.companions, s.way) for s in plan.steps]
    assert {(s.part, s.way) for s in plan.steps[2:]} == {("pin_l", "+x"), ("pin_r", "-x")}


class Table(Part):
    """A top tapped from below, on a leg that stands 94mm down past the hole's mouth."""

    def build(self):
        self.top = Box(80 * mm, 40 * mm, 20 * mm)
        self.leg = Box(10 * mm, 40 * mm, 94 * mm).at(35 * mm, 0 * mm, -94 * mm)
        self.under = Datum.frame(at=(-10 * mm, 0 * mm, 0 * mm), normal="-z")
        self.tap = Holes(hole.tapped(M5), 18 * mm).through(self.under)


class Bolted(Assembly):
    def build(self):
        self.table = Table()
        self.screw = Screw("ISO 4762 M5", 16 * mm, thread=True).at(-10 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield build_order(self)


def test_a_screw_is_swept_until_it_is_out_of_its_thread_not_past_the_whole_part():
    screw = _order(Bolted).steps[-1]
    assert (screw.part, screw.way, screw.how) == ("screw", "+z", "screwed into table")
    assert screw.travel == pytest.approx(16 + 5, abs=0.5)
