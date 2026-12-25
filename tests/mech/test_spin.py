"""`mech.Spin` (engine spec §2.3, E3): a part that turns without end, proved by its revolved envelope.

A small impeller (a disc, a hub and six straight blades) in a cylindrical cup: clear of the envelope it the whole turn
passes at once; a tongue reaching in past the blade tips falls back to one period's sweep and fails, naming an angle;
a 6-fold wheel's period is 60deg; a wheel on a stepper's D-shaft turns with the shaft, not through it."""
import time
from collections import Counter

import pytest

from aicad import Assembly, Box, Cylinder, Datum, Extrude, Part, Pose, Sketch, build, deg, mm
from aicad.core.graph import ModelError
from aicad.kits import mech
from aicad.kits.mech import Nema
from tests.helpers import counted

BLADES = 6


def _blade_points(r0: float, r1: float, t: float) -> list:
    """A straight radial blade along +x from r0 to r1, t thick, as a polygon (mm)."""
    return [(r0 * mm, -t / 2 * mm), (r1 * mm, -t / 2 * mm), (r1 * mm, t / 2 * mm), (r0 * mm, t / 2 * mm)]


class Wheel(Part):
    """A 60mm disc (z 0 to 3), a Ø16 hub (to z 10) and `blades` straight blades from r 9 to 28 (z 3 to 11)."""

    blades = BLADES
    pad = False

    def build(self):
        self.disc = Cylinder(30 * mm, 3 * mm)
        self.hub = Cylinder(8 * mm, 10 * mm)
        self.vanes = Extrude(Sketch.polygon(points=_blade_points(9, 28, 2)).on(self.disc.top).at_each(
            [Pose(0 * mm, 0 * mm, turn=i * 360 / self.blades * deg) for i in range(self.blades)]), 8 * mm)
        if self.pad:  # a lug on one side only: the wheel then repeats only every full turn
            self.lug = Box(4 * mm, 4 * mm, 4 * mm).at(0 * mm, 11 * mm, 3 * mm)


class Cup(Part):
    """A cup round the wheel: its floor's top at z -1.5, its wall's inside at r 33, open above; `tongue` a block
    reaching in from the wall at 30deg (between two blades) to r `tongue`, above the disc."""

    tongue = None

    def build(self):
        self.shell = Cylinder(36 * mm, 18 * mm).at(0 * mm, 0 * mm, -3 * mm)
        self.pocket = Extrude(Sketch.circle(33 * mm).on(self.shell.top), 16.5 * mm, cut=True)  # its floor at -1.5
        if self.tongue is not None:
            self.lip_level = Datum.frame(at=(0 * mm, 0 * mm, 4 * mm), turn=30 * deg)
            self.lip = Extrude(Sketch.polygon(points=_blade_points(self.tongue, 34, 3)).on(self.lip_level), 6 * mm)
        self.axis_frame = Datum.frame(normal="+z")
        self.port("axis", self.axis_frame)


class Sleeve(Part):
    """A thin tube, r 8.3 to 8.7, 10mm long: hung between the hub (r 8) and the blades' roots (r 9)."""

    def build(self):
        self.tube = Cylinder(8.7 * mm, 10 * mm)
        self.bore = Extrude(Sketch.circle(8.3 * mm).on(self.tube.top), 10 * mm, cut=True)


class Fan(Assembly):
    tongue = None
    symmetry = BLADES
    pad = False
    sleeve = False

    def build(self):
        self.cup = type("C", (Cup,), {"tongue": self.tongue})()
        self.wheel = type("W", (Wheel,), {"pad": self.pad})()
        if self.sleeve:  # from above down to z 4, between the hub and the blades
            self.sleeve = Sleeve().at(0 * mm, 0 * mm, 4 * mm)

    def spin(self):
        return mech.Spin(self.wheel, about=self.cup.axis, symmetry=self.symmetry)

    def checks(self):
        yield mech.turns_ok(self, self.spin())


