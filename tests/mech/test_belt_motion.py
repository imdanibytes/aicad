"""A belt in motion (G2b Task 6, spec §2, §9.2): re-solved at every step of a stroke that moves its clamps or wraps,
its band swept against everything but its wraps and clamps; a belt link in a Train drives a Slide."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.checks import Shift
from aicad.kits.mech.kernel.belts import solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import _motion_trsf
from aicad.kits import mech
from aicad.kits.mech import Idler, Pulley
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep

R = 20 * 2 / math.pi / 2
PLANE = 10 * mm


class Carriage(Part):
    """A block above the top run, its clamp frames on the run (x 135 and 165, u toward the next wraps); `side` -1: the
    same below the bottom run (the mirrored layout)."""

    process = "fdm"
    side = 1

    def build(self):
        y = self.side * R * mm
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, y + self.side * 12 * mm, PLANE - 4 * mm)
        self.a = Datum.frame(at=(135 * mm, y, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, y, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class UnderCarriage(Carriage):
    side = -1


class JawCarriage(Carriage):
    """The carriage with a clamp body round the run, 4mm thick beside it, from x 125 to 175 (what meets a flange at
    the stroke's end)."""

    def build(self):
        super().build()
        self.jaw = Box(50 * mm, 4 * mm, 12 * mm).at(150 * mm, R * mm + 3 * mm, PLANE - 6 * mm)


class Post(Part):
    """A 4 x 3mm post on the top run's line at x 140 (between the clamps as built, 0.5mm under the block)."""

    height = 30

    def build(self):
        self.body = Box(4 * mm, 3 * mm, self.height * mm).at(140 * mm, R * mm, -5 * mm)


class LowPost(Post):
    """The post stopped 0.3mm under the band's lower edge (the band 6mm wide about the plane): the band passes over
    it, measured at every step."""

    height = PLANE.value - 3 - 0.3 + 5


class FarPost(Post):
    """The post 50mm off the belt's runs: a pair for the band that never comes near."""

    def build(self):
        self.body = Box(4 * mm, 3 * mm, 30 * mm).at(140 * mm, 50 * mm, -5 * mm)


class Axis(Assembly):
    jaw = False
    post = None
    under = False  # the mirrored layout: the carriage under the bottom run, both wraps cw
    lo, hi, start = 0 * mm, 100 * mm, 0 * mm

    def build(self):
        self.pulley = self.make_pulley()
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carriage = JawCarriage() if self.jaw else UnderCarriage() if self.under else Carriage()
        sense = "cw" if self.under else "ccw"
        self.belt = mech.Belt([(self.pulley, sense), (self.idler, sense)],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b), tensioner=self.tensioner())
        if self.post is not None:
            self.stop = self.post()

    def make_pulley(self):
        return Pulley(20)

    def tensioner(self):
        return None

    def slide(self):
        return mech.Slide(self.carriage, along="+x", range=(self.lo, self.hi), at=self.start)

    def checks(self):
        yield mech.turns_ok(self, self.slide())


def _stroke(**attrs):
    [check] = [c for c in build(type("A", (Axis,), attrs)()).checks if c.name.startswith("turns")]
    return check


def test_the_band_is_re_solved_as_the_carriage_moves():
    built = evaluate(Axis())
    moves = {"carriage": _motion_trsf(built, Shift((100.0, 0.0, 0.0)))}
    solved = solve_belt(built, built.part.belt, moves)
    assert [round(s.length, 6) for s in solved.path.spans] == [235.0, 300.0, 35.0]
    assert solved.length == pytest.approx(610.0)  # an open belt's spans parallel to the slide: its length holds


def test_turns_over_the_carriage_re_solves_the_band_and_passes():
    """The band passes 0.3mm over a low post once clamp_a has passed it: measured, re-solved, at every step."""
    check = _stroke(post=LowPost)
    assert check.status == "pass" and "belt re-solved at every step" in check.message, check.message
    assert "closest a.belt and a.stop, 0.3mm" in check.message, check.message


def test_a_clamp_hitting_a_flange_at_the_strokes_end():
    """Spec §9.2: turns re-solves the band and catches a clamp hitting a flange at the stroke's end."""
    check = _stroke(jaw=True, lo=-130 * mm, hi=0 * mm)  # clamp_a 5mm short of the pulley: the jaw meets its flange
    assert check.status == "fail" and "a.carriage and a.pulley touch" in check.message, check.message
    assert "carriage at -130mm" in check.message


@pytest.mark.parametrize("lo", [-140, -135])
def test_a_clamp_run_into_its_pulley_fails_at_the_step(lo):
    """Fix round 1 I2: the clamp on the pulley's tangent point (-135) or past it (-140): an open belt cannot keep its
    length, a failure at that step, whatever the steps' spacing."""
    check = _stroke(lo=lo * mm, hi=0 * mm, post=FarPost)
    assert check.status == "fail" and f"at carriage at {lo}mm" in check.message, check.message
    assert "a.belt" in check.message and "shorten the stroke" in check.message, check.message


