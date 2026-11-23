"""turns through exported motions (A1 spec §3, §4, §9.2): one sub-assembly class placed twice, the second turned
90deg, swept over its rectangle from the machine above it, meets what its flat twin meets, where it meets it; one
exported slide sweeps the whole machine; an exported swing and follower report the lift; an unexported motion is
refused naming the port to add."""
import re

import pytest

from aicad import Assembly, Box, Length, Part, build, deg, mm
from aicad.kits import mech
from tests.mech.test_swing import PenLift
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


class Rail(Part):
    def build(self):
        self.beam = Box(200 * mm, 20 * mm, 10 * mm)  # along its x, z 0 to 10


class Car(Part):
    def build(self):
        self.block = Box(20 * mm, 20 * mm, 2 * mm).at(-80 * mm, 0 * mm, 10 * mm)  # z 10 to 12, at x -80 when built


class Pen(Part):
    """A 4 x 4mm pen beside the car, 14mm out along its y, from z -27 to 12 (placed 40mm up: world z 13 to 52)."""

    def build(self):
        self.tip = Box(4 * mm, 4 * mm, 39 * mm).at(-80 * mm, 14 * mm, -27 * mm)


class Pin(Part):
    """A 2 x 2mm pin standing on the car, 14mm along it from the car's middle, 8mm to its -y, z 12 to 15."""

    def build(self):
        self.post = Box(2 * mm, 2 * mm, 3 * mm).at(-66 * mm, -8 * mm, 12 * mm)


class Unit(Assembly):
    """One axis: a car on a rail at `pos` (0 to 160mm along the rail's x), carrying the pen or the pin; it exports
    its travel and its car."""

    pos: Length = 0 * mm
    tool = Pen

    def build(self):
        self.rail = Rail()
        self.car = Car().at(self.pos, 0 * mm, 0 * mm)
        self.tip = self.tool().at(self.pos, 0 * mm, 0 * mm)
        self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm), at=self.pos, carried=[self.tip],
                                rides=[self.rail])
        self.port("travel", self.slide)
        self.port("car", self.car)


class Bed(Unit):
    tool = Pin


class Machine(Assembly):
    """The pen's unit 40mm up along world x; the pin's unit turned 90deg (its rail along world y), 60mm along -y:
    the pin (world x 7 to 9, y pos - 127 to pos - 125, z 12 to 15) meets the pen (x pos - 82 to pos - 78, y 12 to
    16, z 13 to 52) only inside the rectangle: the pen's car at 85 to 91mm, the bed's at 137 to 143mm."""

    z = 40 * mm  # the pen's unit's height

    def build(self):
        self.x = Unit().at(0 * mm, 0 * mm, self.z)
        self.y = Bed().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield mech.turns_ok(self, [self.x.travel, self.y.travel])


class Flat(Assembly):
    """`Machine`'s twin built flat: the same parts at the same places, the bed's turned by hand."""

    z = 40 * mm

    def build(self):
        self.x_rail = Rail().at(0 * mm, 0 * mm, self.z)
        self.x_car = Car().at(0 * mm, 0 * mm, self.z)
        self.x_tip = Pen().at(0 * mm, 0 * mm, self.z)
        self.y_rail = Rail().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)
        self.y_car = Car().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)
        self.y_tip = Pin().at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        x = mech.Slide(self.x_car, along="+x", range=(0 * mm, 160 * mm), carried=[self.x_tip], rides=[self.x_rail])
        y = mech.Slide(self.y_car, along="+y", range=(0 * mm, 160 * mm), carried=[self.y_tip], rides=[self.y_rail])
        yield mech.turns_ok(self, [x, y])


def _turns(assembly):
    [c] = [c for c in build(assembly).checks if c.name.startswith("turns")]
    return c


def _positions(message: str) -> list[float]:
    return [float(v) for v in re.findall(r"at (-?[\d.]+)mm", message)]


@pytest.fixture(scope="module")
def both():
    return _turns(Machine()), _turns(Flat())


def test_two_axes_from_one_class_meet_where_their_flat_twin_does(both):
    nested, flat = both
    assert nested.status == flat.status == "fail", (nested.message, flat.message)
    assert nested.message.startswith("at x.car at 86mm, y.car at 137mm, machine.x.tip and machine.y.tip touch or "
                                     "overlap"), nested.message
    assert flat.message.startswith("at x_car at 86mm, y_car at 137mm, flat.x_tip and flat.y_tip"), flat.message
    assert _positions(nested.message)[:2] == _positions(flat.message)[:2] == [86.0, 137.0]
    assert nested.location == pytest.approx(flat.location, abs=1e-6)
    assert nested.name == "turns(x.car, y.car)"


