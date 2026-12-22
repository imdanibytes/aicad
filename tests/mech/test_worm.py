"""The worm pair (G2a Task 7, spec §3.2): KHK's axial-module formulas (m 1.5, 1 start, 30 teeth, d1 14: lead angle
6.12deg, centre distance 29.5mm), self-locking bands, the wheel a helical GearSpec of the same hand, the layout
(pose_wheel, worm_frame), the FDM notes, and a built pair that meshes."""
import math

import pytest

from aicad import Angle, Assembly, Datum, Sketch, build, deg, mm, no_interference
from aicad.core.units import UnitError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.explain import bounds
from aicad.kernel.faces import is_valid, solids_of
from aicad.kits import mech
from aicad.kits.mech import GearError
from aicad.kits.mech.worm import _slope
from aicad.profile import Profile, using

PAIR = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, worm_d=14 * mm)


def test_khks_formulas():
    """Spec §7.1: m 1.5, z1 1, z2 30, d1 14: γ 6.12deg, a 29.5mm."""
    assert PAIR.ratio == 30
    assert PAIR.lead_angle.value == pytest.approx(6.115504, abs=1e-6)
    assert PAIR.lead.value == pytest.approx(math.pi * 1.5, rel=1e-12)
    assert PAIR.centre_distance == 29.5 * mm
    assert PAIR.worm.axial_pressure_angle.value == pytest.approx(20.105323, abs=1e-6)
    assert (PAIR.worm.tip_d, PAIR.worm.root_d) == (17 * mm, 10.25 * mm)


def test_a_lead_angle_instead_of_the_diameter():
    p = mech.WormPair(module=1.5 * mm, starts=1, wheel_teeth=30, lead_angle=6.115503566285 * deg)
    assert p.worm_d.value == pytest.approx(14.0, abs=1e-9)


@pytest.mark.parametrize("gamma, says", [(3.5, "likely"), (6.12, "possible"), (12.0, "no")])
def test_self_locking_bands(gamma, says):
    """Spec §3.2: likely below 4deg (KHK), possible 4 to 11deg (Boston Gear), no above 11deg."""
    assert mech.WormPair(1.5 * mm, 1, 30, lead_angle=gamma * deg).self_locking == says


def test_the_wheel_is_a_helical_gear_of_the_worms_hand():
    w = PAIR.wheel
    assert w.teeth == 30 and w.helix_angle.value == pytest.approx(PAIR.lead_angle.value, abs=1e-12)
    assert w.hand == "right" and w.shift == 0
    assert w.transverse_module.value == pytest.approx(1.5, abs=1e-12) and w.pitch_d.value == pytest.approx(45.0)
    assert mech.WormPair(1.5 * mm, 1, 30, 14 * mm, hand="left").wheel.hand == "left"


def test_the_layout():
    assert PAIR.pose_wheel().turn.value == pytest.approx(6.0)  # a tooth space facing the worm, 180deg/30
    assert PAIR.pose_wheel(30 * deg).turn.value == pytest.approx(5.0)  # right hand: back z1/z2 of the worm's turn
    left = mech.WormPair(1.5 * mm, 1, 30, 14 * mm, hand="left")
    assert left.pose_wheel(30 * deg).turn.value == pytest.approx(7.0)
    assert PAIR.pose_wheel(at=90 * deg, n=2 * mm).n == 2 * mm


@pytest.mark.parametrize("kwargs, words", [
    (dict(worm_d=14 * mm, lead_angle=6 * deg), "give worm_d or lead_angle, not both"),
    (dict(), "give worm_d (the worm's pitch diameter, like 14*mm) or lead_angle"),
    (dict(worm_d=3.5 * mm), "the worm's root diameter would be"),
    (dict(worm_d=14 * mm, starts=0), "starts is a whole number from 1 to 8"),
    (dict(lead_angle=50 * deg), "lead_angle must be more than 0deg and at most 45deg"),
    (dict(worm_d=10 * mm, starts=8), "a lead angle of 50.2deg (worm_d 10mm, 8 starts): at most 45deg"),
    (dict(lead_angle=45 * deg, starts=8, pressure_angle=30 * deg), "the worm's thread is pointed at its tip"),
])
def test_bad_pairs_are_bad_gear(kwargs, words):
    with pytest.raises(GearError) as exc:
        mech.WormPair(1.5 * mm, wheel_teeth=30, **{"starts": 1, **kwargs})
    assert words in exc.value.message, exc.value.message


