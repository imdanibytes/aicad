"""Cams (`aicad.kits.mech.cam_lift`, `camshaft`, `cam_drive`): the lift law's key values and continuity, a flat
follower's convex outline and the concave flank refused, a roller's pitch curve, a two-lobe camshaft driving two
bucket followers (built, placed at several angles against the lift, swept, its train checked, floating at too high
a speed), the cam timed to a slider-crank's crank at half its speed and swept with it, and the refusals."""
import math

import pytest

from aicad import build, deg, mm, rpm
from aicad.kernel.animate import animate
from aicad.kits import mech
from aicad.kits.mech import camshaft as C
from aicad.mechanism import Mech
from tests.mech import cam_rig as R

CURVE = R.CURVE  # 8mm on a 17mm base, 110deg at 1mm, 0.25mm ramps over 25deg


# --- the lift law --------------------------------------------------------------------------------------------------

def test_key_values():
    c = CURVE
    assert c.lift(0) == pytest.approx(8.0, abs=1e-9)
    assert c.velocity(0) == pytest.approx(0.0, abs=1e-12)
    assert max(c.lift(t) for t in c.samples(0.05)) == pytest.approx(8.0, abs=1e-9)  # the nose is the top
    assert c.duration_at(1 * mm) == pytest.approx(110.0, abs=1e-6)  # the duration as stated
    # the ramps: from 0 at their feet to 0.25mm at their tops, 25deg long, at 0.01mm/deg
    assert c.lift(c.start) == pytest.approx(0.0, abs=1e-12) and c.lift(c.end) == pytest.approx(0.0, abs=1e-12)
    assert c.lift(c.start + 25) == pytest.approx(0.25, abs=1e-9)
    assert c.lift(c.end - 25) == pytest.approx(0.25, abs=1e-9)
    assert c.velocity(c.start + 10) == pytest.approx(0.01, abs=1e-12)
    assert c.event == pytest.approx(2 * 25 + c.opening + c.closing_length)
    assert c.duration_at(0) == pytest.approx(c.event)
    assert c.lift(c.start - 1) == 0.0 and c.lift(180) == 0.0  # the base circle
    assert c.lift(-30) == pytest.approx(c.lift(30), abs=1e-12)  # symmetric
    assert c.lift(400) == pytest.approx(c.lift(40))  # modulo a turn


def test_seat_to_seat_and_asymmetric():
    s = mech.LiftCurve(17 * mm, 8 * mm, 150 * deg)  # no ramps, seat to seat
    assert s.event == pytest.approx(150.0, abs=1e-6) and s.start == pytest.approx(-75.0, abs=1e-6)
    a = mech.LiftCurve(17 * mm, 8 * mm, 110 * deg, at=1 * mm, ramp=(0.25 * mm, 25 * deg), closing=1.3)
    assert a.closing_length == pytest.approx(1.3 * a.opening)
    assert a.duration_at(1.0) == pytest.approx(110.0, abs=1e-6)
    # the two flanks meet at the nose with one acceleration, and no jerk
    assert a.acceleration(-1e-9) == pytest.approx(a.acceleration(1e-9), abs=1e-12)
    assert a.lift(0) == pytest.approx(8.0, abs=1e-9)


def _junctions(c) -> list:
    """Where the law changes segment: each flank's ramp top, the end of its positive pulse and of its onset, the nose."""
    out = [0.0]
    for sign, fl, beta in ((-1, c._o, c.opening), (1, c._c, c.closing_length)):
        for x in (0.0, fl.b1, fl.b1 + fl.c):
            out.append(sign * (beta - x))
    return out


@pytest.mark.parametrize("curve", [CURVE, mech.LiftCurve(15 * mm, 6 * mm, 130 * deg),
                                   mech.LiftCurve(17 * mm, 8 * mm, 110 * deg, at=1 * mm, ramp=(0.3 * mm, 20 * deg),
                                                  closing=1.25)])