def _turns(**attrs):
    t0 = time.process_time()
    result = build(type("F", (Fan,), attrs)())
    [c] = [c for c in result.checks if c.name.startswith("turns")]
    return c, time.process_time() - t0


def test_a_wheel_clear_of_its_cup_passes_by_its_envelope():
    c, took = _turns()
    assert c.status == "pass", c.message
    assert "envelope" in c.message and "every angle" in c.message, c.message
    assert "cup" in c.message, c.message
    # the closest: the floor 1.5mm under the disc's back (the wall is 3mm off the disc's rim)
    assert c.measured is not None and 1.4 < c.measured.value <= 1.5 + 1e-6, c.measured
    assert took < 60, took


def test_a_tongue_inside_the_blade_tips_fails_naming_an_angle():
    """The tongue reaches in to r 25 at 30deg, the blades out to r 28: the envelope cannot prove it, one period's
    sweep (60deg) finds the blade at 0deg striking it before 30deg."""
    c, _ = _turns(tongue=25.0)
    assert c.status == "fail", c.message
    assert "wheel" in c.message and "cup" in c.message and "touch" in c.message, c.message
    assert "swept" in c.message and "60deg" in c.message, c.message
    import re

    angle = float(re.search(r"wheel at ([0-9.]+)deg", c.message).group(1))
    assert 15 < angle < 30, c.message


def test_a_tongue_clear_of_the_tips_but_inside_the_envelope_is_swept_and_passes():
    """A tongue between the blade tips (r 28) and the disc's rim (r 30), above the disc: the envelope (r 30 only
    over the disc; the blades' r 28 above it) proves it clear too. Reaching to r 28.5 it stays 0.5mm off the tips."""
    c, _ = _turns(tongue=28.5)
    assert c.status == "pass", c.message
    assert c.measured is not None and 0.4 < c.measured.value <= 0.5 + 1e-6, c.measured


def test_a_part_inside_the_envelope_but_clear_of_the_rotor_is_swept_and_passes():
    """A sleeve hung between the hub (r 8) and the blades' roots (r 9): every band there holds both, so the envelope
    fills the gap and cannot prove it; one period's sweep does (0.3mm off the hub). The cup is still proved by the
    envelope."""
    c, _ = _turns(sleeve=True)
    assert c.status == "pass", c.message
    assert "1 of 2 pairs by its revolved envelope" in c.message and "swept over one period, 60deg" in c.message, \
        c.message
    assert c.measured is not None and abs(c.measured.value - 0.3) < 1e-3, c.message


def test_the_period_of_a_symmetric_wheel():
    fan = Fan().record()
    spin = fan.spin()
    [c] = spin.kinematics().coordinates()
    assert (c.lo, c.hi, c.at, c.unit, c.period) == (0.0, 60.0, 0.0, "deg", 60.0)
    one = mech.Spin(fan.wheel, about=fan.cup.axis)
    assert one.kinematics().coordinates()[0].period == 360.0
    assert spin.to(15 * deg).label == "wheel at 15deg"


def test_a_wheel_that_does_not_repeat_is_swept_over_the_whole_turn():
    """symmetry=6 on a wheel with a lug on one side: its vertices do not repeat every 60deg, so a fallback sweeps the
    whole turn and says why."""
    c, _ = _turns(tongue=25.0, pad=True)
    assert c.status == "fail", c.message
    assert "360deg" in c.message and "does not repeat" in c.message, c.message


@pytest.mark.parametrize("kw, words", [
    ({"symmetry": 0}, "symmetry"),
    ({"symmetry": 2.5}, "symmetry"),
])
def test_spin_refusals(kw, words):
    fan = Fan().record()
    with pytest.raises(mech.GearError) as exc:
        mech.Spin(fan.wheel, about=fan.cup.axis, **kw)
    assert words in exc.value.message, exc.value.message


@pytest.mark.parametrize("kw, words", [({"over": 10 * deg}, "over"), ({"steps": 3}, "steps"),
                                       ({"also": []}, "also")])
