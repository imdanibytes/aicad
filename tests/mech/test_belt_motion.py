"""A belt in motion (G2b Task 6, spec §2, §9.2): re-solved at every step of a stroke that moves its clamps or wraps,
its band swept against everything but its wraps and clamps; a belt link in a Train drives a Slide."""
import math

import pytest

from aicad import Assembly, Box, Datum, Part, build, deg, mm
from aicad.checks import Shift
from aicad.kernel.belts import solve_belt
from aicad.kernel.evaluate import evaluate
from aicad.kernel.measure import _motion_trsf
from aicad.kits import mech
from aicad.parts import Idler, Pulley

R = 20 * 2 / math.pi / 2
PLANE = 10 * mm


class Carriage(Part):
    """A block above the top run, its clamp frames on the run (x 135 and 165, u toward the next wraps); with `jaw`,
    a clamp body round the run, 6mm thick across it, from x 125 to 175 (what meets a flange at the stroke's end)."""

    process = "fdm"

    def build(self):
        self.block = Box(40 * mm, 20 * mm, 8 * mm).at(150 * mm, R * mm + 12 * mm, PLANE - 4 * mm)
        self.a = Datum.frame(at=(135 * mm, R * mm, PLANE), normal="+z", turn=180 * deg)
        self.b = Datum.frame(at=(165 * mm, R * mm, PLANE), normal="+z")
        self.port("clamp_a", self.a)
        self.port("clamp_b", self.b)


class JawCarriage(Carriage):
    """The carriage with a clamp body round the run, 4mm thick beside it, from x 125 to 175."""

    def build(self):
        super().build()
        self.jaw = Box(50 * mm, 4 * mm, 12 * mm).at(150 * mm, R * mm + 3 * mm, PLANE - 6 * mm)


class Post(Part):
    """A 4 x 3mm post on the top run's line at x 140 (between the clamps as built, 0.5mm under the block)."""

    def build(self):
        self.body = Box(4 * mm, 3 * mm, 30 * mm).at(140 * mm, R * mm, -5 * mm)


class Axis(Assembly):
    jaw = False
    post = False
    lo, hi, at = 0 * mm, 100 * mm, 0 * mm

    def build(self):
        self.pulley = Pulley(20)
        self.idler = Idler(20).at(300 * mm, 0 * mm, 5.75 * mm)
        self.carriage = JawCarriage() if self.jaw else Carriage()
        self.belt = mech.Belt([(self.pulley, "ccw"), (self.idler, "ccw")],
                              ends=(self.carriage.clamp_a, self.carriage.clamp_b))
        if self.post:
            self.stop = Post()

    def slide(self):
        return mech.Slide(self.carriage, along="+x", range=(self.lo, self.hi), at=self.at)

    def checks(self):
        yield mech.turns(self, self.slide())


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
    check = _stroke()
    assert check.status == "pass" and "belt re-solved at every step" in check.message, check.message


def test_a_clamp_hitting_a_flange_at_the_strokes_end():
    """Spec §9.2: turns re-solves the band and catches a clamp hitting a flange at the stroke's end."""
    check = _stroke(jaw=True, lo=-135 * mm, hi=0 * mm)
    assert check.status == "fail" and "carriage" in check.message and "pulley" in check.message, check.message
    assert "carriage at -1" in check.message


def test_the_band_meets_a_post_on_its_run():
    """The post lies between the clamps as built; the span from the motor to clamp_a reaches it 3mm on."""
    check = _stroke(post=True, lo=0 * mm, hi=60 * mm)
    assert check.status == "fail" and "belt" in check.message and "stop" in check.message, check.message
    assert "carriage at 2.9" in check.message or "carriage at 3" in check.message, check.message


def test_a_belt_link_drives_a_slide():
    class Driven(Axis):
        def checks(self):
            train = mech.Train([(self.belt, self.pulley, self.slide())])
            assert train.kind(self.carriage) == "belt"
            assert train.motion(self.carriage, 360 * deg).value == pytest.approx(40.0)  # 20T: 40mm a turn
            yield mech.turns(self, train, over=50 * mm)

    [check] = [c for c in build(Driven()).checks if c.name.startswith("turns")]
    assert check.status == "pass" and "(carriage +50mm)" in check.message, check.message


def test_a_belt_link_names_its_pulley_and_its_slide():
    from aicad.kits.mech import GearError

    class Wrong(Axis):
        def checks(self):
            yield mech.turns(self, mech.Train([(self.belt, self.idler, self.slide())]), over=50 * mm)

    [check] = [c for c in build(Wrong()).checks if c.status == "fail"]
    assert "a belt link's a is one of its Pulleys" in check.message



def test_belt_link_refusals():
    from aicad.kits.mech import GearError
    from aicad.kits.mech.train import pair_relation

    a = Axis().record()
    with pytest.raises(GearError) as exc:
        mech.Train([(a.belt, a.pulley, a.carriage)])
    assert "a belt link drives a Slide" in exc.value.message
    train = mech.Train([(a.belt, a.pulley, a.slide())])
    assert train.belt_pulleys() == (a.pulley,) and train.driver(a.carriage) is None
    with pytest.raises(GearError) as exc:
        train.poses(0 * deg)
    assert "place the carriage yourself" in exc.value.message
    g20 = mech.GearSpec(20, 1 * mm)
    with pytest.raises(GearError) as exc:
        mech.Train([(a.belt, a.pulley, a.slide()), (mech.Mesh(g20, g20), a.carriage, a.idler)])
    assert "a belt's carriage drives nothing" in exc.value.message and "a belt's pulley" in exc.value.message
    kind, factor, period, module = pair_relation(a.belt)  # no a: the belt's loaded pulley
    assert (kind, module) == ("belt", None) and factor == pytest.approx(R) and period == pytest.approx(18.0)
