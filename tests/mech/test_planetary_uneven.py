"""`Planetary.of`: a set from three gears, its ring with teeth, a module and an angle of its own and its planets at uneven
places (the OH-58 helicopter's last stage, NASA NTRS 19880005842), and `Mesh` between spur gears of one base pitch."""
import math

import pytest

from aicad import Assembly, N, build, deg, m, mm, rpm
from aicad.errors import AicadError
from aicad.kits import mech

TOOTH = (2.868 * mm, 24.6 * deg)
RING_TOOTH = (2.77859 * mm, 20.2 * deg)  # one base pitch (published as 2.778mm)
SUN, PLANET = mech.GearSpec(27, *TOOTH), mech.GearSpec(35, *TOOTH)
RING = mech.GearSpec(99, *RING_TOOTH, internal=True, shift=0.6212)
STEPS = (31, 32, 31, 32)
GB = mech.Planetary.of(SUN, PLANET, RING, steps=STEPS, ring_wall=8 * mm)


def test_a_gear_written_at_another_angle_is_the_same_gear():
    exact = 2.868 * math.cos(math.radians(24.6)) / math.cos(math.radians(20.2)) * mm
    again = mech.GearSpec(35, exact, 20.2 * deg, shift=PLANET.shift_at(20.2 * deg))
    assert again.base_d.value == pytest.approx(PLANET.base_d.value)
    r = PLANET.pitch_d.value / 2
    # the tooth as thick at one circle, the backlash (at each one's own reference circle) aside
    spare = [g.backlash.value / g.pitch_d.value for g in (again, PLANET)]
    assert again.tooth_half_angle(r) + spare[0] == pytest.approx(PLANET.tooth_half_angle(r) + spare[1])
    assert PLANET.shift_at(24.6 * deg) == pytest.approx(PLANET.shift)


def test_a_mesh_of_two_modules_is_the_mesh_of_one():
    exact = mech.GearSpec(35, 2.868 * math.cos(math.radians(24.6)) / math.cos(math.radians(20.2)) * mm, 20.2 * deg,
                          shift=PLANET.shift_at(20.2 * deg))
    both, one = mech.Mesh(SUN, exact), mech.Mesh(SUN, PLANET)
    assert both.centre_distance.value == pytest.approx(one.centre_distance.value)
    assert both.working_pressure_angle.value == pytest.approx(24.6)
    with pytest.raises(AicadError, match="at module 2.77504mm"):
        mech.Mesh(SUN, mech.GearSpec(35, 2.778 * mm, 20 * deg))


def test_the_helicopters_set_is_kept_as_given():
    assert (GB.sun, GB.planet, GB.ring, GB.changes) == (SUN, PLANET, RING, ())
    assert GB.ratio == pytest.approx(4.667, abs=1e-3)
    assert GB.centre_distance.value == pytest.approx(88.9, abs=0.01)  # published
    assert GB.planet_ring.working_pressure_angle.value == pytest.approx(20.2, abs=0.05)
    places = [math.degrees(math.atan2(p.v.value, p.u.value)) % 360 for p in GB.planet_poses()]
    assert places == pytest.approx([0, 88.571, 180, 268.571], abs=1e-3)
    assert all(c.ok for c in GB.checks(process="none"))
    assert "31/32/31/32" in GB.summary


def test_an_even_set_is_the_one_from_counts():
    gb = mech.Planetary(sun=15, planet=18, ring=51, module=1 * mm, planets=3)
    same = mech.Planetary.of(gb.sun, gb.planet, gb.ring, planets=3)
    assert same.planet_poses(10 * deg) == gb.planet_poses(10 * deg) and same.steps == (22, 22, 22)


SMALL = mech.Planetary(sun=13, planet=14, ring=41, module=1 * mm, planets=3)
UNEVEN = mech.Planetary.of(SMALL.sun, SMALL.planet, SMALL.ring, steps=(13, 14, 13, 14))


class Stage(Assembly):
    def build(self):
        self.ring = mech.RingGear(UNEVEN.ring, 3 * mm, 50 * mm).at(UNEVEN.ring_pose())
        self.sun = mech.SpurGear(UNEVEN.sun, 3 * mm).at(UNEVEN.sun_pose())
        self.planets = mech.SpurGear(UNEVEN.planet, 3 * mm).at_each(UNEVEN.planet_poses())

    def checks(self):
        yield mech.turns_ok(self, UNEVEN, sun=self.sun, planets=self.planets, ring=self.ring, steps=4)


def test_an_uneven_set_built_turns_without_a_touch():
    """The helicopter's own set was swept so too (2026-12-26, clear at each step); its 99-tooth ring takes minutes."""
    (sweep,) = build(Stage(), level="heavy", only=["turns"]).checks
    assert sweep.status == "pass", sweep.message


def test_its_teeth_are_rated_each_at_its_own_circle():
    r = GB.rating(torque=300 * N * m, speed=1600 * rpm, width=25 * mm).ring_mesh
    ring_push = r.ft.value * math.cos(math.radians(20.2)) / math.cos(math.radians(24.6))
    factors = {name: value for name, value, _ in r.inputs}
    y_f, y_s = factors["Y_F, Y_S (b)"]
    load = factors["K_A"] * factors["K_gamma"] * factors["K_v"] * factors["K_Fbeta"] * factors["Y_B (a, b)"][1]
    assert r.bending_stress[1].value == pytest.approx(ring_push / 25 / 2.77859 * y_f * y_s * load, rel=0.003)


@pytest.mark.parametrize("given, words", [
    (dict(planets=4), r"steps=\(31, 32, 31, 32\)"), (dict(), "one of them"), (dict(planets=3, steps=(42, 42, 42)), "one"),
    (dict(steps=(31, 32, 31)), "add up to sun \\+ ring = 126"), (dict(planets=0), "at least 1"),
    (dict(steps=(20, 43, 20, 43)), "planets clash"), (dict(steps=STEPS, ring_wall=1), "ring_wall")])
def test_what_it_refuses(given, words):
    with pytest.raises(AicadError, match=words):
        mech.Planetary.of(SUN, PLANET, RING, **given)


def test_a_ring_that_does_not_meet_the_planets_names_the_shift_that_does():
    plain = mech.GearSpec(99, *RING_TOOTH, internal=True)
    with pytest.raises(AicadError, match="shift=0.6212"):
        mech.Planetary.of(SUN, PLANET, plain, steps=STEPS)
    with pytest.raises(AicadError, match="ring"):
        mech.Planetary.of(SUN, PLANET, PLANET, planets=4)