def test_turns_of_a_spin_refuses_what_it_does_not_take(kw, words):
    fan = Fan().record()
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(fan, fan.spin(), **kw)
    assert words in str(exc.value), exc.value


def test_a_spin_in_a_list_is_refused():
    fan = Fan().record()
    swing = mech.Swing(fan.wheel, about=fan.cup.axis, range=(0 * deg, 10 * deg))
    with pytest.raises(ModelError) as exc:
        mech.turns_ok(fan, [fan.spin(), swing])
    assert "Spin" in str(exc.value) and "alone" in str(exc.value), exc.value


# --- a hub on a stepper's D-shaft ------------------------------------------------------------------------------------


class Hub(Part):
    """A Ø16 x 10 hub with a D-bore that fits a NEMA 17's 5mm shaft (flat 4.5 across, facing +y): 5.1 across its
    round, 4.6 to its flat."""

    def build(self):
        self.body = Cylinder(8 * mm, 10 * mm)
        self.bore = Extrude(Sketch.d_shape(5.1 * mm, 4.6 * mm).on(self.body.bottom), 10 * mm, cut=True)


class Spinner(Assembly):
    """A NEMA 17 face up, the hub on its shaft's flat (z 12 to 22: the shaft's flat runs z 11 to 26)."""

    def build(self):
        self.motor = Nema(17)
        self.hub = Hub().at(0 * mm, 0 * mm, 12 * mm)

    def checks(self):
        yield mech.turns_ok(self, mech.Spin(self.hub, about=self.motor.shaft))


def test_a_hub_on_a_motor_shaft_turns_with_it():
    """The shaft turns with the hub (the motor's turning volume), so its D-flat never sweeps through the bore."""
    [c] = build(Spinner()).checks
    assert c.status == "pass", c.message
    assert "shaft" in c.message, c.message


def test_a_swing_of_the_same_hub_sweeps_its_bore_through_the_shaft():
    """The probe's stuck point: as a Swing the shaft is the motor's still body and the bore's flat cuts into it."""

    class Swung(Spinner):
        def checks(self):
            yield mech.turns_ok(self, mech.Swing(self.hub, about=self.motor.shaft, range=(0 * deg, 20 * deg)))

    [c] = build(Swung()).checks
    assert c.status == "fail" and "motor" in c.message, c.message


# --- review fixes: symmetry by volume, faces that will not mesh, bisection near contact --------------------------------


class ArchedWheel(Wheel):
    """The 6-blade wheel with an arched cap on its blade at 180deg only: the cap's corners sit on the blade's top edge,
    so no new vertex lies off the wheel turned 60deg, yet the wheel does not repeat."""

    def build(self):
        super().build()
        self.cap_plane = Datum.frame(at=(0 * mm, -1 * mm, 0 * mm), normal="+y")
        self.cap = Extrude(Sketch.path((-9 * mm, 11 * mm)).line_to((-28 * mm, 11 * mm))
                           .arc_to((-9 * mm, 11 * mm), through=(-18.5 * mm, 15 * mm)).close().on(self.cap_plane), 2 * mm)


class Lid(Part):
    """A tongue hanging down over the blades at 180deg: x -22 to -15, y -1.5 to 1.5, z 12.5 to 20 (under the cap's arch,
    above the plain blades' tops at z 11)."""

    def build(self):
        self.t = Box(7 * mm, 3 * mm, 7.5 * mm).at(-18.5 * mm, 0 * mm, 12.5 * mm)


class CappedFan(Assembly):
    symmetry = BLADES

    def build(self):
        self.cup = Cup()
        self.wheel = ArchedWheel()
        self.lid = Lid()

    def checks(self):
        yield mech.turns_ok(self, mech.Spin(self.wheel, about=self.cup.axis, symmetry=self.symmetry))


