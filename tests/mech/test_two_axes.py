"""turns over two slides (G2b Task 9, spec §4, §9.2): each pair along the motion it has relative to the other, a
carriage riding a gantry swept over the whole rectangle, so a part in the middle of the travel is met."""
import pytest

from aicad import Assembly, Box, Part, build, mm
from aicad.kits import mech
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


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
        yield mech.turns_ok(self, [x, y])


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


def test_the_rectangle_says_each_pair_has_its_own_lines():
    """Fix round 1: each pair on lines spaced under its two parts' combined width across them, over the band where
    their boxes meet: the car (20mm) and the stand (4mm) on 3 lines inside their 24mm band."""
    [c] = [x for x in build(Stood()).checks if x.name.startswith("turns")]
    assert c.status == "pass", c.message
    assert "over the rectangle: each pair on its own lines of gantry's range" in c.message, c.message
    assert "3 lines for 1 pair" in c.message, c.message


class Pen(Part):
    """A 4mm pen beside the gantry, under the carriage's side, carried by it."""

    def build(self):
        self.tip = Box(4 * mm, 4 * mm, 20 * mm).at(-80 * mm, 14 * mm, 12 * mm)


class Pin(Part):
    """A 2mm pin the pen meets only for car positions 5 to 11mm (between the Task 9 serpentine's lines at 0 and 16mm)
    and gantry positions 47 to 53mm."""

    def build(self):
        self.body = Box(2 * mm, 2 * mm, 10 * mm).at(-72 * mm, 64 * mm, 4 * mm)


class Plotter(Assembly):
    pin = True

    def build(self):
        self.gantry = Gantry()
        self.car = Car()
        self.pen = Pen()
        if self.pin:
            self.stop = Pin()

    def checks(self):
        y = mech.Slide(self.gantry, along="+y", range=(0 * mm, 100 * mm), carried=[self.car, self.pen])
        x = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm), carried=[self.pen])
        yield mech.turns_ok(self, [x, y])


def test_a_part_between_the_old_lines_is_met():
    """Fix round 1 (overriding Decision 31's lines at fixed spacing): the pen and the pin get lines inside their own
    6mm band, so the pin in the middle of the travel is met."""
    [c] = [x for x in build(Plotter()).checks if x.name.startswith("turns")]
    assert c.status == "fail" and "pen" in c.message and "stop" in c.message, c.message


def test_a_band_moved_whole_is_reused_moved():
    """Fix round 1: a band whose wraps and clamps all move by one translation is the band already solved, moved:
    the same unit, with that translation as its transform; a clamp moved alone is solved afresh."""
    from aicad.checks import RigidSweep, Shift
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.measure import _Bands, _motion_trsf
    from tests.mech.test_belt_motion import Axis

    built = evaluate(Axis())
    belt = built.part.belt
    decl = RigidSweep(steps=(("as built", ()), ("lifted", ()), ("slid", ())), pairs=(), belts=(belt,))
    bands = _Bands(built, decl)
    up = _motion_trsf(built, Shift((0.0, 0.0, 5.0)))
    u0, t0 = bands.placed("belt", {}, ("step", 0))
    u1, t1 = bands.placed("belt", {n: up for n in ("pulley", "idler", "carriage")}, ("step", 1))
    assert u1 is u0 and t0 is None and t1.TranslationPart().Z() == 5.0
    u2, _ = bands.placed("belt", {"carriage": _motion_trsf(built, Shift((10.0, 0.0, 0.0)))}, ("step", 2))
    assert u2 is not u0


def test_an_also_pair_moving_together_is_refused():
    from aicad.errors import AicadError

    class Together(Table):
        def checks(self):
            y = mech.Slide(self.gantry, along="+y", range=(0 * mm, 100 * mm), carried=[self.car])
            x = mech.Slide(self.car, along="+x", range=(0 * mm, 160 * mm))
            yield mech.turns_ok(self, [x, y], also=[(self.car, self.car)])

    import pytest

    with pytest.raises(AicadError) as exc:
        list(Together().record().checks())
    assert "move together" in exc.value.message, exc.value.message


def test_grid_lines():
    """Three lines in the middles of thirds of the band where the boxes meet (car 20mm, stand 4mm: 24mm wide, so
    under 24mm apart); the range's end where the band is cut by it; a bent belt's two ends; nothing where the boxes
    never meet across."""
    from aicad.kernel.measure import grid_lines

    s = Table().record()
    x = mech.Slide(s.car, along="+x", range=(0 * mm, 160 * mm))
    assert grid_lines(x, (-90.0, -70.0), (-2.0, 2.0), 1, False) == [72.0, 80.0, 88.0]
    assert grid_lines(x, (-90.0, -70.0), (-92.0, -88.0), 1, False) == [0.0, 1.0]  # band (0, 2)
    assert grid_lines(x, (0.0, 300.0), (500.0, 510.0), 0, True) == [0.0, 160.0]
    assert grid_lines(x, (-90.0, -70.0), (200.0, 210.0), 1, False) == []


class BeltBed(Part):
    """A plate under the x belt's pulley, idler and carriage, carried by y."""

    def build(self):
        self.plate = Box(340 * mm, 30 * mm, 4 * mm).at(150 * mm, 0 * mm, -20 * mm)


class RunPost(Part):
    """A 4 x 3mm post on the x belt's top run (x 285, beyond the carriage's travel) once the bed is 35mm along y."""

    def build(self):
        from tests.mech.test_belt_motion import R

        self.body = Box(4 * mm, 3 * mm, 30 * mm).at(285 * mm, (R + 35) * mm, -5 * mm)


class BeltTable(Assembly):
    """G2b final fixes (R-I1): an x belt riding a y bed, rigid with y and bent by x; `order` lists the slides."""

    order = "xy"

    def build(self):
        from aicad.kits.mech import Idler, Pulley
        from tests.mech.test_belt_motion import Carriage

        self.bed = BeltBed()
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carriage = Carriage()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b))
        self.stop = RunPost()

    def checks(self):
        y = mech.Slide(self.bed, along="+y", range=(0 * mm, 70 * mm), carried=[self.pulley, self.idler, self.carriage])
        x = mech.Slide(self.carriage, along="+x", range=(0 * mm, 100 * mm))
        yield mech.turns_ok(self, [x, y] if self.order == "xy" else [y, x])


@pytest.mark.parametrize("order", ["xy", "yx"])
def test_a_belt_rigid_with_one_slide_is_swept_in_either_order(order):
    """G2b final fixes (R-I1): the belt rigid with the first-listed slide was never swept against still parts (a false
    pass for [y, x]); listed either way, its band meets the post on its run."""
    [c] = [x for x in build(type("T", (BeltTable,), {"order": order})()).checks if x.name.startswith("turns")]
    assert c.status == "fail" and "belt" in c.message and "stop" in c.message, c.message