def test_continuity(curve):
    """Lift, velocity, acceleration and jerk continuous at every junction of the flanks; at the ramps' feet the lift
    is continuous and the velocity steps by the ramp's (the law's one allowance)."""
    e = 1e-7
    for t in _junctions(curve):
        lo, hi = curve.state(t - e), curve.state(t + e)
        for k, (a, b) in enumerate(zip(lo, hi)):
            assert a == pytest.approx(b, abs=1e-5), (t, k, a, b)
    vr = curve.ramp_height / curve.ramp_length if curve.ramp_length else 0.0
    for t in (curve.start, curve.end):  # 0 to +vr opening, -vr to 0 closing: a step up of vr both
        lo, hi = curve.state(t - e), curve.state(t + e)
        assert lo[0] == pytest.approx(hi[0], abs=1e-6)
        assert hi[1] - lo[1] == pytest.approx(vr, abs=1e-9)


def test_derivatives_are_the_lifts():
    h = 1e-4
    for t in (-80.0, -60.0, -45.0, -20.0, -3.0, 12.0, 40.0, 70.0):
        _, v, a, j = CURVE.state(t)
        assert (CURVE.lift(t + h) - CURVE.lift(t - h)) / (2 * h) == pytest.approx(v, abs=1e-6)
        assert (CURVE.velocity(t + h) - CURVE.velocity(t - h)) / (2 * h) == pytest.approx(a, abs=1e-6)
        assert (CURVE.acceleration(t + h) - CURVE.acceleration(t - h)) / (2 * h) == pytest.approx(j, abs=1e-6)


def test_follower_acceleration_goes_as_the_speed_squared():
    t = 0.0
    a1, a2 = CURVE.follower_acceleration(t, 1000 * rpm), CURVE.follower_acceleration(t, 2000 * rpm)
    assert a2 == pytest.approx(4 * a1)
    assert a1 == pytest.approx(CURVE.acceleration(0) * 6000.0 ** 2 / 1000)


# --- the outline ---------------------------------------------------------------------------------------------------

def _turns_left(points) -> bool:
    n = len(points)
    for i in range(n):
        (ax, ay), (bx, by), (cx, cy) = points[i - 1], points[i], points[(i + 1) % n]
        if (bx - ax) * (cy - by) - (by - ay) * (cx - bx) < -1e-9:
            return False
    return True


def test_a_flat_followers_outline_is_convex_and_is_the_envelope():
    lobe = mech.Lobe(CURVE, width=14 * mm, phase=30 * deg)
    r, _ = CURVE.min_radius
    assert r > 0
    pts = C.profile(lobe)
    assert _turns_left(pts)
    # each point's distance along the follower's normal is base + lift there: the face touches it
    for psi in (0.0, 45.0, 200.0, 300.0, 330.0):
        x, y = C._point(lobe, psi)
        n = (math.cos(math.radians(psi)), math.sin(math.radians(psi)))
        assert x * n[0] + y * n[1] == pytest.approx(17 + CURVE.lift(-30 - psi), abs=1e-9)
    # the nose (lift-curve angle 0) at own -phase: -30deg
    nose = max(pts, key=lambda p: math.hypot(*p))
    assert math.degrees(math.atan2(nose[1], nose[0])) == pytest.approx(-30.0, abs=1.0)
    assert math.hypot(*nose) == pytest.approx(25.0, abs=1e-6)


def test_a_concave_flank_is_refused_for_a_flat_follower():
    sharp = mech.LiftCurve(12 * mm, 9 * mm, 80 * deg, positive=0.5)  # a short, high event on a small base
    assert sharp.min_radius[0] < 0
    with pytest.raises(mech.CamError, match="concave flank for a flat follower"):
        mech.Lobe(sharp, width=10 * mm)
    lobe = mech.Lobe(sharp, width=10 * mm, roller=4 * mm)  # a small roller follows it
    assert lobe.follower == "roller"