def test_on_fdm_a_small_lead_angle_and_module_note():
    with using(Profile(process="fdm")):
        checks = list(mech.WormPair(1.5 * mm, 1, 30, lead_angle=2.5 * deg).checks(process="fdm"))
        [lead] = [c for c in checks if "lead angle" in c.label]
        assert lead.ok and "overhangs a lot when printed with its axis vertical" in lead.note
        [module] = [c for c in mech.WormPair(0.8 * mm, 1, 30, 10 * mm).checks(process="fdm") if c.label.endswith("module at least 1mm")]
        assert module.ok and module.note.startswith("warning: module")


def test_a_worm_is_a_core_and_a_helical_tooth_inside_it():
    p = mech.Worm(PAIR, 30 * mm)
    built = evaluate(p)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    zs = [bounds(k.face) for k in built.faces(p.thread.flank)]
    assert min(b[2] for b in zs) >= -15 + 0.01 - 1e-6 and max(b[5] for b in zs) <= 15 - 0.01 + 1e-6
    whole = bounds(built.body.shape)
    assert whole[3] == pytest.approx(8.5, abs=0.01) and whole[4] == pytest.approx(8.5, abs=0.01)  # the tip circle


class Drive(Assembly):
    def build(self):
        self.axis = PAIR.worm_frame()
        self.worm = mech.Worm(PAIR, 30 * mm).on(self.axis)
        self.wheel = mech.WormWheel(PAIR, 8 * mm).at(PAIR.pose_wheel())

    def checks(self):
        yield from PAIR.checks(parts=(self.worm, self.wheel))
        yield mech.meshes_ok(self.worm, self.wheel, PAIR)
        yield no_interference(self.worm, self.wheel)


def test_a_built_pair_meshes():
    """Spec §7.3: the worm pair passes meshes (turns: Task 9)."""
    result = build(Drive())
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]
    assert isinstance(PAIR.worm_frame(), Datum)


# --- beyond the brief: the phase signs over the motion, both hands, two starts, another direction -----------------

LEFT = mech.WormPair(1.5 * mm, 1, 30, 14 * mm, hand="left")
TWO = mech.WormPair(1.5 * mm, 2, 30, lead_angle=10 * deg)
STEEP = mech.WormPair(1.5 * mm, 4, 40, lead_angle=25 * deg)  # its base circle above the thread's foot
GAP_TOL = 0.002 * mm  # the ZI thread is the wheel's conjugate: measured within 0.2um of the flank gap (Task 7)


def _drive(pair, at=0 * deg):
    class Turned(Assembly):
        crank: Angle = 0 * deg

        def build(self):
            self.axis = pair.worm_frame(at=at, n=3 * mm)
            self.worm = mech.Worm(pair, 30 * mm).on(self.axis, turn=self.crank)
            self.wheel = mech.WormWheel(pair, 8 * mm).at(pair.pose_wheel(self.crank, at=at, n=3 * mm))

        def checks(self):
            yield mech.meshes_ok(self.worm, self.wheel, pair, tol=GAP_TOL)
            yield no_interference(self.worm, self.wheel)

    return Turned


@pytest.mark.parametrize("pair, crank, at", [
    (PAIR, 45 * deg, 0 * deg), (PAIR, 200 * deg, 70 * deg), (LEFT, 130 * deg, 0 * deg), (TWO, 75 * deg, 0 * deg),
    (STEEP, 50 * deg, 0 * deg),
])
def test_the_pair_meshes_as_the_worm_turns(pair, crank, at):
    """Decision 21's signs: the wheel at pose_wheel(worm_angle) meshes at any worm angle, either hand, any starts,
    the worm in any direction `at`; the gap is the flank gap within 2um at lead angles to 25deg (an involute
    helicoid worm: a straight-sided one measured 60um short at 25deg)."""
    result = build(_drive(pair, at)(crank=crank))
    assert result.ok, str(result)
    assert all(c.status == "pass" for c in result.checks), [c.message for c in result.checks if c.status != "pass"]


