"""Planetary (G1 Task 5, spec §2.4): options() on the probe's brief, ranked and
explained; explicit counts validated, repaired and refused with nearby sets;
poses from Willis's equation; and the poses built: every planet meshes the
sun and the ring at the flank gap at any crank. The expected sets were
computed for this plan from the formulas; if the code disagrees, find out
why before changing the test."""
import math

import pytest

from aicad import Assembly, build, deg, mm
from aicad.kits import mech
from aicad.kits.mech import planetary
from aicad.profile import Profile, using
from tests.mech.gears import Gear, Ring, distance


def test_options_for_the_probe_brief_are_ranked_valid_sets():
    with using(Profile(process="fdm")):
        opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm)
        got = [(g.sun.teeth, g.planet.teeth, g.ring.teeth, g.module.value) for g in opts]
        assert got == [(15, 18, 51, 1.0), (14, 19, 52, 1.0), (14, 16, 46, 1.0)]
        for gb in opts:
            assert abs(gb.ratio - 4.5) / 4.5 <= 0.05 and gb.rim_d <= 60 * mm
            assert all(c.ok for c in gb.checks()), [c.label for c in gb.checks() if not c.ok]
    assert "sun 15, planet 18 ×3, ring 51, module 1mm: 4.4:1 (-2.2% of 4.5)" in str(opts[0])


def test_explain_lists_the_rejected_sets_with_their_reasons():
    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, explain=True)
    why = {(r.sun, r.planet, r.ring, r.module.value): r.reason for r in opts.rejected}
    assert "top land" in why[(12, 15, 42, 1.0)]
    assert "wider than fits_in 60mm" in why[(12, 15, 42, 1.25)]
    assert "is not whole" in why[(10, 12, 34, 1.0)]
    assert "rejected:" in str(opts)
    assert mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm).rejected == ()


def test_no_survivor_is_bad_gear_naming_the_nearest():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary.options(ratio=4.5, planets=3, fits_in=30 * mm)
    assert "fits_in 30mm" in exc.value.message and "widen" in exc.value.message
    assert exc.value.source.startswith(__file__)


def test_explicit_counts_are_validated_and_shifted():
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.2 * mm, planets=3)
    assert gb.changes == ()
    assert gb.ring.internal and gb.ring.shift == pytest.approx(gb.sun.shift + 2 * gb.planet.shift)
    assert gb.ratio == pytest.approx(4.5) and gb.mesh_period.value == pytest.approx(360 / 42)
    assert gb.sun_planet.centre_distance.value == pytest.approx(gb.planet_ring.centre_distance.value, abs=1e-9)
    assert gb.centre_distance.value == pytest.approx(16.66, abs=5e-3)  # the research's 16.66mm


def test_a_ring_off_by_one_is_repaired_and_said():
    gb = mech.Planetary(sun=12, planet=15, ring=41, module=1.2 * mm, planets=3)
    assert gb.ring.teeth == 42
    assert gb.changes == ("ring 41 -> 42 so ring = sun + 2·planet (the planets reach both)",)


def test_an_assembly_fault_is_repaired_by_the_nearest_sun():
    gb = mech.Planetary(sun=11, planet=15, ring=41, module=1.2 * mm, planets=3)
    assert (gb.sun.teeth, gb.ring.teeth) == (12, 42)
    assert gb.changes == ("sun 11 -> 12 and ring 41 -> 42 so (sun + ring)/3 is whole",)
    with using(Profile(process="fdm")):
        repairs = next(c for c in gb.checks() if "repairs" in c.label)
    assert repairs.ok and "sun 11 -> 12" in repairs.note


def test_counts_too_far_off_are_refused_with_nearby_sets():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary(sun=12, planet=15, ring=50, module=1.2 * mm, planets=3)
    assert "nearest valid" in exc.value.message and "sun 12, planet 15 ×3, ring 42" in exc.value.message


def test_planets_that_clash_are_refused():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary(sun=12, planet=30, ring=72, module=1 * mm, planets=4)
    assert "planets clash" in exc.value.message and "3 planets" in exc.value.message


def test_the_poses_follow_willis():
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.2 * mm, planets=3)
    c = 5.0
    turned = gb.sun_pose(c * deg).turn.value - gb.sun_pose(0 * deg).turn.value
    assert math.remainder(turned - c * 4.5, 360) == pytest.approx(0, abs=1e-9)  # the sun turns ratio times the carrier
    p0, p1 = gb.planet_poses(0 * deg)[0], gb.planet_poses(c * deg)[0]
    assert math.degrees(math.atan2(p1.v.value, p1.u.value)) == pytest.approx(c)  # the planets ride the carrier
    assert math.remainder(p1.turn.value - p0.turn.value - c * (1 - 42 / 15), 360) == pytest.approx(0, abs=1e-9)
    assert gb.carrier_pose(c * deg).turn.value == pytest.approx(c) and gb.ring_pose().turn.value == 0
    assert gb.sun_pose(0 * deg, n=-3 * mm).n == -3 * mm


def _ring_tip(gb_or_mesh):
    mesh = getattr(gb_or_mesh, "planet_ring", gb_or_mesh)
    return next(c for c in mesh.pair_checks() if "involute interference" in c.label)