def test_a_rollers_outline_is_its_pitch_curve_offset():
    lobe = mech.Lobe(CURVE, width=14 * mm, roller=6 * mm)
    pts = C.profile(lobe)
    for psi in (0.0, 30.0, 95.0, 180.0, 270.0):
        x = -psi  # phase 0
        R_ = 17 + 6 + CURVE.lift(x)
        centre = (R_ * math.cos(math.radians(psi)), R_ * math.sin(math.radians(psi)))
        p = C._point(lobe, psi)
        assert math.dist(p, centre) == pytest.approx(6.0, abs=1e-9)
        assert min(math.dist(q, centre) for q in pts) >= 6.0 - 0.02  # the roller clear of the whole outline
    with pytest.raises(mech.CamError, match="undercut"):
        mech.Lobe(mech.LiftCurve(12 * mm, 9 * mm, 80 * deg, positive=0.5), width=10 * mm, roller=20 * mm)


# --- the valve train -----------------------------------------------------------------------------------------------

@pytest.fixture(scope="module")
def rig():
    r = R.Rig()
    return r, build(r)


def test_the_rig_builds_sweeps_and_its_train_holds(rig):
    _, result = rig
    assert not [d for d in result.diagnostics if d.level == "error"]
    checks = {c.name: c for c in result.checks}
    assert all(c.passed for c in checks.values()), [c.message for c in checks.values() if not c.passed]
    names = [n.removeprefix("cams valves[0], valves[1]: ") for n in checks]
    assert names == ["turns(cams)", "follower acceleration", "no float", "coil bind", "contact stress, nose",
                     "contact stress, flanks", "follower face"]  # identical followers checked once, named together


def test_followers_move_by_the_lift(rig):
    r, _ = rig
    cams = r.cams
    for a in (0.0, 40.0, 90.0, 200.0, 300.0):
        moved = {id(p): m for p, m in cams.to(a * deg).moves}
        for i, f in enumerate(cams.followers):
            want = max(CURVE.lift(cams.lobe_angle(i, a)), R.LASH) - max(CURVE.lift(cams.lobe_angle(i, 0.0)), R.LASH)
            shift = moved[id(f.part)].shift
            assert shift[2] == pytest.approx(-want, abs=1e-9) and shift[:2] == (0.0, 0.0)
            assert cams.travel(i, a) == pytest.approx(max(CURVE.lift(a - 180 * i) - R.LASH, 0.0), abs=1e-9)
        assert moved[id(r.camshaft)].turn == pytest.approx(a)
    # the mechanism's pose is the drive's
    mech_ = Mech(r, [cams])
    assert mech_.coordinates[0].lo == 0.0 and mech_.coordinates[0].hi == 360.0
    assert mech_.moves((90.0,)).label == "cams at 90deg"


@pytest.mark.parametrize("angle", [0.0, 60.0, 100.0, 200.0])
def test_the_lobes_touch_their_buckets_at_every_angle(angle):
    """Built at `angle`, each lobe stands its lash off its bucket on the base circle and touches it on the lift
    (`Rig.gaps`: the gap measured between the lobe's face and the bucket's, within 0.01mm)."""
    class Gaps(R.Rig):
        gaps = True

    result = build(Gaps(angle=angle * deg))
    assert result.checks and all(c.passed for c in result.checks), [c.message for c in result.checks]


def test_it_floats_at_too_high_a_speed():
    class Fast(R.Rig):
        speed = 9000.0

    checks = {c.name: c for c in build(Fast()).checks}
    float_ = checks["cams valves[0], valves[1]: no float"]
    assert not float_.passed
    assert "holds the lobe to the cam at" in float_.message and "stiffer spring" in float_.message


def test_a_valve_runs_into_the_stop():
    class Low(R.Rig):
        stop_z = -45.0  # the valves reach z -48 at full lift

    sweep = next(c for c in build(Low()).checks if c.name == "turns(cams)")
    assert not sweep.passed and "stop" in sweep.message and "valve" in sweep.message, sweep.message