def test_a_wheel_off_its_phase_fails_meshes():
    """Half a tooth off pose_wheel the wheel's tooth meets the worm's thread: meshes fails (the check has teeth)."""
    class Off(Assembly):
        def build(self):
            self.axis = PAIR.worm_frame()
            self.worm = mech.Worm(PAIR, 30 * mm).on(self.axis)
            self.wheel = mech.WormWheel(PAIR, 8 * mm).at(PAIR.pose_wheel(PAIR.ratio / 2 * 360 / PAIR.wheel_teeth * deg))

        def checks(self):
            yield mech.meshes_ok(self.worm, self.wheel, PAIR)

    result = build(Off())
    assert [c.status for c in result.checks] == ["fail"]
    assert "pair.pose_wheel(a)" in result.checks[0].message


def test_a_wheel_bore_is_cut_in_its_own_axes():
    """The wheel's top face is turned by half its twist; a D-bore's flat stays square to the wheel's own +y."""
    wheel = mech.WormWheel(PAIR, 8 * mm, bore=Sketch.d_shape(5 * mm, 4 * mm))
    built = evaluate(wheel)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    flats = [bounds(k.face) for k in built.faces(wheel.hole.side) if abs(bounds(k.face)[4] - bounds(k.face)[1]) < 1e-6]
    assert len(flats) == 1 and flats[0][1] == pytest.approx(4 - 2.5, abs=1e-6)  # the flat at v = across_flat - d/2


def test_a_worm_bore_and_its_check():
    good, big = mech.Worm(PAIR, 20 * mm, bore=5 * mm), mech.Worm(PAIR, 20 * mm, bore=9 * mm)
    built = evaluate(good)
    assert is_valid(built.body.shape) and len(solids_of(built.body.shape)) == 1
    assert [c.ok for c in good.checks()] == [True] and [c.ok for c in big.checks()] == [False]


def test_meshes_takes_a_worm_pair_or_a_mesh_only():
    class Bad(Assembly):
        def build(self):
            self.worm = mech.Worm(PAIR, 30 * mm)
            self.wheel = mech.WormWheel(PAIR, 8 * mm)

        def checks(self):
            yield mech.meshes_ok(self.worm, self.wheel, PAIR.wheel)

    result = build(Bad())
    assert not result.ok and "meshes mesh takes a mech.Mesh or mech.WormPair" in str(result)


def test_a_worm_pair_is_a_part_param_and_plain():
    assert mech.Worm().pair == mech.WormPair(1.5 * mm, 1, 30, 14 * mm)
    plain = PAIR.to_plain()
    assert plain["starts"] == 1 and plain["wheel_teeth"] == 30 and plain["hand"] == "right"
    assert PAIR.label == "worm m1.5mm 1:30"