@pytest.mark.parametrize("lo", [-136, -137])
def test_a_clamp_a_millimetre_past_its_tangent_point_fails_too(lo):
    """R1 batch 10 B12: 1-2mm past the tangent point (-135), with no step on it, the belt solved bent round the clamp's
    mouth within the length limit and the stroke passed, where one ending on the tangent point failed."""
    check = _stroke(lo=lo * mm, hi=0 * mm, post=FarPost)
    assert check.status == "fail" and f"at carriage at {lo}mm" in check.message, check.message
    assert f"carriage.clamp_a has run {-135 - lo}mm past the tangent point of its wrap" in check.message, check.message


def test_the_band_meets_a_post_on_its_run():
    """The post lies between the clamps as built; the span from the motor to clamp_a reaches it 3mm on."""
    check = _stroke(post=Post, lo=0 * mm, hi=60 * mm)
    assert check.status == "fail" and "belt" in check.message and "stop" in check.message, check.message
    assert "carriage at 2.9" in check.message or "carriage at 3" in check.message, check.message


def test_a_belt_link_drives_a_slide():
    class Driven(Axis):
        def checks(self):
            train = mech.Train([(self.belt, self.pulley, self.slide())])
            assert train.kind(self.carriage) == "belt"
            # along the slide's +, its pitch radius a radian (20T: 40mm a turn); the direction is measured at build
            assert train.motion(self.carriage, 360 * deg).value == pytest.approx(40.0)
            yield mech.turns_ok(self, train, over=50 * mm)

    [check] = [c for c in build(Driven()).checks if c.name.startswith("turns")]
    assert check.status == "pass" and "(carriage +50mm)" in check.message, check.message


def _driven(over, **attrs):
    class Driven(Axis):
        def checks(self):
            yield mech.turns_ok(self, mech.Train([(self.belt, self.pulley, self.slide())]), over=over)

    [check] = [c for c in build(type("D", (Driven,), attrs)()).checks if c.name.startswith("turns")]
    return check


def test_a_belt_links_direction_is_measured_from_the_layout():
    """Fix round 1 I1: a + turn of the pulley (counterclockwise about its own +z) feeds a ccw-wrapped belt forward,
    drawing clamp_a toward it: -x; the mirrored layout (under the bottom run, wrapped cw) moves it +x."""
    check = _driven(360 * deg, start=100 * mm)
    assert check.status == "pass" and "pulley +360deg (carriage -40mm)" in check.message, check.message
    assert "a + turn of pulley moves carriage -x" in check.message, check.message
    check = _driven(360 * deg, under=True)
    assert check.status == "pass" and "pulley +360deg (carriage +40mm)" in check.message, check.message
    assert "a + turn of pulley moves carriage +x" in check.message, check.message
    check = _driven(50 * mm)  # a length is the carriage's change: the turn that makes it, measured
    assert "pulley -450deg (carriage +50mm)" in check.message, check.message
    check = _driven(360 * deg)  # -40mm from 0: off the slide's range
    assert check.status == "fail" and "carriage at -40" in check.message, check.message


def test_a_belt_link_names_its_pulley_and_its_slide():
    class Wrong(Axis):
        def checks(self):
            yield mech.turns_ok(self, mech.Train([(self.belt, self.idler, self.slide())]), over=50 * mm)

    [check] = [c for c in build(Wrong()).checks if c.status == "fail"]
    assert "a belt link's a is one of its Pulleys" in check.message


def test_belt_link_refusals():
    from aicad.kits.mech import GearError
    from aicad.kits.mech.belt import BeltError
    from aicad.kits.mech.train import pair_relation

    a = Axis().record()
    with pytest.raises(GearError) as exc:
        mech.Train([(a.belt, a.pulley, a.carriage)])
    assert "a belt link drives a Slide" in exc.value.message
    with pytest.raises(GearError) as exc:
        mech.Train([(a.belt, a.pulley, mech.Slide(a.idler, along="+x", range=(0 * mm, 10 * mm)))])
    assert "holds the belt's clamps (carriage)" in exc.value.message
    train = mech.Train([(a.belt, a.pulley, a.slide())])
    assert train.belt_pulleys() == (a.pulley,) and train.driver(a.carriage) is None
    poses = train.poses(0 * deg)  # the members it can place: the pulley; the carriage is placed by its slide
    assert poses[a.pulley].turn.value == 0
    with pytest.raises(GearError) as exc:
        _ = poses[a.carriage]
    assert "place the carriage yourself" in exc.value.message
    with pytest.raises(GearError) as exc:
        train.input_at(a.carriage, 10 * mm)
    assert "input_for" in exc.value.message
    g20 = mech.GearSpec(20, 1 * mm)
    with pytest.raises(GearError) as exc:
        mech.Train([(a.belt, a.pulley, a.slide()), (mech.Mesh(g20, g20), a.carriage, a.idler)])
    assert "a belt's carriage drives nothing" in exc.value.message and "a belt's pulley" in exc.value.message
    kind, factor, period, module = pair_relation(a.belt)  # no a: the belt's loaded pulley
    assert (kind, module) == ("belt", None) and factor == pytest.approx(R) and period == pytest.approx(18.0)

    class Loop(Assembly):
        def build(self):
            self.pulley = Pulley(20)
            self.idler = Idler(20).at(100 * mm, 0 * mm, 5.75 * mm)
            self.carriage = Carriage()
            self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")], closed=True)

    loop = Loop().record()
    with pytest.raises(GearError) as exc:
        mech.Train([(loop.belt, loop.pulley, mech.Slide(loop.carriage, along="+x", range=(0 * mm, 10 * mm)))])
    assert "a closed belt" in exc.value.message

    class Idlers(Assembly):
        def build(self):
            self.a, self.b = Idler(20), Idler(20).at(100 * mm, 0 * mm, 0 * mm)
            self.belt = mech.Belt([(self.a, "ccw"), (self.b, "ccw")], closed=True)

    with pytest.raises(BeltError) as exc:
        pair_relation(Idlers().record().belt)
    assert exc.value.code == "bad-belt" and "no Pulley" in exc.value.message


