"""A rotating link and a part riding on it (G2b Task 9, spec §4, §9.2): mech.Swing turns a horn about the servo's
shaft; mech.Follower rises on it and falls back; turns over the swing reports the travel and catches a collision;
lifts reads the follower's mass and the horn's arm."""
import pytest

from aicad import Assembly, Box, Part, build, deg, mm, reach
from aicad.checks import Moved, Rotate
from aicad.kits import mech
from aicad.kits.mech import Servo, ServoHorn
from tests.helpers import swept_in_full

build = swept_in_full(build)  # check levels: these tests mean the certified sweep


class Collar(Part):
    """A 5 x 4 x 4mm block over the horn's tip (y 8 to 12), resting 0.9mm above the arm at 0deg."""

    def build(self):
        self.block = Box(5 * mm, 4 * mm, 4 * mm).at(33.5 * mm, 10 * mm, 3 * mm)


class Lid(Part):
    def build(self):
        self.block = Box(10 * mm, 10 * mm, 2 * mm).at(33.5 * mm, 10 * mm, 10 * mm)


class PenLift(Assembly):
    """An SG90 lying along +x, its single horn on its shaft (the arm along +y at 0deg), a collar above the arm."""

    lid = False
    hi = 30 * deg

    def build(self):
        self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
        self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x")
        self.collar = Collar()
        if self.lid:
            self.cap = Lid()

    def lift(self):
        # the horn sits on the servo's spline by design: the servo rides
        return mech.Swing(self.horn, about=self.servo.shaft, range=(0 * deg, self.hi), rides=[self.servo])

    def checks(self):
        swing = self.lift()
        pen = mech.Follower(self.collar, along="+z", rides_on=swing)
        yield mech.turns_ok(self, [swing, pen])
        yield mech.lifts_ok(self.servo, pen)


def _checks(**attrs):
    result = build(type("P", (PenLift,), attrs)())
    return {c.name.split("(")[0]: c for c in result.checks}, result


def test_a_swing_and_follower_report_the_lift():
    """Spec §9.2: a Swing plus Follower pen lift reports its travel: the arm's tip corner reaches z 7.82 at 30deg."""
    checks, _ = _checks()
    c = checks["turns"]
    assert c.status == "pass", c.message
    assert "collar travels 4.8" in c.message and "horn at 0deg: 0mm" in c.message, c.message
    lifts = checks["lifts"]
    assert lifts.status == "pass" and "on a 12mm arm" in lifts.message, lifts.message


def test_the_follower_meets_a_lid_as_it_rises():
    checks, _ = _checks(lid=True)
    c = checks["turns"]
    assert c.status == "fail" and "collar" in c.message and "cap" in c.message, c.message


def test_the_pen_lift_reaches_the_servo_by_its_tabs_port():
    """The G2b plan's recipe, `reach(self.servo.tabs)`, on the servo laid along +x: reached as its tab_holes."""

    class Reached(PenLift):
        def checks(self):
            yield reach(self.servo.tabs)

    [c] = build(Reached()).checks
    assert c.name == "reach(servo.tab_holes)" and c.status == "pass" and "2 screws reachable" in c.message, c.message


def test_swing_to_is_a_moved_rotation():
    lift = PenLift().record().lift()
    moved = lift.to(20 * deg)
    assert isinstance(moved, Moved) and moved.label == "horn at 20deg"
    assert moved.moves[0][1] == Rotate(lift.about, 20.0)


@pytest.mark.parametrize("make, words", [
    (lambda s: mech.Swing(s.horn, about=s.servo.base, range=(0 * deg, 30 * deg)), "a frame or datum port"),
    (lambda s: mech.Swing(s.horn, about=s.servo.shaft, range=(30 * deg, 0 * deg)), "low < high"),
    (lambda s: mech.Follower(s.collar, along="up", rides_on=s.horn), "along is '+x'"),
])
def test_refusals(make, words):
    from aicad.kits.mech import GearError

    s = PenLift().record()
    with pytest.raises(GearError) as exc:
        make(s)
    assert words in exc.value.message, exc.value.message


