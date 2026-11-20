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
        opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, process="fdm")
        got = [(g.sun.teeth, g.planet.teeth, g.ring.teeth, g.module.value) for g in opts]
        # 14/16/46 and 14/19/52 are equally far from 4.5 (-4.8%, +4.8%): the smaller rim ranks first (final fix I2)
        assert got == [(15, 18, 51, 1.0), (14, 16, 46, 1.0), (14, 19, 52, 1.0)]
        for gb in opts:
            assert abs(gb.ratio - 4.5) / 4.5 <= 0.05 and gb.rim_d <= 60 * mm
            assert all(c.ok for c in gb.checks(process="fdm")), [c.label for c in gb.checks(process="fdm") if not c.ok]
    assert "sun 15, planet 18 ×3, ring 51, module 1mm: 4.4:1 (-2.2% of 4.5)" in str(opts[0])


def test_explain_lists_the_rejected_sets_with_their_reasons():
    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, explain=True, process="none")
    why = {(r.sun, r.planet, r.ring, r.module.value): r.reason for r in opts.rejected}
    assert "top land" in why[(12, 15, 42, 1.0)]
    assert "wider than fits_in 60mm" in why[(12, 15, 42, 1.25)]
    assert "is not whole" in why[(10, 12, 34, 1.0)]
    assert "rejected:" in str(opts)
    assert mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, process="none").rejected == ()


def test_no_survivor_is_bad_gear_naming_the_nearest():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary.options(ratio=4.5, planets=3, fits_in=30 * mm, process="none")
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
        repairs = next(c for c in gb.checks(process="fdm") if "repairs" in c.label)
    assert repairs.ok and "sun 11 -> 12" in repairs.note


def test_counts_too_far_off_are_refused_with_nearby_sets():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary(sun=12, planet=15, ring=50, module=1.2 * mm, planets=3)
    assert "nearest valid" in exc.value.message and "sun 12, planet 15 ×3, ring 42" in exc.value.message


def test_planets_that_clash_are_refused():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary(sun=12, planet=30, ring=72, module=1 * mm, planets=4)
    assert "planets clash" in exc.value.message and "3 planets" in exc.value.message
    nearest = exc.value.message.split("nearest valid: ", 1)[1]
    assert "×3" in nearest and "×4" not in nearest  # searched at the planet count it suggests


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
    return next(c for c in mesh.pair_checks(process="none") if "involute interference" in c.label)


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
    tip = next(c for c in gb.checks(process="none") if "involute interference" in c.label)  # an agent reading only the checks
    assert tip.ok and tip.note == f"ring addendum cut to {gb.ring.addendum:.2f} (internal interference)"
    assert all(c.ok for c in gb.checks(process="none")), [c.label for c in gb.checks(process="none") if not c.ok]


def test_a_ring_that_clears_at_full_addendum_keeps_it():
    gb = mech.Planetary(sun=12, planet=15, ring=42, module=1.2 * mm, planets=3)
    assert gb.ring.addendum == 1.0 and "ring addendum" not in gb.summary and _ring_tip(gb).ok
    assert next(c for c in gb.checks(process="none") if "involute interference" in c.label).note is None


def test_a_ring_that_needs_an_addendum_under_the_floor_is_skipped(monkeypatch):
    """No auto-shift set within reach needs the ring's addendum under 0.6 (the lowest found is about 0.83), so the
    floor is raised here to see the skip: 15/18/51 clears only at 0.91."""
    monkeypatch.setattr(planetary, "RING_ADDENDUM_FLOOR", 0.95)
    opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, explain=True, process="none")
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
    check = next(c for c in gb.checks(process="none") if "planet-ring: contact ratio" in c.label)
    assert check.measured == pytest.approx(gb.planet_ring.contact_ratio, abs=1e-3)
    assert "1.79 planet-ring" in gb.summary


def test_a_contact_failure_after_the_cut_names_the_cut(monkeypatch):
    """No real set fails contact after the cut, so the minimum is raised to 1.8 to see the branch: 15/18/51's cut
    ring (0.91) gives the planet-ring pair 1.79."""
    monkeypatch.setattr(planetary, "CONTACT_MIN", 1.8)
    gb = mech.Planetary(sun=15, planet=18, ring=51, module=1 * mm, planets=3)
    assert gb._fault(None, 0 * mm, False, (False, False, False)) == ("planet-ring contact ratio 1.79 is under 1.8 (ring addendum 0.91, cut "
                                              "for internal interference)")


def test_a_min_top_land_under_the_fdm_nozzle_is_refused():
    with using(Profile(process="fdm")):
        with pytest.raises(mech.GearError) as exc:
            mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, min_top_land=0.3 * mm, process="fdm")
        assert len(mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, min_top_land=0.4 * mm, process="fdm")) == 3
    assert exc.value.message == ("min_top_land 0.3mm is under the FDM nozzle 0.4mm, which sets the floor for printed "
                                 "teeth; set a smaller [fdm] nozzle in project.toml to go lower")
    assert exc.value.source.startswith(__file__)
    assert len(mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, min_top_land=0.3 * mm, process="none")) > 3  # not FDM


