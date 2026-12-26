"""E5 review fixes (engine spec §2.5): followers solved finely enough for the statics' step, every drives_ok argument
honoured or refused on each path, a supply read on the coordinate drive (a DC motor's no-load speed scaled by it, a
stepper with no curve there named so), the spring fix solved jointly over every coordinate (slack poses left out), and
a coordinate with no gravity moment but a residual is not passed silently."""
import math
import shutil
from pathlib import Path

import pytest

from aicad import Assembly, Box, Datum, build, build_file, deg, mm, s
from aicad.core.units import N, V, rpm
from aicad.kernel.mass import MassReader
from aicad.kits import mech
from aicad.kits.mech.kernel.virtual_work import Statics
from aicad.core.surroundings import STANDARD_GRAVITY as G
from aicad.kits.mech.statics import Generalised, balance_fix
from aicad.kits.mech import DcMotor, Nema
from aicad.profile import Profile
from aicad.kits.structure.holds import Load

from tests.mech.e5_rigs import Bar, Peg, Pendulum
from tests.mech.test_statics import Driven

REPO = Path(__file__).resolve().parents[2]
IGNORE = shutil.ignore_patterns("out", ".aicad", "__pycache__", "exports", "renders", "fab")


# --- 1. a follower solved finely enough for the step ----------------------------------------------------------------

def test_a_followers_lift_is_read_smoothly_and_matches_the_horns_corner(tmp_path):
    """The plotter's pen lift: the horn's far top corner (12mm out, 2.1mm up: `Axis.raised`) lifts the sleeve and
    pen, so their generalised force is -m g (12 cos a - 2.1 sin a)/1000 N·m where that corner bears (20deg on; under
    it the horn's arm bears a little nearer the axis, so the force there is up to 12% over the corner's). Read at
    neighbouring poses, it changes smoothly: the follower's bisection is fine enough for the step (the review read
    it flip between -3.6e-3 and -4e-6 N·m at 10 and 10.5deg)."""
    root = Path(shutil.copytree(REPO / "examples" / "plotter_axis", tmp_path / "plotter_axis", ignore=IGNORE))
    r = build_file("parts/axis.py", root=root, checks=False)
    p = r.built.part
    swing = mech.Swing(p.horn, about=p.servo.shaft, range=(0 * deg, 30 * deg), at=p.lift, rides=[p.servo])
    pen = mech.Follower(p.sleeve, along="+z", rides_on=swing, carried=[p.pen], stop=-p.raised())
    st = Statics(r.built, [swing, pen], label="t", source=None, profile=Profile(), followers=[pen])
    bare = Statics(r.built, [swing], label="t", source=None, profile=Profile())
    grams = MassReader(r.built, Profile()).centre([p.sleeve, p.pen])[0]

    def corner(q):
        a = math.radians(q)
        return -grams / 1000 * G * (12 * math.cos(a) - 2.1 * math.sin(a)) / 1000 + bare.at((q,)).gravity[0]

    for q in (20.0, 25.0):
        assert st.at((q,)).gravity[0] == pytest.approx(corner(q), rel=0.01), q
    got = [st.at((q,)).gravity[0] for q in (9.0, 9.5, 10.0, 10.5, 11.0, 11.5, 12.0)]
    for q, x in zip((9.0, 9.5, 10.0, 10.5, 11.0, 11.5, 12.0), got):
        assert x == pytest.approx(corner(q), rel=0.12), q
    assert max(abs(b - a) for a, b in zip(got, got[1:])) < 0.01 * abs(got[0]), got


# --- 2. every drives_ok argument honoured or refused -----------------------------------------------------------------

def _drive(call, motor=None):
    class X(Driven):
        def build(self):
            Pendulum.build(self)
            self.motor = (motor() if motor else DcMotor("42BLF01")).at(0 * mm, -150 * mm, 0 * mm)

        def checks(self):
            yield call(self)

    [check] = build(X()).checks
    return check


def test_friction_and_force_load_a_linear_coordinate_drive():
    base = _drive(lambda r: mech.drives_ok(r.motor, r.lift, speed=10 * mm / s, accel=100 * mm / s ** 2, lead=8 * mm))
    loaded = _drive(lambda r: mech.drives_ok(r.motor, r.lift, speed=10 * mm / s, accel=100 * mm / s ** 2,
                                             lead=8 * mm, friction=500 * N, force=1000 * N))
    assert base.passed, base.message
    assert not loaded.passed and "friction 500N" in loaded.message and "force 1e+03N" in loaded.message, \
        loaded.message


@pytest.mark.parametrize("kw, words", [
    (dict(counter=5 * N), "counter="),
    (dict(closed_loop=True), "closed_loop="),
    (dict(friction=5 * N), "friction= is a linear"),
])
def test_what_a_rotary_coordinate_drive_cannot_read_is_refused(kw, words):
    check = _drive(lambda r: mech.drives_ok(r.motor, r.swing, speed=10 * rpm, accel=1 * s, ratio=50, **kw))
    assert not check.passed and words in check.message, check.message


