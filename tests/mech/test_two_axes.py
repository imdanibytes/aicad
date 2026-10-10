"""turns over two slides (G2b Task 9, spec §4, §9.2): each pair along the motion it has relative to the other, a
carriage riding a gantry swept over the whole rectangle, so a part in the middle of the travel is met."""
from aicad import Assembly, Box, Part, build, mm
from aicad.kits import mech


class Gantry(Part):
    def build(self):
        self.beam = Box(200 * mm, 20 * mm, 10 * mm).at(0 * mm, 0 * mm, 20 * mm)


class Car(Part):
    def build(self):
        self.block = Box(20 * mm, 20 * mm, 10 * mm).at(-80 * mm, 0 * mm, 32 * mm)


class Hanger(Part):
    """A 4 x 4mm post hanging into the carriage's height (z 31 to 45) at the middle of the travel, over the gantry."""

    def build(self):
        self.post = Box(4 * mm, 4 * mm, 14 * mm).at(0 * mm, 50 * mm, 31 * mm)


class Table(Assembly):
    post = False

    def build(self):
        self.gantry = Gantry()
        self.car = Car()
        if self.post:
            self.hanger = Hanger()

    def checks(self):
        y = mech.Slide(self.gantry, along="+y", range=(0 * mm, 100 * mm), carried=[self.car])
        x = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm))
        yield mech.turns(self, [x, y])


def test_two_slides_cover_the_rectangle():
    """Spec §9.2: turns over two slides covers the rectangle: the post is met only inside it (the carriage at x 80,
    the gantry at y 50), never on its edges."""
    [c] = [x for x in build(type("T", (Table,), {"post": True})()).checks if x.name.startswith("turns")]
    assert c.status == "fail" and "car" in c.message and "hanger" in c.message, c.message


def test_a_clear_table_passes_each_class():
    [c] = [x for x in build(Table()).checks if x.name.startswith("turns")]
    assert c.status == "pass" and "along car" in c.message, c.message


class Stand(Part):
    """A 4 x 4mm post under the travel, 14mm below the gantry: met by nothing, in the rectangle's class."""

    def build(self):
        self.post = Box(4 * mm, 4 * mm, 6 * mm).at(0 * mm, 50 * mm, 0 * mm)


class Stood(Table):
    def build(self):
        super().build()
        self.stand = Stand()


def test_the_rectangle_says_how_far_apart_its_lines_are():
    [c] = [x for x in build(Stood()).checks if x.name.startswith("turns")]
    assert c.status == "pass", c.message
    assert "over the rectangle (gantry's range on 11 lines of car, 16mm apart)" in c.message, c.message


def test_an_also_pair_moving_together_is_refused():
    from aicad.errors import AicadError

    class Together(Table):
        def checks(self):
            y = mech.Slide(self.gantry, along="+y", range=(0 * mm, 100 * mm), carried=[self.car])
            x = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm))
            yield mech.turns(self, [x, y], also=[(self.car, self.car)])

    import pytest

    with pytest.raises(AicadError) as exc:
        list(Together().record().checks())
    assert "move together" in exc.value.message, exc.value.message
