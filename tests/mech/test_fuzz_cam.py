"""Fuzzing cams (`aicad.kits.mech.cam_lift`, `camshaft`, `cam_drive`) over random lift curves, lobes and speeds:

- the lift stays within 0 and the curve's lift, reaches it at the nose, and is 0 off the event;
- lift, velocity, acceleration and jerk are continuous at every junction of the flanks, and the duration at the
  stated lift is the one stated;
- a lobe's outline (flat or roller) closes round the shaft: one counterclockwise turn of small steps, no crossing;
- the spring's hold on the follower train falls as the speed rises, as its square;
- two drives tied to one linkage (`cam_rig.Pair`) at random timings: at every crank angle c of the linkage's sweep
  (the combined `turns`' own pose between its steps), each shaft has turned ratio·(c - at) and each follower stands
  out by its lobe's lift at ratio·c + timing (or its lash), from where it is built."""
import math

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Part, build, deg, g, mm, rpm
from aicad.kits import mech
from aicad.kits.mech import camshaft as C
from tests.mech import cam_rig as R

bases = st.floats(min_value=10.0, max_value=25.0)
lifts = st.floats(min_value=3.0, max_value=12.0)
durations = st.floats(min_value=90.0, max_value=330.0)
ramps = st.one_of(st.none(), st.tuples(st.floats(min_value=0.1, max_value=0.4), st.floats(min_value=10.0,
                                                                                            max_value=35.0)))
closings = st.floats(min_value=0.4, max_value=2.5)
positives = st.floats(min_value=0.15, max_value=0.4)
angles = st.floats(min_value=-720.0, max_value=720.0)


def _curve(base, lift, duration, ramp, closing, positive, at=1.0):
    try:
        return mech.LiftCurve(base * mm, lift * mm, duration * deg, at=min(at, lift / 2) * mm,
                              ramp=None if ramp is None else (ramp[0] * mm, ramp[1] * deg), closing=closing,
                              positive=positive)
    except mech.CamError:
        return None


curves = st.builds(_curve, bases, lifts, durations, ramps, closings, positives).filter(lambda c: c is not None)


@given(curves, angles)
def test_the_lift_stays_within_its_range(c, t):
    s = c.lift(t)
    assert -1e-9 <= s <= c.lift_max.value + 1e-9
    assert math.isclose(c.lift(0), c.lift_max.value, abs_tol=1e-9)
    off = (c.end + 1 + (t % max(360 - c.event - 2, 1e-3)))  # somewhere on the base circle
    assert c.lift(off) == 0.0


@given(curves)
def test_continuity_and_the_stated_duration(c):
    e = 1e-7
    for sign, fl, beta in ((-1, c._o, c.opening), (1, c._c, c.closing_length)):
        for x in (0.0, fl.b1, fl.b1 + fl.c, beta):
            t = sign * (beta - x)
            lo, hi = c.state(t - e), c.state(t + e)
            for k, (a, b) in enumerate(zip(lo, hi)):
                assert math.isclose(a, b, abs_tol=1e-4 * (1 + abs(a))), (t, k, a, b)
    assert math.isclose(c.duration_at(c.at), c.duration.value, abs_tol=1e-5)


@given(curves, st.floats(min_value=0.0, max_value=360.0), st.one_of(st.none(), st.floats(min_value=2.0,
                                                                                          max_value=10.0)))
def test_an_outline_closes_round_the_shaft(c, phase, roller):
    if roller is None:
        assume(c.min_radius[0] > 0)
    else:
        r, _ = C.pitch_min(c, roller)
        assume(r > roller)
    lobe = mech.Lobe(c, width=10 * mm, phase=phase * deg, roller=None if roller is None else roller * mm)
    pts = C.profile(lobe)
    n = len(pts)
    turn = 0.0
    for i in range(n):
        a, b, d = pts[i - 1], pts[i], pts[(i + 1) % n]
        assert math.dist(a, b) <= C.STEP + 1e-9  # small steps all round, back to the first
        h1 = math.atan2(b[1] - a[1], b[0] - a[0])
        h2 = math.atan2(d[1] - b[1], d[0] - b[0])
        turn += (h2 - h1 + math.pi) % (2 * math.pi) - math.pi
    assert math.isclose(turn, 2 * math.pi, abs_tol=1e-6)  # one counterclockwise turn
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2
    assert area > math.pi * c.base.value ** 2 * 0.99


class _Valve(Part):
    def build(self):
        pass


SPRING = mech.CompressionSpring(3.5 * mm, 24 * mm, 5, 45 * mm, material="music_wire")


def _drive(curve):
    shaft = mech.Camshaft([mech.Lobe(curve, width=14 * mm, z=10 * mm)], d=20 * mm, length=40 * mm)
    return mech.CamDrive(shaft, [mech.CamFollower(_Valve(), 0, along="-z", face=30 * mm, spring=SPRING,
                                                 installed=37 * mm, lash=0.2 * mm)], axis="+x")


