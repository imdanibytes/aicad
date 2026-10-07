"""meshes and turns (G1 Task 6, spec §2.6): a good planetary passes gb.checks(),
meshes and turns, the sweep measuring the flank gap at every step; a sweep
over two mesh periods repeats the first period's distances (the period
claim); a misphased planet fails meshes (gear-mesh-gap) and turns
(gear-interference) at the first crank, naming it."""
import pytest

from aicad import Angle, Assembly, Pose, build, deg, mm
from aicad.checks import RigidSweep
from aicad.errors import AicadError
from aicad.kernel.measure import sweep_samples
from aicad.kits import mech
from tests.mech.gears import Gear, Ring

GB = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3)


class Train(Assembly):
    crank: Angle = 0 * deg
    misphase: Angle = 0 * deg  # planets[1] turned this far off its pose

    def build(self):
        poses = GB.planet_poses(self.crank)
        p = poses[1]
        poses[1] = Pose(p.u, p.v, p.n, p.turn + self.misphase)
        self.sun = Gear(spec=GB.sun).at(GB.sun_pose(self.crank))
        self.planets = Gear(spec=GB.planet).at_each(poses)
        self.ring = Ring(spec=GB.ring).at(GB.ring_pose())

    def checks(self):
        yield from GB.checks()
        yield mech.meshes(self.sun, self.planets, GB.sun_planet)
        yield mech.meshes(self.planets, self.ring, GB.planet_ring)
        yield mech.turns(self, GB, sun=self.sun, planets=self.planets, ring=self.ring, steps=5)


@pytest.fixture(scope="module")
def good():
    return build(Train(crank=2 * deg))


def test_a_good_planetary_passes_every_check(good):
    assert good.ok, str(good)
    names = [c.name for c in good.checks]
    assert "meshes(sun, planets)" in names and "meshes(planets, ring)" in names
    assert "turns(sun, planets, ring)" in names


def test_turns_starts_at_the_built_crank_and_sees_the_flank_gap_throughout(good):
    sweep = next(d for d in good.built.part.checks() if isinstance(d, RigidSweep))
    assert [label for label, _ in sweep.steps][:2] == ["crank 2deg", f"crank {2 + 360 / 42 / 5:g}deg"]
    samples = sweep_samples(good.built, sweep)
    assert len(samples) == 5 * 6
    for s in samples:
        assert s.distance == pytest.approx(GB.sun_planet.flank_gap.value, abs=0.02), s


def test_one_mesh_period_covers_every_phase(good):
    part = good.built.part
    sweep = mech.turns(part, GB, sun=part.sun, planets=part.planets, ring=part.ring, steps=10,
                       over=2 * GB.mesh_period)
    samples = sweep_samples(good.built, sweep)
    per_step = 6
    for k in range(5):
        for j in range(per_step):
            first, second = samples[k * per_step + j], samples[(k + 5) * per_step + j]
            assert (first.a, first.b) == (second.a, second.b)
            assert second.distance == pytest.approx(first.distance, abs=1e-5), (first, second)


def test_a_misphased_planet_fails_meshes_and_turns_naming_it():
    result = build(Train(misphase=180 / 15 * deg))
    gap = next(c for c in result.checks if c.name == "meshes(sun, planets)")
    assert gap.status == "fail" and gap.code == "gear-mesh-gap"
    assert "train.planets[1]" in gap.message and "train.planets[0]" not in gap.message
    sweep = next(c for c in result.checks if c.name == "turns(sun, planets, ring)")
    assert sweep.status == "fail" and sweep.code == "gear-interference"
    assert sweep.message.startswith("at crank 0deg, train.sun and train.planets[1] touch or overlap")


def test_turns_refuses_planets_that_are_not_the_pattern():
    class Bad(Train):
        def checks(self):
            yield mech.turns(self, GB, sun=self.sun, planets=self.sun, ring=self.ring)

    [failed] = [c for c in build(Bad()).checks if c.status == "fail"]
    assert failed.code == "bad-check-args" and "gb.planet_poses" in failed.message


def test_a_zero_backlash_train_touches_within_the_slack_and_turns():
    """G1 carry (Task 3 review): at zero backlash the flanks touch, the splines overlapping by about 3µm; turns
    forgives a touch that a 0.02mm shift along the line of centres parts, and meshes reads 0mm against a 0mm gap."""
    tight = mech.Planetary(sun=12, planet=15, ring=42, module=1.5 * mm, planets=3, backlash=0 * mm)

    class Tight(Assembly):
        def build(self):
            self.sun = Gear(spec=tight.sun).at(tight.sun_pose())
            self.planets = Gear(spec=tight.planet).at_each(tight.planet_poses())
            self.ring = Ring(spec=tight.ring).at(tight.ring_pose())

        def checks(self):
            yield mech.meshes(self.sun, self.planets, tight.sun_planet)
            yield mech.meshes(self.planets, self.ring, tight.planet_ring)
            yield mech.turns(self, tight, sun=self.sun, planets=self.planets, ring=self.ring, steps=2)

    result = build(Tight())
    assert result.ok, str(result)
    sweep = next(c for c in result.checks if c.name.startswith("turns"))
    assert "parted by a 0.02mm shift" in sweep.message


def test_turns_takes_an_explicit_crank_and_span(good):
    part = good.built.part
    sweep = mech.turns(part, GB, sun=part.sun, planets=part.planets, ring=part.ring, crank=10 * deg, steps=2,
                       over=4 * deg)
    assert [label for label, _ in sweep.steps] == ["crank 10deg", "crank 12deg"]
    assert sweep.label == "turns(sun, planets, ring)" and sweep.code == "gear-interference"
    sun_motion = sweep.steps[1][1][0][1]
    assert sun_motion[0] == pytest.approx(2 * GB.ratio)  # the sun turns ratio x the carrier


@pytest.mark.parametrize("kwargs, words", [
    ({"steps": 0}, "turns steps"), ({"steps": 2.5}, "turns steps"), ({"steps": True}, "turns steps"),
    ({"crank": 3 * mm}, "turns crank"), ({"over": 0 * deg}, "turns over"), ({"over": 5}, "turns over"),
])
def test_turns_refuses_bad_arguments_at_the_users_line(good, kwargs, words):
    part = good.built.part
    with pytest.raises(AicadError) as err:
        mech.turns(part, GB, sun=part.sun, planets=part.planets, ring=part.ring, **kwargs)
    assert err.value.code == "bad-check-args" and words in err.value.message
    assert err.value.source and "test_turns.py" in err.value.source


def test_meshes_and_turns_refuse_what_is_not_a_mesh_or_planetary(good):
    part = good.built.part
    with pytest.raises(mech.GearError, match="gb.sun_planet"):
        mech.meshes(part.sun, part.planets, GB)
    with pytest.raises(mech.GearError, match="mech.Planetary"):
        mech.turns(part, GB.sun_planet, sun=part.sun, planets=part.planets, ring=part.ring)
    with pytest.raises(AicadError) as err:
        mech.meshes(part.sun, part.planets, GB.sun_planet, tol=0 * mm)
    assert err.value.code == "bad-check-args"
    with pytest.raises(AicadError) as err:
        mech.meshes("sun", part.planets, GB.sun_planet)
    assert err.value.code == "not-a-child"
