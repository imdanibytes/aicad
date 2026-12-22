"""Mesh (G1 Task 4, spec §2.3): KHK's centre distances and working pressure
angles, the contact ratio, the flank gap, the phase formula verified on
built gears (the measured distance is the flank gap within 0.02mm), a
misphase that the distance sees, and the pair's checks."""
import math

import pytest

from aicad import Angle, Assembly, Pose, build, deg, mm
from aicad.errors import AicadError
from aicad.kits import mech
from tests.mech.gears import Gear, Ring, distance

A20 = math.radians(20)


def test_a_shifted_external_pair_follows_khk():
    """KHK's profile-shifted pair: m 3, z 12 and 24, x 0.6 and 0.36: aw 26.0886deg, a 56.4999mm."""
    m = mech.Mesh(mech.GearSpec(12, 3 * mm, shift=0.6), mech.GearSpec(24, 3 * mm, shift=0.36))
    assert m.working_pressure_angle.value == pytest.approx(26.0886, abs=1e-4)
    assert m.centre_distance.value == pytest.approx(56.4999, abs=1e-4)
    assert m.ratio == 2.0 and m.internal is False


def test_an_internal_pair_follows_khk():
    """KHK's internal pair: m 3, z 16 and 24, x 0 and 0.5: aw 31.0937deg, a 13.1683mm."""
    m = mech.Mesh(mech.GearSpec(16, 3 * mm, shift=0), mech.GearSpec(24, 3 * mm, shift=0.5, internal=True))
    assert m.internal is True
    assert m.working_pressure_angle.value == pytest.approx(31.0937, abs=1e-4)
    assert m.centre_distance.value == pytest.approx(13.1683, abs=1e-4)


def contact(ra1, rb1, ra2, rb2, a, aw, m, internal):
    sign = -1 if internal else 1
    return (math.sqrt(ra1 ** 2 - rb1 ** 2) + sign * math.sqrt(ra2 ** 2 - rb2 ** 2) - sign * a * math.sin(aw)) / (
        math.pi * m * math.cos(A20))


def test_the_contact_ratio_follows_the_textbook_forms():
    """The probe's set at module 1.2 with auto shifts: sun-planet about 1.34, planet-ring about 1.66 (IIT Kharagpur
    notes' form; the internal form with the ring's smaller tip)."""
    sun, planet = mech.GearSpec(12, 1.2 * mm), mech.GearSpec(15, 1.2 * mm)
    ring = mech.GearSpec(42, 1.2 * mm, internal=True, shift=sun.shift + 2 * planet.shift)
    for a, b, internal, want in ((sun, planet, False, 1.342), (planet, ring, True, 1.659)):
        m = mech.Mesh(a, b)
        (_, rb1, ra1, _), (_, rb2, ra2, _) = a.radii(), b.radii()
        aw = math.radians(m.working_pressure_angle.value)
        assert m.contact_ratio == pytest.approx(contact(ra1, rb1, ra2, rb2, m.centre_distance.value, aw, 1.2, internal))
        assert m.contact_ratio == pytest.approx(want, abs=2e-3)


def test_the_flank_gap_is_half_the_summed_backlash_along_the_normal():
    m = mech.Mesh(mech.GearSpec(20, 1.5 * mm, backlash=0.1 * mm), mech.GearSpec(30, 1.5 * mm, backlash=0.1 * mm))
    assert m.flank_gap.value == pytest.approx(0.1 * math.cos(A20))


@pytest.mark.parametrize("a, b, words", [
    (mech.GearSpec(20, 1.5 * mm), mech.GearSpec(30, 2 * mm), "different modules"),
    (mech.GearSpec(20, 1.5 * mm), mech.GearSpec(30, 1.5 * mm, pressure_angle=25 * deg), "pressure angle"),
    (mech.GearSpec(42, 1.5 * mm, internal=True), mech.GearSpec(18, 1.5 * mm), "ring as b"),
    (mech.GearSpec(30, 1.5 * mm), mech.GearSpec(28, 1.5 * mm, internal=True, shift=0.2), "more teeth"),
])
def test_pairs_that_cannot_mesh_are_bad_gear(a, b, words):
    with pytest.raises(mech.GearError) as exc:
        mech.Mesh(a, b)
    assert words in exc.value.message and exc.value.source.startswith(__file__)