@given(st.floats(min_value=100.0, max_value=8000.0), st.floats(min_value=1.01, max_value=4.0),
       st.floats(min_value=10.0, max_value=200.0))
def test_the_hold_falls_with_the_speed_squared(speed, k, grams):
    drive = _drive(mech.LiftCurve(17 * mm, 8 * mm, 110 * deg, at=1 * mm, ramp=(0.25 * mm, 25 * deg)))
    slow = drive.hold(0, speed * rpm, grams * g)
    fast = drive.hold(0, speed * k * rpm, grams * g)
    assert fast[0] <= slow[0]
    assert math.isclose(slow[0] / fast[0], k * k, rel_tol=1e-9)
    assert math.isinf(drive.hold(0, 0 * rpm, grams * g)[0])  # at rest nothing decelerates it


@given(st.floats(min_value=100.0, max_value=8000.0), st.floats(min_value=10.0, max_value=200.0))
def test_a_tied_drive_holds_at_its_drivers_speed_times_the_ratio(speed, grams):
    """`speed` is the free coordinate's (the crank's): a drive tied at 0.5 holds as an untied one at half of it."""
    tied, own = R.Pair().record().intake_cams, _drive(R.CURVE)  # its intake cams tied to the crank at 0.5
    assert tied.drive_ratio() == 0.5
    assert math.isclose(tied.hold(0, speed * rpm, grams * g)[0], own.hold(0, 0.5 * speed * rpm, grams * g)[0],
                        rel_tol=1e-12)


@given(st.floats(min_value=0.4, max_value=2.5), positives)
def test_a_closing_flank_from_0_4_to_2_5_of_the_opening_solves(closing, positive):
    """The shorter flank's share is solved against the longer's: an ordinary lobe takes any closing in this range
    (not dropped by `curves`' filter, which only hides durations no cam turn holds)."""
    c = mech.LiftCurve(15 * mm, 6 * mm, 130 * deg, closing=closing, positive=positive)
    assert math.isclose(c.closing_length / c.opening, closing, rel_tol=1e-9)
    assert math.isclose(c.duration_at(c.at), 130.0, abs_tol=1e-5)


@given(curves, angles)
def test_the_lift_is_one_turn_periodic_and_continuous_past_180(c, t):
    """An event seat to seat may pass 180deg either side of the nose (a long, asymmetric lobe): the lift is the
    same a turn on, and continuous across the half turn."""
    assert math.isclose(c.lift(t), c.lift(t + 360.0), abs_tol=1e-9)
    e = 1e-7
    for x in (180.0, -180.0):
        assert math.isclose(c.lift(x - e), c.lift(x + e), abs_tol=1e-4)


class _Posed(R.Pair):
    """`Pair` with no checks: its poses are read, not swept."""

    def checks(self):
        return iter(())


def _reach(timing: float, crank: float) -> float:
    return R.CURVE.base.value + max(R.CURVE.lift(0.5 * crank + timing), R.LASH)


@settings(max_examples=8 if settings.default.max_examples < 1000 else 200, deadline=None)
@given(st.floats(min_value=-360.0, max_value=360.0), st.floats(min_value=-360.0, max_value=360.0),
       st.lists(st.floats(min_value=0.0, max_value=1.0), min_size=1, max_size=6))
def test_each_follower_in_the_combined_sweep_stands_at_its_lift(intake, exhaust, ts):
    rig = type("Timed2", (_Posed,), {"intake": intake, "exhaust": exhaust})()
    result = build(rig)
    assert not [d for d in result.diagnostics if d.level == "error"]
    kind = rig.cycle.kinematics()
    sweep = kind.sweep(rig)  # the combined `turns` declaration: its steps and its pose between them
    at = rig.cycle.at
    for t in ts:
        c = rig.cycle.lo + t * (rig.cycle.hi - rig.cycle.lo)
        _, moves = sweep.between(t)
        moved = {id(p): m for p, m in moves}
        for drive, valve, shaft, timing in ((rig.intake_cams, rig.intake_valve, rig.intake_cam, intake),
                                            (rig.exhaust_cams, rig.exhaust_valve, rig.exhaust_cam, exhaust)):
            assert math.isclose(drive.tie.value(c), 0.5 * c + timing, abs_tol=1e-9)
            want = _reach(timing, c) - _reach(timing, at)
            shift = moved[id(valve)].shift
            assert math.isclose(shift[2], -want, abs_tol=1e-9) and shift[:2] == (0.0, 0.0), (c, shift, want)
            assert math.isclose(moved[id(shaft)].turn, 0.5 * (c - at), abs_tol=1e-6)
        assert id(rig.piston) in moved  # the linkage moves with them