def test_the_cam_timed_to_the_crank_sweeps_with_it():
    result = build(R.Timed())
    sweep = next(c for c in result.checks if c.name == "turns(cycle)")
    assert sweep.passed, sweep.message
    r = R.Timed()
    build(r)
    assert r.cams.cam_turn(720) == pytest.approx(360 + 90)  # half the crank's turn
    assert r.cams.lo == 0.0 and r.cams.hi == 720.0
    # animated together, each over its own range at one pace: the crank's 720deg and the cam drive's (the crank's)
    (out,) = animate(result, "cycle,cams", views=("front",), size=(120, 90), frames=2)
    assert [m[1:3] for m in out.motions] == [(0.0, 720.0), (0.0, 720.0)]


def test_a_valve_open_at_top_dead_centre_meets_the_piston():
    class Late(R.Timed):
        timing = -180.0  # valve 0's nose at crank 360: top dead centre, the piston up under it

    sweep = next(c for c in build(Late(), level="heavy").checks if c.name == "turns(cycle)")
    assert not sweep.passed
    assert "piston" in sweep.message and "valves[0].valve" in sweep.message and "cycle at 3" in sweep.message


# --- two drives timed to one linkage: one motion -------------------------------------------------------------------

def _travel(timing: float, crank: float) -> float:
    """A `Pair` follower's reach off its base circle at `crank` (deg): the lift at the cam's half turn plus its timing,
    or its lash, whichever is more."""
    return max(CURVE.lift(0.5 * crank + timing), R.LASH)


def test_two_drives_on_one_linkage_sweep_as_one():
    """Built with the exhaust valve fully open (crank 180), the crank swept with the exhaust left there meets the
    rising piston at top dead centre; the linkage's sweep moves both drives with it, every pair clear."""
    r = R.Pair()
    result = build(r, level="heavy", only=["turns"])
    assert not [d for d in result.diagnostics if d.level == "error"]
    (sweep,) = result.checks
    assert sweep.name == "turns(cycle)" and sweep.passed, sweep.message
    assert "720deg" in sweep.message
    # the linkage's motion is its drives' too, however it is named
    assert {type(k).__name__ for k in (r.cycle.kinematics(), r.intake_cams.kinematics(),
                                       r.exhaust_cams.kinematics())} == {"TimedKind"}
    assert r.cycle.timed == [r.intake_cams, r.exhaust_cams]
    mech_ = Mech(r, [r.cycle])
    moved = {id(p): m for p, m in mech_.moves((360.0,)).moves}
    assert id(r.intake_valve) in moved and id(r.exhaust_valve) in moved and id(r.exhaust_cam) in moved
    # the frozen sweep the combined one replaces: the linkage's links alone, the exhaust valve left open
    from aicad.kits.mech.kinds import LinkageKind

    class Frozen(R.Pair):
        def checks(self):
            yield LinkageKind(self.cycle).sweep(self, name="frozen")

    frozen = next(c for c in build(Frozen()).checks if c.name == "frozen")
    assert not frozen.passed and "piston" in frozen.message and "exhaust_valve" in frozen.message, frozen.message


@pytest.mark.parametrize("call", ["linkage", "list", "drive"])
def test_every_call_shape_is_the_one_sweep(call):
    class Called(R.Pair):
        def checks(self):
            what = {"linkage": self.cycle, "list": [self.cycle, self.exhaust_cams],
                    "drive": self.intake_cams}[call]
            yield mech.turns_ok(self, what)

    (sweep,) = build(Called()).checks
    assert sweep.name == "turns(cycle)" and sweep.passed, sweep.message


def test_an_intake_opening_into_the_exhausts_tab_fails_where_they_meet():
    """The exhaust train carries a tab 2mm under the intake's retainer (both shut at crank 0); the intake opens while
    the exhaust stays shut and meets it where its travel less the exhaust's first reaches 2mm."""
    class Clash(R.Pair):
        finger = True

    p = Clash(angle=0 * deg)
    (sweep,) = build(p, level="heavy", only=["turns"]).checks
    assert not sweep.passed
    assert "intake_valve.retainer" in sweep.message and ".tab" in sweep.message, sweep.message
    a0 = 0.0
    expected = next(a / 10 for a in range(7201)
                    if (_travel(p.intake, a / 10) - _travel(p.intake, a0))
                    - (_travel(p.exhaust, a / 10) - _travel(p.exhaust, a0)) >= R.Pair.FINGER_GAP - 1e-9)
    got = float(sweep.message.split("cycle at ", 1)[1].split("deg", 1)[0])
    assert got == pytest.approx(expected, abs=1.0), (got, expected)
    assert "two trains that meet" in sweep.message