class Pair(Assembly):
    a_spec: mech.GearSpec = mech.GearSpec(12, 1.5 * mm)
    b_spec: mech.GearSpec = mech.GearSpec(30, 1.5 * mm)
    direction: Angle = 0 * deg  # pose_b's at= (a part may not have a param named at)
    angle_a: Angle = 0 * deg
    misphase: Angle = 0 * deg

    def build(self):
        pose = mech.Mesh(self.a_spec, self.b_spec).pose_b(angle_a=self.angle_a, at=self.direction)
        self.a = Gear(spec=self.a_spec).at(0 * mm, 0 * mm, turn=self.angle_a)
        maker = Ring(spec=self.b_spec) if self.b_spec.internal else Gear(spec=self.b_spec)
        self.b = maker.at(Pose(pose.u, pose.v, pose.n, pose.turn + self.misphase))


PAIRS = [
    (mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm), 0 * deg, 0 * deg),
    (mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm), 37 * deg, 11 * deg),
    (mech.GearSpec(17, 2 * mm, shift=0.2), mech.GearSpec(23, 2 * mm, shift=0.1), 200 * deg, 4 * deg),
    (mech.GearSpec(18, 1.5 * mm), mech.GearSpec(42, 1.5 * mm, internal=True), 0 * deg, 0 * deg),
    (mech.GearSpec(14, 2 * mm), mech.GearSpec(40, 2 * mm, internal=True, shift=0.3), 125 * deg, 7 * deg),
]


@pytest.mark.parametrize("a, b, at, angle_a", PAIRS)
def test_pose_b_meshes_at_the_flank_gap(a, b, at, angle_a):
    result = build(Pair(a_spec=a, b_spec=b, direction=at, angle_a=angle_a))
    assert result.built is not None, str(result)
    assert distance(result, "a", "b") == pytest.approx(mech.Mesh(a, b).flank_gap.value, abs=0.02)


def test_a_small_misphase_closes_one_flank_by_rb_times_the_angle():
    a, b = mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm)
    gap = mech.Mesh(a, b).flank_gap.value
    rb = b.radii()[1]
    got = distance(build(Pair(a_spec=a, b_spec=b, misphase=0.2 * deg)), "a", "b")
    assert got == pytest.approx(gap - rb * math.radians(0.2), abs=0.005)


def test_half_a_pitch_off_puts_tooth_on_tooth():
    a, b = mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm)
    assert distance(build(Pair(a_spec=a, b_spec=b, misphase=6 * deg)), "a", "b") == pytest.approx(0.0, abs=1e-6)


def test_the_pairs_checks():
    sun, planet = mech.GearSpec(12, 1.2 * mm), mech.GearSpec(15, 1.2 * mm)
    low = mech.Mesh(planet, mech.GearSpec(42, 1.2 * mm, internal=True))  # ring shift 0 under the planet's 0.12
    by = {c.label.split(": ", 1)[1]: c for c in low.pair_checks(process="none")}
    assert not by["ring shift at least the mate's"].ok and by["ring shift at least the mate's"].fix
    tight = mech.Mesh(sun, planet)
    contact = next(c for c in tight.pair_checks(process="none") if "contact ratio" in c.label)
    assert contact.ok and contact.note is None
    unshifted = mech.Mesh(mech.GearSpec(18, 1 * mm), mech.GearSpec(34, 1 * mm, internal=True))
    rule = next(c for c in unshifted.pair_checks(process="none") if "above 34 teeth" in c.label)
    assert not rule.ok and "35" in rule.fix


def _named(mesh, words, process="none"):
    return next(c for c in mesh.pair_checks(process=process) if words in c.label)