def test_a_tooth_with_no_land_is_called_pointed():
    with using(Profile(gear_backlash=0.3 * mm)):
        opts = mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, min_top_land=0 * mm, explain=True, process="none")
    why = {(r.sun, r.planet, r.ring, r.module.value): r.reason for r in opts.rejected}
    assert why[(9, 12, 33, 1.0)] == "the sun's teeth are pointed after the 0.3mm backlash (no top land)"


# The poses built. A ring costs about 5.5s to evaluate, so one assembly stacks the three cranks along the axis
# (`n`) inside one tall ring: each crank's sun and planets in their own layer, built once for the module. The
# ring's addendum is cut (0.91), so the cut ring is built too.
GB = mech.Planetary(sun=15, planet=18, ring=51, module=1 * mm, planets=3)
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
    assert GB.ring.addendum < 1.0
    gap = GB.sun_planet.flank_gap.value
    for i in range(3):
        assert distance(train, f"sun{k}", f"planets{k}[{i}]") == pytest.approx(gap, abs=0.02)
        assert distance(train, f"planets{k}[{i}]", "ring") == pytest.approx(gap, abs=0.02)


def test_options_without_fits_in_rank_a_small_set_first():
    """G1 final fix I2: after the ratio error and the module, the smaller rim ranks first, so without fits_in [0] is
    the 12/15/42 class of set, not the largest that keeps the ratio (sun 60, rim 430mm before the fix); and the
    suns stop at SUN_LAST, 40 teeth (T5a: the search took 3.2s to 60)."""
    opts = mech.Planetary.options(ratio=4.5, planets=3, process="none")
    best = opts[0]
    assert (best.sun.teeth, best.planet.teeth, best.ring.teeth) == (12, 15, 42), best.summary
    assert best.rim_d < 100 * mm and best.ratio == 4.5
    assert max(gb.sun.teeth for gb in opts) <= planetary.SUN_LAST == 40
    exact = [gb for gb in opts if gb.ratio == 4.5 and gb.module == best.module]
    assert [gb.rim_d.value for gb in exact] == sorted(gb.rim_d.value for gb in exact)


def test_a_refusals_nearest_sets_reach_past_the_sun_cap():
    """_nearest searches round the given sun, past SUN_LAST: a 50-tooth sun's refusal names sets of about 50."""
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary(sun=50, planet=20, ring=95, module=1 * mm, planets=3)
    assert "nearest valid: sun 49, planet 20 ×3, ring 89" in exc.value.message


def test_the_ring_addendum_cut_comes_from_the_mesh():
    """G1 final fix M4: one source of truth. Mesh.addendum_for_tip() is the ring addendum whose tip passes through
    the pinion's interference point; the ring tip check's fix names it, and Planetary cuts to it less the margin, in
    0.01 steps."""
    gb = mech.Planetary(sun=15, planet=18, ring=51, module=1 * mm, planets=3)
    reach = gb.planet_ring.addendum_for_tip()
    assert gb.ring.addendum == math.floor((reach - planetary.RING_ADDENDUM_MARGIN) * 100 + 1e-9) / 100
    at = mech.GearSpec(51, 1 * mm, internal=True, shift=gb.ring.shift, addendum=reach)
    assert _ring_tip(mech.Mesh(gb.planet, at)).ok
    over = mech.GearSpec(51, 1 * mm, internal=True, shift=gb.ring.shift, addendum=reach + 0.001)
    check = _ring_tip(mech.Mesh(gb.planet, over))
    assert not check.ok and f"addendum <= {math.floor(reach * 1000) / 1000:.3f}" in check.fix
    with pytest.raises(mech.GearError):
        gb.sun_planet.addendum_for_tip()  # an external pair has no ring


def test_a_no_survivor_refusal_on_top_land_names_a_larger_module_less_backlash_or_a_smaller_nozzle():
    """G1 final N2: when the nearest sets fail on top land, a smaller module would shrink the lands further: the
    advice is a wider fits_in (room for a larger module), less backlash or a smaller nozzle."""
    with using(Profile(process="fdm", gear_backlash=0.2 * mm, sections={"fdm": {"nozzle": 0.6 * mm}})):
        with pytest.raises(mech.GearError) as exc:
            mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, process="fdm")
    message = exc.value.message
    assert "top land" in message and "smaller module" not in message, message
    assert "wider fits_in" in message and "larger module" in message
    assert "less backlash ([fits] gear_backlash" in message and "smaller [fdm] nozzle" in message
    with pytest.raises(mech.GearError) as exc:  # a min_top_land given: lower it, not the nozzle
        mech.Planetary.options(ratio=4.5, planets=3, fits_in=60 * mm, min_top_land=0.6 * mm, process="none")
    assert "smaller min_top_land" in exc.value.message and "nozzle" not in exc.value.message, exc.value.message


def test_a_no_survivor_refusal_on_the_envelope_keeps_a_smaller_module():
    with pytest.raises(mech.GearError) as exc:
        mech.Planetary.options(ratio=4.5, planets=3, fits_in=30 * mm, process="none")
    assert "a smaller module" in exc.value.message and "top land" not in exc.value.message, exc.value.message