def test_the_ring_addendum_is_cut_to_clear_involute_interference():
    """The controller's decision after Task 4: the auto-shift coaxial set sun 15, planet 15, ring 45 at module 2
    fails the ring-tip check at addendum 1.0; Planetary cuts the ring's addendum to the largest that passes (a
    small margin kept; the floor 0.6), keeps x_r = x_s + 2x_p, and says so in the summary, not as a repair."""
    sun, planet = mech.GearSpec(15, 2 * mm), mech.GearSpec(15, 2 * mm)
    full = mech.GearSpec(45, 2 * mm, internal=True, shift=sun.shift + 2 * planet.shift)
    assert not _ring_tip(mech.Mesh(planet, full)).ok
    gb = mech.Planetary(sun=15, planet=15, ring=45, module=2 * mm, planets=3)
    assert 0.6 <= gb.ring.addendum < 1.0 and gb.ring.shift == pytest.approx(gb.sun.shift + 2 * gb.planet.shift)
    assert _ring_tip(gb).ok and gb.changes == ()
    more = mech.GearSpec(45, 2 * mm, internal=True, shift=gb.ring.shift, addendum=gb.ring.addendum + 0.02)
    assert not _ring_tip(mech.Mesh(gb.planet, more)).ok  # the largest, within the margin
    assert f"ring addendum {gb.ring.addendum:.2f} (internal interference)" in gb.summary
    assert all(c.ok for c in gb.checks()), [c.label for c in gb.checks() if not c.ok]


def test_a_ring_that_clears_at_full_addendum_keeps_it():
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.2 * mm, planets=3)
    assert gb.ring.addendum == 1.0 and "ring addendum" not in gb.summary and _ring_tip(gb).ok


def test_a_ring_that_needs_an_addendum_under_the_floor_is_skipped(monkeypatch):
    """No auto-shift set within reach needs the ring's addendum under 0.6 (the lowest found is about 0.83), so the
    floor is raised here to see the skip: 15/18/51 clears only at 0.91."""
    monkeypatch.setattr(planetary, "RING_ADDENDUM_FLOOR", 0.95)
    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, explain=True)
    why = {(r.sun, r.planet, r.ring, r.module.value): r.reason for r in opts.rejected}
    assert "interference point" in why[(15, 18, 51, 1.0)] and "addendum 0.91, under 0.95" in why[(15, 18, 51, 1.0)]
    assert all(gb.ring.addendum >= 0.95 for gb in opts)


def test_the_contact_ratio_is_judged_after_the_addendum_cut():
    """15/18/51 at module 1: the ring's addendum cut to 0.91 drops the planet-ring contact ratio to 1.79 (1.81 uncut,
    clipped where the uncut tip passes the interference point; 1.92 unclipped); the set's contact ratio, its check
    and its summary all read the cut ring."""
    gb = mech.Planetary(sun=15, planet=18, ring=51, module=1 * mm, planets=3)
    full = mech.GearSpec(51, 1 * mm, internal=True, shift=gb.ring.shift)
    assert gb.ring.addendum == pytest.approx(0.91)
    assert mech.Mesh(gb.planet, full).contact_ratio == pytest.approx(1.81, abs=5e-3)
    assert gb.planet_ring.contact_ratio == pytest.approx(1.79, abs=5e-3)
    check = next(c for c in gb.checks() if "planet-ring: contact ratio" in c.label)
    assert check.measured == pytest.approx(gb.planet_ring.contact_ratio, abs=1e-3)
    assert "1.79 planet-ring" in gb.summary


# The poses built. A ring costs about 5.5s to evaluate, so one assembly stacks the three cranks along the axis
# (`n`) inside one tall ring: each crank's sun and planets in their own layer, built once for the module.
GB = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)
CRANKS = (0 * deg, 3 * deg, 47 * deg)
LAYER = 6 * mm  # gears 5mm wide, 1mm apart


class Train(Assembly):
    def build(self):
        self.ring = Ring(spec=GB.ring, width=len(CRANKS) * LAYER).at(GB.ring_pose())
        self.sun0 = Gear(spec=GB.sun).at(GB.sun_pose(CRANKS[0], n=0 * LAYER))
        self.planets0 = Gear(spec=GB.planet).at_each(GB.planet_poses(CRANKS[0], n=0 * LAYER))
        self.sun1 = Gear(spec=GB.sun).at(GB.sun_pose(CRANKS[1], n=1 * LAYER))
        self.planets1 = Gear(spec=GB.planet).at_each(GB.planet_poses(CRANKS[1], n=1 * LAYER))
        self.sun2 = Gear(spec=GB.sun).at(GB.sun_pose(CRANKS[2], n=2 * LAYER))
        self.planets2 = Gear(spec=GB.planet).at_each(GB.planet_poses(CRANKS[2], n=2 * LAYER))


@pytest.fixture(scope="module")
def train():
    result = build(Train())
    assert result.built is not None, str(result)
    return result


@pytest.mark.parametrize("k", range(len(CRANKS)), ids=[str(c) for c in CRANKS])
def test_every_planet_meshes_the_sun_and_the_ring_at_any_crank(train, k):
    gap = GB.sun_planet.flank_gap.value
    for i in range(3):
        assert distance(train, f"sun{k}", f"planets{k}[{i}]") == pytest.approx(gap, abs=0.02)
        assert distance(train, f"planets{k}[{i}]", "ring") == pytest.approx(gap, abs=0.02)