def test_an_internal_pairs_ring_tip_must_clear_the_pinions_interference_point():
    """g1-carry (Task 3 review): the coaxial set's planet 15 and ring 45 at m2 (x 0.123 and 0.369): the ring's tip,
    43.736mm, is inside where the line of action touches the planet's base circle, 43.835mm. KHK's involute
    interference condition, z1/z2 >= 1 - tan a_a2 / tan a_w, judges every pair the same way."""
    planet = mech.GearSpec(15, 2 * mm, backlash=0 * mm)
    ring = mech.GearSpec(45, 2 * mm, internal=True, shift=3 * planet.shift, backlash=0 * mm)
    check = _named(mech.Mesh(planet, ring), "involute interference")
    assert not check.ok and check.measured.value == pytest.approx(43.736, abs=1e-3)
    assert "43.835" in check.expected
    assert "ring addendum (addendum <= 0.950" in check.fix and "ring shift >= 0.497" in check.fix
    for fixed in (mech.GearSpec(45, 2 * mm, internal=True, shift=ring.shift, addendum=0.95),
                  mech.GearSpec(45, 2 * mm, internal=True, shift=0.497)):
        assert _named(mech.Mesh(planet, fixed), "involute interference").ok
    for a, b in ((planet, ring), (mech.GearSpec(20, 1 * mm), mech.GearSpec(40, 1 * mm, internal=True)),
                 (mech.GearSpec(12, 1 * mm), mech.GearSpec(40, 1 * mm, internal=True)),
                 (mech.GearSpec(16, 3 * mm, shift=0), mech.GearSpec(24, 3 * mm, shift=0.5, internal=True))):
        m = mech.Mesh(a, b)
        (_, rb2, ra2, _), aw = b.radii(), math.radians(m.working_pressure_angle.value)
        khk = a.teeth / b.teeth >= 1 - math.tan(math.acos(rb2 / ra2)) / math.tan(aw)
        assert _named(m, "involute interference").ok is khk


def test_each_gears_involute_must_reach_the_mates_contact():
    """g1-carry (Task 3 re-review): the flank start (where the involute begins above the root fillet) against the
    start of the active profile. 70T at default fillets inside a ring of z+18 starts its involute above where the
    ring's tip first touches it; 60T m1 with a 0.505mm fillet does inside 78T where the default fillet does not; an
    external pair fails as a long-addendum mate reaches low. Each fix, applied, passes."""
    zero = 0 * mm

    def check(a, b, gear):
        return _named(mech.Mesh(a, b), f"{gear.label}'s involute reaches")

    pinion, ring = mech.GearSpec(70, 1 * mm, backlash=zero), mech.GearSpec(88, 1 * mm, internal=True, backlash=zero)
    c = check(pinion, ring, pinion)
    assert not c.ok and c.measured.value > float(c.expected.split()[1].removesuffix("mm"))
    assert "root_fillet <= 0.377mm on 70T m1mm" in c.fix and "more shift on 88T m1mm internal" in c.fix
    assert check(mech.GearSpec(70, 1 * mm, backlash=zero, root_fillet=0.377 * mm), ring, pinion).ok
    assert check(pinion, ring.with_shift(0.02), pinion).ok
    assert check(pinion, ring, ring).ok

    ring78 = mech.GearSpec(78, 1 * mm, internal=True, backlash=zero)
    assert check(mech.GearSpec(60, 1 * mm, backlash=zero), ring78, mech.GearSpec(60, 1 * mm, backlash=zero)).ok
    big = mech.GearSpec(60, 1 * mm, backlash=zero, root_fillet=0.505 * mm)
    assert not check(big, ring78, big).ok

    gear = mech.GearSpec(60, 1 * mm, backlash=zero, root_fillet=0.45 * mm)
    mate = mech.GearSpec(60, 1 * mm, backlash=zero, addendum=1.2, dedendum=1.45)
    c = check(gear, mate, gear)
    assert not c.ok and "root_fillet <= 0.447mm" in c.fix
    assert check(mech.GearSpec(60, 1 * mm, backlash=zero, root_fillet=0.447 * mm), mate, gear).ok