def test_a_clear_machine_passes_as_its_flat_twin():
    """The pen's unit 3mm higher: its tip at z 16, 1mm over the pin: each pair on the same lines as its twin's."""
    nested = _turns(type("Higher", (Machine,), {"z": 43 * mm})())
    flat = _turns(type("HigherFlat", (Flat,), {"z": 43 * mm})())
    assert nested.status == flat.status == "pass", (nested.message, flat.message)
    assert "over the rectangle: each pair on its own lines of y.car's range across x.car: 12 lines for 4 pairs" \
        in nested.message, nested.message
    assert "12 lines for 4 pairs" in flat.message, flat.message


class Under(Assembly):
    """`Machine` with the bed's unit flipped under (axis="-z", then turned 90deg) 20mm up: the same two axes swept
    over the rectangle and along the bed alone."""

    def build(self):
        self.x = Unit().at(0 * mm, 0 * mm, 40 * mm)
        self.y = Bed().at(0 * mm, -60 * mm, 20 * mm, turn=90 * deg, axis="-z")

    def checks(self):
        yield mech.turns_ok(self, [self.x.travel, self.y.travel], name="rect")
        yield mech.turns_ok(self, self.y.travel, name="one")


class UnderFlat(Assembly):
    """`Under`'s twin built flat, the bed's slide along `along`: where the flipped unit's +x points in the world."""

    along = (1.0, 0.0, 0.0)

    def build(self):
        self.x_rail = Rail().at(0 * mm, 0 * mm, 40 * mm)
        self.x_car = Car().at(0 * mm, 0 * mm, 40 * mm)
        self.x_tip = Pen().at(0 * mm, 0 * mm, 40 * mm)
        self.y_rail = Rail().at(0 * mm, -60 * mm, 20 * mm, turn=90 * deg, axis="-z")
        self.y_car = Car().at(0 * mm, -60 * mm, 20 * mm, turn=90 * deg, axis="-z")
        self.y_tip = Pin().at(0 * mm, -60 * mm, 20 * mm, turn=90 * deg, axis="-z")

    def checks(self):
        x = mech.Slide(self.x_car, along="+x", range=(0 * mm, 160 * mm), carried=[self.x_tip], rides=[self.x_rail])
        y = mech.Slide(self.y_car, along=self.along, range=(0 * mm, 160 * mm), carried=[self.y_tip],
                       rides=[self.y_rail])
        yield mech.turns_ok(self, [x, y], name="rect")
        yield mech.turns_ok(self, y, name="one")


def _flat_names(message: str) -> str:
    """A message with the nested machine's paths (`under.x.car`, `x.car`) as its flat twin's (`x_car`)."""
    message = re.sub(r"\b[a-z_]+\.(x|y)\.(car|tip|rail)\b", r"\1_\2", message)
    message = re.sub(r"\b(x|y)\.(car|tip|rail)\b", r"\1_\2", message)
    return re.sub(r"\b[a-z_]+\.([xy]_(?:car|tip|rail))\b", r"\1", message)


def test_a_flipped_sub_assembly_meets_what_its_flat_twin_meets():
    """A1 final fixes (carry-over 3): the bed's unit placed with axis= (flipped under) and turned: the rectangle fails
    where its flat twin fails, at the same place, and the bed's own stroke passes as the twin's does."""
    from aicad.kernel.evaluate import placed_direction

    nested = build(Under())
    along = tuple(round(c, 12) + 0.0 for c in placed_direction(nested.built.children["y"], (1.0, 0.0, 0.0)))
    flat = build(type("UnderFlat", (UnderFlat,), {"along": along})())
    for name, status in (("rect", "fail"), ("one", "pass")):
        [n] = [c for c in nested.checks if c.name == name]
        [f] = [c for c in flat.checks if c.name == name]
        assert n.status == f.status == status, (n.message, f.message)
        assert _flat_names(n.message) == _flat_names(f.message), (n.message, f.message)
        if status == "fail":
            assert n.location == pytest.approx(f.location, abs=1e-6)


def test_one_exported_slide_sweeps_the_whole_machine():
    class Along(Machine):
        def build(self):
            self.x = Unit().at(0 * mm, 0 * mm, 40 * mm)
            self.y = Bed(pos=140 * mm).at(0 * mm, -60 * mm, 0 * mm, turn=90 * deg)  # the pin on the pen's line

        def checks(self):
            yield mech.turns_ok(self, self.x.travel)

    c = _turns(Along())
    assert c.status == "fail" and c.name == "turns(x.car)", c.message
    assert c.message.startswith("at x.car at 85") and "along.x.tip and along.y.tip touch or overlap" in c.message, \
        c.message