@pytest.mark.parametrize("pair", [PAIR, TWO, STEEP])
def test_the_axial_tooth_is_the_involute_helicoids_section(pair):
    """The flanks mirror each other about the tooth's centre; at the pitch radius a flank is at the axial pressure
    angle (the identity (lead/2π)·tan α_t1/r1 = tan α/cosγ); the tip at r1 + m_x, the foot 0.05mm inside the
    core; below the base circle (STEEP's) the flank runs radially."""
    w = pair.worm
    r1, rb, lead = w.pitch_d.value / 2, w.base_d.value / 2, w.lead.value
    pts = w.profile_points()
    lower, upper = pts[: len(pts) // 2], pts[len(pts) // 2:][::-1]
    assert all(a[0] == b[0] and a[1] == pytest.approx(-b[1], abs=1e-12) for a, b in zip(lower, upper))
    assert -_slope(r1, rb, lead) == pytest.approx(math.tan(math.radians(w.axial_pressure_angle.value)), rel=1e-9)
    assert lower[-1][0] == pytest.approx(r1 + w.module.value)
    assert lower[0][0] == pytest.approx(w.root_d.value / 2 - 0.05)
    if pair is STEEP:
        assert rb > w.root_d.value / 2 and lower[1][0] == pytest.approx(rb)
        assert lower[0][1] == pytest.approx(lower[1][1])
    else:
        assert rb < w.root_d.value / 2 - 0.05
    assert {"flank_lo", "tip", "flank_hi", "foot"} <= set(w.profile().keys)


# --- fix round 1 ------------------------------------------------------------------------------------------------


def test_the_project_backlash_can_point_the_thread():
    """With no backlash given, the pointed-thread refusal reads the project's `[fits] gear_backlash`: 8 starts at
    45deg keep a 0.32mm tip unthinned, 0.22mm at the default 0.1mm, none at 0.4mm."""
    assert mech.WormPair(1.5 * mm, 8, 30, lead_angle=45 * deg)
    with using(Profile(gear_backlash=0.4 * mm)):
        with pytest.raises(GearError) as exc:
            mech.WormPair(1.5 * mm, 8, 30, lead_angle=45 * deg)
    assert "the worm's thread is pointed at its tip" in exc.value.message


@pytest.mark.parametrize("kwargs", [dict(worm_d=float("inf") * mm), dict(worm_d=float("nan") * mm),
                                    dict(lead_angle=float("nan") * deg)])
def test_a_non_finite_size_is_refused(kwargs):
    with pytest.raises(UnitError) as exc:
        mech.WormPair(1.5 * mm, 1, 30, **kwargs)
    assert "a finite" in exc.value.message, exc.value.message


def test_on_fdm_the_wheels_normal_module_is_the_one_noted():
    """The wheel's tooth is cut at the normal module m_x·cosγ: m_x 1.0 at 25deg is 0.906mm, under the FDM floor;
    one module check, its note naming the wheel's normal module."""
    with using(Profile(process="fdm")):
        [module] = [c for c in mech.WormPair(1.0 * mm, 4, 40, lead_angle=25 * deg).checks(process="fdm")
                    if c.label.endswith("module at least 1mm")]
        [fine] = [c for c in PAIR.checks(process="fdm") if c.label.endswith("module at least 1mm")]
    assert module.ok and module.note.startswith("warning: module") and "0.906" in module.note
    assert fine.ok and fine.note is None


def test_the_base_diameter():
    g, a = math.radians(PAIR.lead_angle.value), math.radians(20)
    assert PAIR.worm.base_d.value == pytest.approx(14 * math.cos(math.atan(math.tan(a) / math.sin(g))), rel=1e-12)


# --- G2a final fixes P5: the drive's envelope and the worm frame's axes (the after-probe's stuck points 2 and 4) ----


def test_the_tip_diameters_and_the_envelope_in_the_worm_frame():
    assert PAIR.worm_tip_d == PAIR.worm.tip_d and PAIR.worm_tip_d.value == pytest.approx(17.0)
    r2 = (45 + 2 * 1.5 * math.cos(math.radians(PAIR.lead_angle.value))) / 2  # the wheel's addendum is its normal module
    assert PAIR.wheel_tip_d == PAIR.wheel.tip_d and PAIR.wheel_tip_d.value == pytest.approx(2 * r2)
    env = PAIR.envelope(worm_length=30 * mm, wheel_width=8 * mm)
    a = PAIR.centre_distance.value
    assert {k: tuple(q.value for q in env["worm"][k]) for k in "uvn"} == \
        {"u": pytest.approx((-8.5, 8.5)), "v": pytest.approx((-8.5, 8.5)), "n": pytest.approx((-15.0, 15.0))}
    assert {k: tuple(q.value for q in env["wheel"][k]) for k in "uvn"} == \
        {"u": pytest.approx((a - r2, a + r2)), "v": pytest.approx((-4.0, 4.0)), "n": pytest.approx((-r2, r2))}
    built = evaluate(Drive())
    origin = built.children["worm"].to_world((0, 0, 0))
    axes = [tuple(b - o for b, o in zip(built.children["worm"].to_world(e), origin))
            for e in ((1, 0, 0), (0, 1, 0), (0, 0, 1))]
    # worm_frame(): at (centre_distance, 0, 0), u toward the wheel (-x), v +z (the wheel's axis), n +y (the worm's)
    assert origin == pytest.approx((a, 0.0, 0.0), abs=1e-9)
    assert axes == [pytest.approx((-1.0, 0.0, 0.0), abs=1e-9), pytest.approx((0.0, 0.0, 1.0), abs=1e-9),
                    pytest.approx((0.0, 1.0, 0.0), abs=1e-9)]
    for member, width in (("worm", 30.0), ("wheel", 8.0)):
        x0, y0, z0, x1, y1, z1 = bounds(built.children[member].shape)
        got = {"u": (a - x1, a - x0), "v": (z0, z1), "n": (y0, y1)}  # world to the worm frame, at=0deg
        for k in "uvn":
            lo, hi = (q.value for q in env[member][k])
            assert lo - 1e-4 <= got[k][0] <= lo + 0.3 and hi - 0.3 <= got[k][1] <= hi + 1e-4, (member, k, got[k])