def test_a_rings_involute_must_reach_as_deep_as_the_pinions_tip():
    """A long-addendum pinion (1.25) reaches past where a ring's default fillet ends its involute; the fix's fillet
    passes."""
    zero = 0 * mm
    pinion = mech.GearSpec(20, 1 * mm, addendum=1.25, dedendum=1.5, backlash=zero)
    ring = mech.GearSpec(40, 1 * mm, internal=True, shift=0.3, backlash=zero)
    assert _named(mech.Mesh(mech.GearSpec(20, 1 * mm, backlash=zero), ring), "internal's involute reaches").ok
    c = _named(mech.Mesh(pinion, ring), "internal's involute reaches")
    assert not c.ok and c.expected.startswith(">= ") and "root_fillet <= 0.217mm on 40T m1mm internal" in c.fix
    fixed = mech.GearSpec(40, 1 * mm, internal=True, shift=0.3, backlash=zero, root_fillet=0.217 * mm)
    assert _named(mech.Mesh(pinion, fixed), "internal's involute reaches").ok


def test_a_fillet_too_big_to_draw_fails_the_check_with_the_sketchs_refusal():
    pinion = mech.GearSpec(20, 1 * mm)
    ring = mech.GearSpec(40, 1 * mm, internal=True, shift=0.3, root_fillet=0.4 * mm, backlash=0 * mm)
    c = _named(mech.Mesh(pinion, ring), "internal's involute reaches")
    assert not c.ok and "does not fit" in c.fix


@pytest.mark.parametrize("spec", [mech.GearSpec(60, 1 * mm), mech.GearSpec(12, 1.5 * mm),
                                  mech.GearSpec(42, 1.5 * mm, internal=True)])
def test_flank_start_is_where_the_sketchs_involute_spline_begins(spec):
    """`flank_start` reads the sketch's own fillet solve: the flank spline's end nearest the root (an external
    gear's first point, a ring's last) is at that radius."""
    path = (mech.ring_sketch if spec.internal else mech.gear_sketch)(spec)
    points = next(e for e in path.dims["segments"] if e[0] == "flank_0_cw")[2]
    end = points[-1] if spec.internal else points[0]
    assert math.hypot(*end) == pytest.approx(mech.flank_start(spec).value, abs=1e-9)


@pytest.mark.parametrize("a, b, words", [
    (mech.GearSpec(20, 1.5 * mm), "30T", "takes a GearSpec"),
    (mech.GearSpec(42, 1.5 * mm, internal=True), mech.GearSpec(48, 1.5 * mm, internal=True), "two internal gears"),
    (mech.GearSpec(40, 1.5 * mm, shift=-1.0), mech.GearSpec(40, 1.5 * mm, shift=-1.0), "no working pressure angle"),
])
def test_more_pairs_that_cannot_mesh(a, b, words):
    with pytest.raises(mech.GearError) as exc:
        mech.Mesh(a, b)
    assert words in exc.value.message


def test_planar_motion_takes_one_pose_to_another():
    """Turn about the origin, then shift: pose_b at two crank angles of a, the motion that carries b between."""
    mesh = mech.Mesh(mech.GearSpec(12, 1.5 * mm), mech.GearSpec(30, 1.5 * mm))
    p0, p1 = mesh.pose_b(at=0 * deg), mesh.pose_b(angle_a=30 * deg, at=40 * deg)
    turn, du, dv = mech.planar_motion(p0, p1)
    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    u, v = p0.u.value, p0.v.value
    assert (c * u - s * v + du, s * u + c * v + dv) == pytest.approx((p1.u.value, p1.v.value))
    assert (p0.turn.value + turn) % 360 == pytest.approx(p1.turn.value % 360)