def test_an_exported_swing_and_follower_report_the_lift():
    class Lift(PenLift):
        def build(self):
            super().build()
            self.swing = self.lift()
            self.pen = mech.Follower(self.collar, along="+z", rides_on=self.swing)
            self.port("swing", self.swing)
            self.port("pen", self.pen)

    class Carriage(Assembly):
        def build(self):
            self.lift_unit = Lift().at(10 * mm, 0 * mm, 5 * mm, turn=90 * deg)

        def checks(self):
            yield mech.turns_ok(self, [self.lift_unit.swing, self.lift_unit.pen])

    [c] = [c for c in build(Carriage()).checks if c.path == "carriage"]
    assert c.status == "pass" and "collar travels 4.8" in c.message, c.message
    assert c.name == "turns(lift_unit.horn)"


def test_an_unexported_motion_is_refused_naming_the_port():
    class Quiet(Unit):
        def build(self):
            self.rail = Rail()
            self.car = Car()
            self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm))

    class Prying(Assembly):
        def build(self):
            self.x = Quiet()

        def checks(self):
            yield mech.turns_ok(self, self.x.slide)

    [c] = [c for c in build(Prying()).checks if c.path == "prying"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'x.car is inside x, which does not export this motion: add self.port("travel", self.slide) in ' \
           'Quiet.build(), and name it self.x.travel (aicad help addressing)' in c.message, c.message


class Stroked(Unit):
    """A unit with a `travel` param: a Slide's port name is taken, so its export is named by its attribute. The car
    1mm over the rail: clear over the whole stroke."""

    travel: Length = 0 * mm

    def build(self):
        self.rail = Rail()
        self.car = Car().at(0 * mm, 0 * mm, 1 * mm)
        self.slide = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm))


def _top(unit, motion):
    class Top(Assembly):
        def build(self):
            self.x = unit()

        def checks(self):
            yield mech.turns_ok(self, motion(self))

    [c] = [c for c in build(Top()).checks if c.path == "top"]
    return c


def test_a_taken_port_name_names_the_export_by_its_attribute():
    c = _top(Stroked, lambda s: s.x.slide)
    assert c.code == "encapsulation", c.message
    assert 'add self.port("slide", self.slide) in Stroked.build(), and name it self.x.slide' in c.message, c.message

    class Exporting(Stroked):  # the fix it names is a legal port beside the param
        def build(self):
            super().build()
            self.port("slide", self.slide)

    c = _top(Exporting, lambda s: s.x.slide)
    assert c.status == "pass", c.message


def test_a_slide_made_by_a_method_is_kept_and_exported_as_its_travel():
    class Made(Unit):
        def build(self):
            self.rail = Rail()
            self.car = Car()

        def slide(self):
            return mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm), rides=[self.rail])

    c = _top(Made, lambda s: s.x.slide())
    assert c.code == "encapsulation", c.message
    assert ('keep one and export it in Made.build() (self.travel = <the Slide>; self.port("travel", self.travel)), '
            'forwarded a level at a time, then name it self.x.travel') in c.message, c.message


def test_a_belt_in_an_exported_axis_is_re_solved_where_its_axis_is_placed():
    """G2b's belt axis turned 90deg in a holder, its stroke swept from the holder through its export: the band passes
    0.3mm over the low post at every step, as when the axis sweeps itself (tests/mech/test_belt_motion.py)."""
    from tests.mech.test_belt_motion import Axis, LowPost

    class Exporting(Axis):
        post = LowPost

        def build(self):
            super().build()
            self.port("travel", self.slide())

    class Holder(Assembly):
        def build(self):
            self.axis = Exporting().at(50 * mm, 20 * mm, 0 * mm, turn=90 * deg)

        def checks(self):
            yield mech.turns_ok(self, self.axis.travel)

    checks = build(Holder()).checks
    [mine] = [c for c in checks if c.path == "holder"]
    [theirs] = [c for c in checks if c.path == "holder.axis"]
    assert mine.status == theirs.status == "pass", (mine.message, theirs.message)
    assert "(axis.belt re-solved at every step); closest holder.axis.belt and holder.axis.stop, 0.3mm" in mine.message
    assert "(belt re-solved at every step); closest holder.axis.belt and holder.axis.stop, 0.3mm" in theirs.message


class Roof(Part):
    def build(self):
        self.plate = Box(40 * mm, 40 * mm, 3 * mm).at(0 * mm, 0 * mm, 30 * mm)