@pytest.mark.parametrize("symmetry", [BLADES, 1])
def test_a_feature_on_one_blade_without_new_vertices_breaks_the_symmetry(symmetry):
    """The reviewer's case: one period's sweep of the plain blades misses the cap; the symmetry test, by the volume
    the wheel turned 60deg holds past itself, sends it to the whole turn, which finds the cap at about 171deg."""
    [c] = [c for c in build(type("G", (CappedFan,), {"symmetry": symmetry})()).checks if c.name.startswith("turns")]
    assert c.status == "fail", c.message
    assert "360deg" in c.message and "lid" in c.message, c.message
    if symmetry == BLADES:
        assert "does not repeat" in c.message, c.message
    import re

    angle = float(re.search(r"wheel at ([0-9.]+)deg", c.message).group(1))
    assert 150 < angle < 210, c.message


def test_a_face_that_will_not_mesh_sends_its_pair_to_the_sweep(monkeypatch):
    """A mesh missing a face proves nothing by the envelope: the pair is swept, and the reply says why."""
    from aicad.kits.mech.kernel import spin_measured

    real = spin_measured.meshed
    monkeypatch.setattr(spin_measured, "meshed", lambda shape: (*real(shape)[:2], False))
    c, _ = _turns()
    assert c.status == "pass", c.message
    assert "0 of 1 pairs by its revolved envelope" in c.message and "would not mesh" in c.message, c.message
    assert c.measured is not None and 1.4 < c.measured.value <= 1.5 + 1e-6, c.measured


class Crowded(Fan):
    """The fan with thirty posts in a row beside it, the farthest named first."""

    def build(self):
        super().build()
        for i in range(30):
            setattr(self, f"post{i}", Sleeve().at((640 - 20 * i) * mm, 0 * mm, 0 * mm))


def test_only_the_still_units_that_may_be_the_closest_are_meshed(monkeypatch):
    """#338: the nearest by its box is read first, and a unit whose box is farther than it is clear unread."""
    from aicad.kits.mech.kernel import spin_measured

    steps = Counter()
    counted(monkeypatch, steps, spin_measured, "meshed")
    [c] = [c for c in build(Crowded()).checks if c.name.startswith("turns")]
    assert c.status == "pass" and "31 of 31 pairs" in c.message and "cup" in c.message, c.message
    assert 1.4 < c.measured.value <= 1.5 + 1e-6, c.measured
    assert steps["meshed"] <= 2, steps  # the wheel's own envelope, and the cup


class _Dip:
    """A stand-in rotor whose distance to its still unit is |angle - at| of rim travel (reach 30mm) less `dip`: below
    0 only over 2 * dip of rim travel, round `at` deg."""

    def __init__(self, at: float, dip: float):
        self.at, self.dip = at, dip

    def distance(self, other, mine=None):
        import math

        angle = math.degrees(mine.GetRotation().GetRotationAngle())
        return abs(math.radians(angle - self.at)) * 30.0 - self.dip, []


def test_a_contact_shorter_than_the_floor_step_is_found_by_bisection():
    """Near contact the steps stop at 0.1mm of rim travel; a dip below clear only 0.02mm long between two such steps
    is still found: each step's ends bound the distance between them, and a step they cannot prove is bisected."""
    from aicad.kits.mech.kernel.spin_measured import SpinAxis, _swept

    axis = SpinAxis.of((0.0, 0.0, 0.0), (0.0, 0.0, 1.0))
    theta, d, _, failed, _ = _swept(_Dip(37.0, 0.01), object(), axis, 60.0, 30.0, 0.0)
    assert failed and d <= 0.0 and abs(theta - 37.0) < 0.05, (theta, d)
    # clear by a hair (0.0002mm): proved by the bisection, its closest sample found
    theta, d, _, failed, _ = _swept(_Dip(37.0, -0.0002), object(), axis, 60.0, 30.0, 0.0)
    assert not failed and 0.0 < d < 0.001 and abs(theta - 37.0) < 0.01, (theta, d)