def test_a_belts_clamps_and_wraps_are_used_ports():
    """Fix round 1: the ports a Belt reads (its ends, its wraps' belt ports) are used: no unused-port info."""
    unused = [d.path for d in build(Axis()).diagnostics if d.code == "unused-port"]
    assert not any("clamp" in p for p in unused), unused


class Tensioned(Axis):
    """The idler on a slide (a tensioner: its stroke changes the belt's length by design), `declared` as the belt's
    `tensioner=` or not; `idler_lo` its range's low end."""

    declared = True
    idler_lo = -3 * mm

    def tensioner(self):
        return self.idler_slide() if self.declared else None

    def idler_slide(self):
        return mech.Slide(self.idler, along="+x", range=(self.idler_lo, 3 * mm), at=0 * mm)

    def checks(self):
        yield mech.turns_ok(self, self.idler_slide())


@pytest.mark.parametrize("declared", [True, False])
def test_a_tensioner_stroke_changes_the_belts_length_and_passes(declared):
    """Fix round 2 R1: a wrap that moves changes the belt's length by design: no length failure."""
    [check] = [c for c in build(type("T", (Tensioned,), {"declared": declared})()).checks
               if c.name.startswith("turns")]
    assert check.status == "pass" and "belt re-solved at every step" in check.message, check.message


def test_a_wrap_driven_past_a_routable_layout_fails_at_the_step():
    """Fix round 2 R1: the idler run back past the carriage's clamp_b: the belt cannot be routed there, named for
    the moving wrap."""
    [check] = [c for c in build(type("T", (Tensioned,), {"idler_lo": -200 * mm})()).checks
               if c.name.startswith("turns")]
    assert check.status == "fail" and "the belt cannot be routed" in check.message, check.message
    assert "at idler at -" in check.message and "moves idler" in check.message, check.message


class Nested(Assembly):
    """The brief's belt axis (and a low post) inside a sub-assembly placed 50mm along x and 20 along y and turned
    90deg about z: its slide's +x is the world's +y, the carriage still drawn toward the pulley by a + turn."""

    def build(self):
        self.axis = Driven90().at(50 * mm, 20 * mm, 0 * mm, turn=90 * deg)


class Driven90(Axis):
    start = 100 * mm
    post = LowPost  # the band 0.3mm over it: the re-solved band and the placed post in one frame

    def checks(self):
        yield mech.turns_ok(self, mech.Train([(self.belt, self.pulley, self.slide())]), over=360 * deg)


def test_a_belt_axis_in_a_placed_sub_assembly_measures_its_direction_in_its_own_frame():
    """Fix round 2: the measured direction and the stroke follow the port frames when the axis is placed and
    turned: the same -40mm along its slide, named -x in its own axes."""
    checks = [c for c in build(Nested()).checks if c.name.startswith("turns")]
    assert len(checks) == 1, checks
    [check] = checks
    assert check.status == "pass" and "pulley +360deg (carriage -40mm)" in check.message, check.message
    assert "a + turn of pulley moves carriage -x" in check.message, check.message
    assert "closest nested.axis.belt and nested.axis.stop, 0.3mm" in check.message, check.message


def test_the_note_names_a_flipped_pulley():
    """Fix round 2: a pulley laid upside down (its +z against the belt's normal) decides the sign: named."""
    class Flipped(Driven90):
        start = 0 * mm  # a + turn moves this carriage +x: from the range's low end

        def make_pulley(self):
            return Pulley(20).at(0 * mm, 0 * mm, 20 * mm, axis="-z")  # the reviewer's: its belt port on the plane

    [check] = [c for c in build(Flipped()).checks if c.name.startswith("turns")]
    assert check.status == "pass" and "(carriage +40mm)" in check.message, check.message
    assert "moves carriage +x" in check.message and "its +z against the belt's normal" in check.message, check.message