def test_cycle_to_and_animate_move_the_timed_drives():
    r = R.Pair()
    result = build(r, level="heavy")
    moved = {id(p): m for p, m in r.cycle.to(360 * deg).moves}
    for drive, valve in ((r.intake_cams, r.intake_valve), (r.exhaust_cams, r.exhaust_valve)):
        want = drive._reach(drive.followers[0], 360.0) - drive._reach(drive.followers[0], 180.0)
        assert moved[id(valve)].shift[2] == pytest.approx(-want, abs=1e-9)
    # the linkage and a drive named together are one motion, moved once
    (out,) = animate(result, "cycle,exhaust_cams", views=("front",), size=(120, 90), frames=2)
    assert [m[1:3] for m in out.motions] == [(0.0, 720.0), (0.0, 720.0)]


def test_a_shaft_driven_twice_is_refused():
    class Twice(R.Pair):
        def build(self):
            super().build()
            mech.CamDrive(self.intake_cam, [self.follower(self.intake_valve)], axis="+x", origin=(0, 0, R.AXIS_Z),
                          by=self.cycle, ratio=0.5, name="again")

    errors = [d for d in build(Twice()).diagnostics if d.level == "error"]
    assert errors and "turns this shaft already" in errors[0].message, [d.message for d in errors]


def test_parts_inside_a_child_ridden_or_on_the_ground_leave_the_motions_exportable():
    """A follower running in a part inside a child (the head's guide), and a crank turning in a part inside a child
    carried on the ground (the oil pump's housing), leave the drive and the linkage exportable as motion ports (#53):
    neither moves."""
    from aicad import Assembly

    class Head(Assembly):
        def build(self):
            self.rails = [R.Rail().at(0 * mm, 22 * mm, 0 * mm), R.Rail().at(0 * mm, -22 * mm, 0 * mm)]

    class Deep(R.Pair):
        def main_bolts(self) -> list:
            self.deep = Head().at(0 * mm, 0 * mm, -300 * mm)
            return [self.deep.rails[0]]

        def follower(self, valve, carried=()):
            return mech.CamFollower(valve, 0, along="-z", lash=R.LASH * mm, face=30 * mm, spring=R.SPRING,
                                    installed=37 * mm, carried=carried, rides=[*self.head, self.deep.rails[1]])

    rig = Deep()
    result = build(rig)
    assert not [d for d in result.diagnostics if d.level == "error"], [d.message for d in result.diagnostics]
    assert {"cycle", "intake_cams", "exhaust_cams"} <= set(rig.ports)


def test_animate(rig):
    _, result = rig
    (out,) = animate(result, "cams", views=("front",), size=(160, 120), frames=3)
    assert out.frames == 4 and out.motions[0][1:3] == (0.0, 360.0)


# --- refusals ------------------------------------------------------------------------------------------------------

@pytest.mark.parametrize("kw, match", [
    ({"ramp": (0.25 * mm, 0 * deg)}, "ramp has a height and a length"),
    ({"ramp": (5 * mm, 30 * deg)}, "half the lift"),
    ({"at": 8 * mm}, "under the lift"),
    ({"duration": 400 * deg}, "does not fit a cam turn"),
    ({"duration": 20 * deg, "at": 0.1 * mm}, "shorter than the ramps"),
    ({"closing": 9}, "closing is a number"),
])
def test_lift_curve_refusals(kw, match):
    args = {"duration": 110 * deg, "at": 1 * mm, "ramp": (0.25 * mm, 25 * deg)}
    args.update(kw)
    with pytest.raises(mech.CamError, match=match):
        mech.LiftCurve(17 * mm, 8 * mm, args.pop("duration"), **args)