class Wall(Part):
    def build(self):
        self.w = Box(5 * mm, 40 * mm, 40 * mm).at(50 * mm, 0 * mm, 20 * mm)


class Lid(Assembly):
    def build(self):
        self.roof = Roof()


class Hatch(Assembly):
    """A slide on a whole sub-assembly (D1-era: `Slide(self.cover)`, the cover an Assembly): the roof (x -20 to 20)
    runs into the wall at x 47.5 when the slide is 27.5mm along."""

    def build(self):
        self.cover = Lid()
        self.wall = Wall()
        self.lid = mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm))

    def checks(self):
        yield mech.turns_ok(self, self.lid)


def test_a_slide_of_a_whole_sub_assembly_moves_its_parts():
    [c] = [c for c in build(Hatch()).checks if c.name == "turns(cover)"]
    assert c.status == "fail" and "at cover at 27.5" in c.message and "hatch.wall" in c.message, c.message
    assert "cover.roof does not move" not in c.message, c.message


# A1 batch fixes: a follower is refused unless exported (T4-I1); a sub-assembly moved whole by a swing or in a grid.


def test_an_unexported_follower_is_refused_on_its_swings_export():
    class Half(PenLift):
        def build(self):
            super().build()
            self.swing = self.lift()
            self.pen = mech.Follower(self.collar, along="+z", rides_on=self.swing)
            self.port("swing", self.swing)

    class Carriage(Assembly):
        def build(self):
            self.lift_unit = Half()

        def checks(self):
            yield mech.turns_ok(self, [self.lift_unit.swing, self.lift_unit.pen])

    [c] = [c for c in build(Carriage()).checks if c.path == "carriage"]
    assert c.status == "fail" and c.code == "encapsulation", c.message
    assert 'lift_unit.collar is inside lift_unit, which does not export this motion: add self.port("follower", ' \
           'self.pen) in Half.build(), and name it self.lift_unit.follower' in c.message, c.message


class Hinge(Part):
    """A small block at y -40, its axis frame at the origin along +y."""

    def build(self):
        from aicad import Datum

        self.block = Box(2 * mm, 2 * mm, 2 * mm).at(0 * mm, -40 * mm, 0 * mm)
        self.f = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal="+y")
        self.port("axis", self.f)


class Low(Part):
    def build(self):
        self.w = Box(5 * mm, 40 * mm, 20 * mm).at(32.5 * mm, 0 * mm, 10 * mm)  # x 30 to 35, z 0 to 20


def test_a_swing_of_a_whole_sub_assembly_turns_its_parts():
    """The lid (its roof z 28.5 to 31.5) swung 90deg about +y comes down at x 28.5 to 31.5 into the low wall."""

    class Flap(Assembly):
        def build(self):
            self.hinge = Hinge()
            self.cover = Lid()
            self.wall = Low()

        def checks(self):
            yield mech.turns_ok(self, mech.Swing(self.cover, about=self.hinge.axis, range=(0 * deg, 90 * deg),
                                              rides=[self.hinge]))

    [c] = [c for c in build(Flap()).checks if c.name == "turns(cover)"]
    assert c.status == "fail" and "flap.wall" in c.message and "cover.roof" in c.message, c.message
    assert "does not move" not in c.message, c.message


def test_a_grid_with_a_whole_sub_assembly_on_one_slide_moves_its_parts():
    class Peg(Part):
        def build(self):
            self.p = Box(4 * mm, 4 * mm, 4 * mm).at(0 * mm, -80 * mm, 0 * mm)

    class Table(Assembly):
        def build(self):
            self.cover = Lid()
            self.wall = Wall()
            self.peg = Peg()

        def checks(self):
            yield mech.turns_ok(self, [mech.Slide(self.cover, along="+x", range=(0 * mm, 60 * mm)),
                                    mech.Slide(self.peg, along="+y", range=(0 * mm, 10 * mm))])

    [c] = [c for c in build(Table()).checks if c.path == "table" and c.name.startswith("turns")]
    assert c.status == "fail" and "table.wall" in c.message and "cover.roof" in c.message, c.message
    assert "does not move" not in c.message, c.message


def test_shifts_sum_within_one_frame_only():
    from aicad.checks import Shift, sum_shifts

    a, b = Unit(), Bed()
    out = sum_shifts([Shift((1.0, 0.0, 0.0), frame=a), Shift((0.0, 0.0, 3.0), frame=b),
                      Shift((0.0, 2.0, 0.0), frame=a)])
    assert [(s.vector, s.frame) for s in out] == [((1.0, 2.0, 0.0), a), ((0.0, 0.0, 3.0), b)]