@pytest.mark.parametrize("a, b, gear_fix, mate_fix", [
    (mech.GearSpec(12, 1 * mm, shift=0.24), mech.GearSpec(100, 1 * mm), "shift >= 0.25 on 12T",
     "shift >= 0.02 on 100T"),
    (mech.GearSpec(14, 1 * mm, shift=0.12), mech.GearSpec(80, 1 * mm, shift=-0.6), "shift >= 0.20 on 14T",
     "shift >= -0.12 on 80T"),
])
def test_a_mates_tip_past_the_interference_point_fails_with_computed_shifts(a, b, gear_fix, mate_fix):
    """An external mate's tip passing the small gear's interference point: no fillet helps. The fix names the least
    shift on the small gear, and the least raise of the mate's (it lowers the contact's start: the centre distance
    grows faster than the tip); each, applied, passes."""
    c = _named(mech.Mesh(a, b), f"{a.label}'s involute reaches")
    assert not c.ok and c.measured.value < 0 and "root_fillet" not in c.fix
    assert gear_fix in c.fix and mate_fix in c.fix
    up = float(gear_fix.split()[2])
    mate_up = float(mate_fix.split()[2])
    assert _named(mech.Mesh(a.with_shift(up), b), f"{a.label}'s involute reaches").ok
    assert _named(mech.Mesh(a, b.with_shift(mate_up)), f"{a.label}'s involute reaches").ok
    assert not _named(mech.Mesh(a.with_shift(up - 0.01), b), f"{a.label}'s involute reaches").ok


def test_the_contact_ratio_is_clipped_at_the_interference_point():
    """18/42 m1.5 unshifted: the ring's tip is inside the pinion's interference point, so contact starts there, not
    at the ring's tip (2.096 unclipped)."""
    a, b = mech.GearSpec(18, 1.5 * mm), mech.GearSpec(42, 1.5 * mm, internal=True)
    m = mech.Mesh(a, b)
    (_, rb1, ra1, _), (_, rb2, ra2, _) = a.radii(), b.radii()
    aw, line = math.radians(m.working_pressure_angle.value), m.centre_distance.value
    line *= math.sin(aw)
    s1, s2 = math.sqrt(ra1 ** 2 - rb1 ** 2), math.sqrt(ra2 ** 2 - rb2 ** 2)
    assert s2 < line and not _named(m, "involute interference").ok
    assert contact(ra1, rb1, ra2, rb2, m.centre_distance.value, aw, 1.5, True) == pytest.approx(2.096, abs=1e-3)
    assert m.contact_ratio == pytest.approx(s1 / (math.pi * 1.5 * math.cos(A20)))
    assert m.contact_ratio == pytest.approx(1.808, abs=1e-3)


def test_a_mate_shift_that_fails_the_mates_own_checks_is_not_proposed():
    """120T m1 against a 120T addendum-1.24 mate: on FDM, the mate's top land fails before any shift clears the
    flank start (0.9 already does), so only the fillet is proposed; with no process, 1.00 passes the mate's
    checks and is proposed."""
    from aicad.profile import Profile, using

    gear, mate = mech.GearSpec(120, 1 * mm), mech.GearSpec(120, 1 * mm, addendum=1.24, dedendum=1.5)
    with using(Profile(process="fdm")):
        c = _named(mech.Mesh(gear, mate), "involute reaches", "fdm")
        assert not c.ok and c.fix.startswith("root_fillet <=") and "shift" not in c.fix
        assert not all(x.ok for x in mate.with_shift(0.9).checks(process="fdm"))
    c = _named(mech.Mesh(gear, mate), "involute reaches")
    assert "shift >= 1.00" in c.fix and all(x.ok for x in mate.with_shift(1.0).checks(process="none"))


def test_a_module_worked_out_from_a_pitch_diameter_meshes_with_the_one_it_came_from():
    """48 teeth of 2.7mm, over 48 again, is 2.7mm less a rounding: the same module (#72)."""
    a = mech.GearSpec(48, 2.7 * mm)
    b = mech.GearSpec(85, a.pitch_d / 48)
    assert b.module.value != a.module.value
    assert mech.Mesh(a, b).centre_distance.value == pytest.approx(2.7 * (48 + 85) / 2)
    with pytest.raises(AicadError, match="different modules"):
        mech.Mesh(a, mech.GearSpec(85, 2.701 * mm))