def test_camshaft_refusals():
    lobe = mech.Lobe(CURVE, width=14 * mm, z=90 * mm)
    with pytest.raises(mech.CamError, match="off the shaft"):
        mech.Camshaft([lobe], d=20 * mm, length=100 * mm)
    with pytest.raises(mech.CamError, match="inside the shaft's core"):
        mech.Camshaft([mech.Lobe(CURVE, width=10 * mm)], d=40 * mm, length=100 * mm)
    with pytest.raises(mech.CamError, match="mech.Lobe"):
        mech.Camshaft([CURVE], d=20 * mm, length=100 * mm)


class _Bad(R.Rig):
    """The rig with its drive's keywords changed by `change(rig)` (a dict), or its followers by `made(rig)`."""

    change = staticmethod(lambda rig: {})
    made = None

    def followers(self) -> list:
        return super().followers() if self.made is None else self.made(self)

    def drive(self) -> dict:
        return {**super().drive(), **self.change(self)}


def _refused(followers=None, change=None) -> str:
    attrs = {"made": staticmethod(followers)} if followers is not None else {"change": staticmethod(change)}
    result = build(type("Bad", (_Bad,), attrs)())
    errors = [d for d in result.diagnostics if d.level == "error"]
    assert errors and errors[0].code == "bad-cam", [d.message for d in result.diagnostics]
    return errors[0].message


def test_drive_refusals():
    assert "not square to the cam's axis" in _refused(followers=lambda rig: [
        mech.CamFollower(rig.valves[0], 0, along="+x", face=30 * mm)])
    assert "give its face diameter" in _refused(followers=lambda rig: [
        mech.CamFollower(rig.valves[0], 0, along="-z")])
    assert "the shaft has 2 lobes" in _refused(followers=lambda rig: [
        mech.CamFollower(rig.valves[0], 5, along="-z", face=30 * mm)])
    assert "never move" in _refused(followers=lambda rig: [
        mech.CamFollower(rig.valves[0], 0, along="-z", face=30 * mm, lash=9 * mm)])
    assert "range is (low, high)" in _refused(change=lambda rig: {"range": (90 * deg, 10 * deg)})
    assert "ratio" in _refused(change=lambda rig: {"ratio": 0})
    assert "by is the mech.Linkage" in _refused(change=lambda rig: {"by": rig.camshaft})


def test_follower_refusals():
    with pytest.raises(mech.CamError, match="go together"):
        mech.CamFollower(R.ValveSet(), 0, along="-z", spring=R.SPRING)
    with pytest.raises(mech.CamError, match="over its free length"):
        mech.CamFollower(R.ValveSet(), 0, along="-z", spring=R.SPRING, installed=50 * mm)
    with pytest.raises(mech.CamError, match="number of the shaft's lobe"):
        mech.CamFollower(R.ValveSet(), -1, along="-z")


def test_a_cam_is_swept_alone_or_with_its_linkage():
    class Mixed(R.Rig):
        def checks(self):
            swing = mech.Swing(self.stop, about=self.camshaft.axis, range=(0 * deg, 10 * deg))
            yield mech.turns_ok(self, [self.cams, swing])

    (check,) = build(Mixed()).checks
    assert not check.passed and check.code == "bad-cam" and "swept alone" in check.message, check.message


def test_a_long_asymmetric_event_passes_180_without_a_step():
    c = mech.LiftCurve(20 * mm, 8 * mm, 330 * deg, closing=2.5)
    assert c.end > 180
    assert math.isclose(c.lift(179.99), c.lift(180.01), abs_tol=1e-3) and c.lift(180.01) > 0.1


def test_a_short_closing_flank_solves_and_an_unmatched_one_names_the_flanks():
    c = mech.LiftCurve(15 * mm, 6 * mm, 130 * deg, closing=0.5)
    assert math.isclose(c.closing_length / c.opening, 0.5)
    with pytest.raises(mech.CamError, match="closing flank"):
        mech.LiftCurve(15 * mm, 6 * mm, 130 * deg, closing=0.3)