def test_via_is_refused_on_a_coordinate_drive():
    check = _drive(lambda r: mech.drives_ok(r.motor, r.lift, speed=10 * mm / s, accel=100 * mm / s ** 2,
                                            lead=8 * mm, via=r.bar))
    assert not check.passed and "via=" in check.message, check.message


@pytest.mark.parametrize("kw", [dict(ratio=2), dict(drag=mech.FanLaw(0.01 * N * mm * 1000, at=100 * rpm)),
                                dict(loads=[1]), dict(steps=4), dict(others=[1])])
def test_the_stepper_slide_drive_refuses_the_coordinate_drives_arguments(kw):
    check = _drive(lambda r: mech.drives_ok(r.motor, r.lift, speed=10 * mm / s, accel=100 * mm / s ** 2, **kw),
                   motor=lambda: Nema(17, 40 * mm))
    assert not check.passed and "on a coordinate" in check.message, check.message


# --- 3, 4. the supply --------------------------------------------------------------------------------------------------

def test_a_stepper_on_a_swing_takes_a_supply_in_volts():
    check = _drive(lambda r: mech.drives_ok(r.motor, r.swing, speed=10 * rpm, accel=1 * s, ratio=5, supply=48 * V),
                   motor=lambda: Nema(17, 40 * mm))
    assert check.passed, check.message


def test_a_stepper_with_no_curve_at_its_supply_says_so():
    check = _drive(lambda r: mech.drives_ok(r.motor, r.swing, speed=10 * rpm, accel=1 * s, ratio=5, supply=12),
                   motor=lambda: Nema(17, 40 * mm))
    assert not check.passed and "no pull-out curve" in check.message and "12V" in check.message, check.message
    assert "past what it turns at" not in check.message


def test_a_dc_motors_no_load_speed_scales_with_its_supply():
    def at(volts):
        return _drive(lambda r: mech.drives_ok(r.motor, r.swing, speed=4000 / 50 * rpm, accel=1 * s, ratio=50,
                                               supply=volts))
    assert at(24 * V).passed
    slow = at(12)
    assert not slow.passed and "3274rpm" in slow.message, slow.message


# --- 5, 6. the spring fix, joint and taut -----------------------------------------------------------------------------

def _row(gravity, members, arms, taut=(True, True)):
    springs = tuple((("s", 10.0, arm, 100.0, t),) for arm, t in zip(arms, taut))
    return Generalised((0.0, 0.0), "", tuple(gravity), tuple(members), (0.0, 0.0), (1.0, 1.0), springs)


def test_the_spring_fix_is_one_change_for_every_coordinate_it_acts_on():
    # coordinate 0 wants the spring 1N stronger, coordinate 1 1N weaker: one change cannot do both
    rows = [_row((1.0, -1.0), (0.0, 0.0), (-1.0, -1.0)), _row((2.0, -2.0), (0.0, 0.0), (-2.0, -2.0))]
    fixes, lefts = balance_fix(rows, (2.0, 2.0))
    assert len(fixes) == 1 and fixes[0][1] == pytest.approx(0.0, abs=1e-9)
    assert lefts == pytest.approx((1.0, 1.0))


def test_the_spring_fix_leaves_out_poses_where_a_spring_is_slack():
    rows = [_row((1.0, 0.0), (0.0, 0.0), (-1.0, 0.0)), _row((5.0, 0.0), (0.0, 0.0), (0.0, 0.0), taut=(False, False))]
    fixes, lefts = balance_fix(rows, (5.0, 1.0))
    assert fixes[0][1] == pytest.approx(1.0)  # from the taut pose alone
    assert lefts[0] == pytest.approx(1.0)  # the slack pose's residual is still read


# --- 7. no gravity moment, but a residual ----------------------------------------------------------------------------

class LevelBar(Bar):
    def build(self):
        self.bar = Box(90 * mm, 10 * mm, 10 * mm).at(45 * mm, 0 * mm, -5 * mm)
        self.pivot_at = Datum.frame(normal="+z")
        self.port("pivot", self.pivot_at)


class Level(Assembly):
    """The bar swinging about a vertical axis (no gravity moment), a sideways hand on its tail peg."""

    def build(self):
        self.bar = LevelBar()
        self.tail = Peg().at(80 * mm, 0 * mm, 0 * mm, axis="+y")
        self.swing = mech.Swing(self.bar, about=self.bar.pivot, range=(-30 * deg, 60 * deg), at=0 * deg,
                                carried=[self.tail])

    def checks(self):
        yield mech.balance_ok(self, self.swing, loads=[Load(self.tail.hook, (0 * N, 5 * N, 0 * N))])


def test_a_level_swing_with_a_residual_is_not_passed_as_nothing_to_balance():
    [check] = build(Level()).checks
    assert not check.passed and "no gravity moment" in check.message, check.message