class Link(Part):
    """A 40mm link along +x, its elbow axis a frame at its far end (a Datum feature) and that frame's port."""

    def build(self):
        from aicad import Datum

        self.bar = Box(40 * mm, 6 * mm, 4 * mm).at(20 * mm, 0 * mm, 0 * mm)
        self.elbow_axis = Datum.frame(at=(40 * mm, 0 * mm, 2 * mm), normal="+z")
        self.port("elbow", self.elbow_axis)
        self.tip_axis = Datum.frame(at=(0 * mm, 0 * mm, 2 * mm), normal="+z")  # no port of its own


class Arm(Assembly):
    def build(self):
        self.link1 = Link()
        self.link2 = Link().at(40 * mm, 0 * mm, 4 * mm)


@pytest.mark.parametrize("feature, words", [
    ("elbow_axis", "got the Datum feature link1.elbow_axis: pass its port link1.elbow"),
    ("tip_axis", "got the Datum feature link1.tip_axis: declare a port on it, self.port(\"tip\", self.tip_axis) "
                 "in Link, and pass link1.tip"),
])
def test_a_swing_about_a_datum_feature_names_its_port(feature, words):
    """The SCARA probe: `Swing about is a frame or datum port on its axis ..., got <aicad.core.datums.Datum object at
    0x10ebbd7e0>`: it had passed the Datum feature, not its port. The fix leads, naming the port."""
    from aicad.checks import _CHECKING
    from aicad.kits.mech import GearError

    arm = Arm().record()
    token = _CHECKING.set(arm)
    try:
        with pytest.raises(GearError) as exc:
            mech.Swing(arm.link2, about=getattr(arm.link1, feature), range=(0 * deg, 90 * deg))
    finally:
        _CHECKING.reset(token)
    assert words in exc.value.message[:200], exc.value.message
    assert "object at 0x" not in exc.value.message, exc.value.message


def test_a_follower_resting_on_the_horn_warns():
    """The horn built at 20deg, its range 20 to 30deg: at its lowest the collar still rests on the arm."""

    class Held(PenLift):
        def build(self):
            self.servo = Servo("SG90").at(0 * mm, 0 * mm, 0 * mm, axis="+x")
            self.horn = ServoHorn("SG90", "single").at(30.3 * mm, 0 * mm, 0 * mm, axis="+x", turn=20 * deg)
            self.collar = Collar()

        def lift(self):
            return mech.Swing(self.horn, about=self.servo.shaft, range=(20 * deg, 30 * deg), rides=[self.servo])

    checks, result = _checks(build=Held.build, lift=Held.lift)
    c = checks["lifts"]
    assert c.status == "pass" and c.warns == "servo-preload" and "rests on" in c.message, c.message


def test_a_followers_touch_is_bisected_back_to_where_it_first_meets():
    """The collar meets the lid's underside (z 10) when it has risen 3mm: 12·sinθ + 2.1·cosθ = 6, θ about 19.6deg,
    between the samples at 18 and 21deg."""
    import re

    checks, _ = _checks(lid=True)
    angle = float(re.search(r"at horn at ([\d.]+)deg", checks["turns"].message).group(1))
    assert 19.0 < angle < 20.5, checks["turns"].message
    assert "Swing range=" in checks["turns"].message


def test_combine_sums_shifts_and_composes_the_rest():
    from aicad.checks import Composed, Shift, combine

    s = PenLift().record()
    lift = s.lift()
    up = mech.Slide(s.collar, along="+z", range=(0 * mm, 5 * mm))
    across = mech.Slide(s.collar, along="+y", range=(0 * mm, 5 * mm))
    moved = combine([up.to(2 * mm), lift.to(10 * deg), across.to(1 * mm)])
    assert moved.label == "collar at 2mm and horn at 10deg and collar at 1mm"
    assert dict((u.name, m) for u, m in moved.moves) == {"collar": Shift((0.0, 1.0, 2.0)),
                                                         "horn": Rotate(lift.about, 10.0)}
    horn_up = mech.Slide(s.horn, along="+z", range=(0 * mm, 5 * mm))
    both = combine([lift.to(10 * deg), horn_up.to(3 * mm)])
    assert both.moves[0][1] == Composed((Rotate(lift.about, 10.0), Shift((0.0, 0.0, 3.0))))


def test_composed_motions_apply_in_order():
    """A turn then a lift is the lift after the turn: a point on the arm turned 90deg about the shaft (+x), then
    raised 3mm."""
    from OCP.gp import gp_Pnt

    from aicad.checks import Composed, Shift
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.measure import _motion_trsf

    built = evaluate(PenLift())
    shaft = built.part.servo.shaft
    trsf = _motion_trsf(built, Composed((Rotate(shaft, 90.0), Shift((0.0, 0.0, 3.0)))))
    p = gp_Pnt(30.3, 10.0, 0.0).Transformed(trsf)
    q = gp_Pnt(30.3, 10.0, 0.0).Transformed(_motion_trsf(built, Rotate(shaft, 90.0)))
    assert (q.X(), q.Y(), q.Z()) == pytest.approx((30.3, 0.0, 10.0), abs=1e-9)  # +y turned about +x: +z
    assert (p.X(), p.Y(), p.Z()) == pytest.approx((30.3, 0.0, 13.0), abs=1e-9)


def test_a_follower_rises_against_gravity_whichever_way_along_points():
    """Fix round 1: along="-z" is the same line: the collar still rises (+z, up in the built root) and falls back."""
    class Down(PenLift):
        def checks(self):
            swing = self.lift()
            yield mech.turns_ok(self, [swing, mech.Follower(self.collar, along="-z", rides_on=swing)])

    [c] = build(Down()).checks
    assert c.status == "pass" and "collar travels 4.82mm" in c.message, c.message


def test_a_follower_square_to_gravity_is_refused():
    class Level(PenLift):
        def checks(self):
            swing = self.lift()
            yield mech.turns_ok(self, [swing, mech.Follower(self.collar, along="+y", rides_on=swing)])

    [c] = build(Level()).checks
    assert c.status == "fail" and c.code == "bad-gear" and "square to gravity" in c.message, c.message


def test_the_pass_says_followers_are_checked_at_the_steps():
    checks, _ = _checks()
    assert "checked at the steps" in checks["turns"].message, checks["turns"].message


def test_a_swing_takes_no_over():
    from aicad.errors import AicadError

    s = PenLift().record()
    with pytest.raises(AicadError) as exc:
        mech.turns_ok(s, s.lift(), over=10 * deg)
    assert "turns of a swing takes no over" in exc.value.message, exc.value.message


@pytest.mark.parametrize("swing_first", [True, False])
def test_a_swing_on_a_slide_turns_about_its_built_axis_in_either_order(swing_first):
    """G2b final fixes (R-I2): `reach(at=[slide.to(50mm), swing.to(90deg)])` turned the horn about its as-built axis
    after the shift, a 70mm error; each unit's turns now come before its shifts, so the list's order does not
    matter: a point on the arm (+y of the shaft) turned 90deg about +x to +z, then carried 50mm along y."""
    from OCP.gp import gp_Pnt

    from aicad.checks import combine
    from aicad.kernel.evaluate import evaluate
    from aicad.kernel.measure import _motion_trsf

    built = evaluate(type("P", (PenLift,), {"hi": 90 * deg})())
    s = built.part
    carry = mech.Slide(s.servo, along="+y", range=(0 * mm, 50 * mm), carried=[s.horn, s.collar])
    positions = [s.lift().to(90 * deg), carry.to(50 * mm)]
    moved = combine(positions if swing_first else positions[::-1])
    [horn] = [m for u, m in moved.moves if u.name == "horn"]
    p = gp_Pnt(30.3, 10.0, 0.0).Transformed(_motion_trsf(built, horn))
    assert (p.X(), p.Y(), p.Z()) == pytest.approx((30.3, 50.0, 10.0), abs=1e-9)
