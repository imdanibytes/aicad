"""A planetary stage's strength (`Planetary.rating`, `mech.PlanetaryRating`) and a ring pair's `mech.Rating`: the stage's
torque balance, a ring tooth's contact against Hertz's formula worked separately, its root stress against the strain
gauges on a real helicopter's ring, the thin rims, the two-way bending of the planets, the load sharing and the
refusals."""
import math

import pytest

from aicad import N, deg, m, mm, rpm
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.kits.mech import ball_bearing
from aicad.kits.mech.rating import rim_factor, ring_tooth_form, stress_correction
from aicad.kits.mech.tooth import ring_root_section

GB = mech.Planetary(sun=15, planet=18, ring=51, module=2 * mm, planets=3, ring_wall=8 * mm)
DUTY = dict(torque=30 * N * m, speed=1500 * rpm, width=20 * mm)
# the UH-60A's last stage (NASA, NTRS 19870012802, tables I and II)
SUN, PLANET = (mech.GearSpec(z, 2.87 * mm, 22.5 * deg) for z in (62, 83))
RING = mech.GearSpec(228, 2.87 * mm, 22.5 * deg, internal=True)
QUIET = dict(application=1, face_load=1, load_sharing=1)


def test_the_stage_is_in_balance():
    r = GB.rating(**DUTY)
    assert r.carrier_torque.value == pytest.approx(30 + r.ring_torque.value)  # what goes in and what holds the ring
    assert r.carrier_torque.value * r.carrier_speed.value == pytest.approx(30 * 1500)  # no loss counted
    assert r.sun_mesh.ft.value == pytest.approx(r.ring_mesh.ft.value, rel=1e-9)  # the planet turns freely
    assert r.sun_mesh.speed.value == pytest.approx(1500 * (1 - 1 / GB.ratio))  # teeth meet at the speed past the carrier
    pull = 2 * r.sun_mesh.ft.value  # both meshes push one planet the same way round
    assert r.planet_bearing_load.value == pytest.approx(pull, rel=0.05)
    hours = r.sun_mesh.life.value / 60
    assert r.sun_mesh.cycles[0] == pytest.approx(3 * r.sun_mesh.speed.value * hours)  # three planets a turn
    assert r.ring_mesh.cycles[1] == pytest.approx(3 * r.carrier_speed.value * hours)


def test_a_ring_pairs_contact_is_hertzs():
    """Two cylinders pressed together, one inside the other, at the pitch point: p = sqrt(F' E' / (2 pi R))."""
    r = mech.Rating(mech.Mesh(PLANET, RING), torque=100 * N * m, speed=1 * rpm, width=10 * mm, rim_b=30 * mm, **QUIET)
    rb1, rb2 = PLANET.radii()[1], RING.radii()[1]
    tan = math.tan(math.radians(r.mesh.working_pressure_angle.value))
    curve = 1 / (rb1 * tan) - 1 / (rb2 * tan)  # the ring's flank is hollow
    line = 100_000 / rb1 / 10
    e = 2 * 206000 / (1 - 0.3 ** 2) / 2
    hertz = math.sqrt(line * e / 2 * curve / math.pi)
    factors = dict((name, value) for name, value, _ in r.inputs)
    z = factors["Z_epsilon"] * math.sqrt(factors["K_v"])
    assert r.contact_stresses[1].value == pytest.approx(hertz * z, rel=0.003)
    assert r.contact_stresses[0].value == pytest.approx(hertz * z * factors["Z_B, Z_D"][0], rel=0.003)


def test_a_ring_tooths_root_stress_is_near_the_strain_gauges():
    """NASA's gauges read 410MPa at the ring's root fillets at full torque and its simulation 460MPa: five planets,
    51600N·m on the ring, 60.5mm wide. Its fillet is not published, so 0.38 x module stands in."""
    ft = 51_600_000 / RING.pitch_d.value * 2 / 5
    y_f, y_s = ring_tooth_form(RING, mech.Mesh(PLANET, RING).contact_ratio)
    assert 410 * 0.9 < ft / (60.5 * 2.87) * y_f * y_s < 460 * 1.1


def test_the_ring_section_is_on_its_drawn_fillet():
    for slope in (30, 45, 60):
        x, y, rho = ring_root_section(RING, math.radians(slope))
        _, _, tip, root = RING.radii()
        assert tip < math.hypot(x, y) < root and 0.37 * 2.87 < rho <= 0.38 * 2.87
    assert ring_root_section(RING, math.radians(90))[1] == pytest.approx(root * math.cos(math.pi / 228), rel=1e-3)
    assert stress_correction(2.0, 1.0, 1.0) == pytest.approx(1.46)  # q_s = 1: Y_S = 1.2 + 0.13 L


def test_a_thin_rim_raises_the_root_stress_and_too_thin_a_one_fails():
    thick, thin, foil = (GB.rating(**DUTY, ring_rim=rim * mm).ring_mesh for rim in (8, 4, 3))
    assert thin.bending_stress[1].value == pytest.approx(thick.bending_stress[1].value * 1.15 * math.log(8.324 / 2))
    assert thin.bending_stress[0] == thick.bending_stress[0]  # the planet's own is as it was
    rims = [next(c for c in r.checks() if "51T rim" in c.label) for r in (thick, thin, foil)]
    assert [c.ok for c in rims] == [True, True, False]
    assert "3.5mm" in rims[2].fix
    assert rim_factor(PLANET, 0.6 * 2.25 * 2.87)[0] == pytest.approx(1.6 * math.log(2.242 / 0.6))


def test_the_planets_bend_both_ways():
    r = GB.rating(**DUTY).sun_mesh
    alone = mech.Rating(GB.sun_planet, torque=10 * N * m, speed=r.speed, width=20 * mm)
    assert alone.ft == r.ft
    assert r.bending_safety[0] == pytest.approx(alone.bending_safety[0])
    assert r.bending_safety[1] == pytest.approx(0.7 * alone.bending_safety[1])


def test_the_busiest_planet_carries_more_than_its_share():
    four = mech.Planetary(sun=18, planet=18, ring=54, module=2 * mm, planets=4, ring_wall=8 * mm)
    rated, even = four.rating(**DUTY), four.rating(**DUTY, load_sharing=1)
    assert rated.load_sharing == 1.2 and GB.rating(**DUTY).load_sharing == 1.0
    assert rated.ring_mesh.bending_stress[1].value == pytest.approx(1.2 * even.ring_mesh.bending_stress[1].value)
    assert rated.sun_mesh.contact_stress.value == pytest.approx(math.sqrt(1.2) * even.sun_mesh.contact_stress.value)
    assert rated.planet_bearing_load.value == pytest.approx(1.2 * even.planet_bearing_load.value)


def test_its_checks_name_both_meshes_and_fail_when_overloaded():
    checks = list(GB.rating(**DUTY, material="18CrNiMo7-6").checks("hoist"))
    assert all(c.ok for c in checks)
    assert {"hoist sun-planet: pitting", "hoist planet-ring: 51T root bending"} <= {c.label for c in checks}
    assert not all(c.ok for c in GB.rating(**{**DUTY, "torque": 900 * N * m}).checks())


def test_what_it_refuses():
    ring_pair = mech.Mesh(PLANET, RING)
    with pytest.raises(AicadError, match="rim_b"):
        mech.Rating(ring_pair, **DUTY)
    for wrong, words in (({"two_way": "c"}, "two_way"), ({"two_way": ("c",)}, "two_way"), ({"meets": (0, 1)}, "meets"),
                         ({"load_sharing": 0.5}, "load_sharing"), ({"rim_a": -1 * mm}, "rim_a")):
        with pytest.raises(AicadError, match=words):
            mech.Rating(ring_pair, rim_b=9 * mm, **wrong, **DUTY)
    for wrong, words in (({"material": ("42CrMo4", "42CrMo4")}, "three"), ({"efficiency": 0.9}, "efficiency")):
        with pytest.raises(AicadError, match=words):
            GB.rating(**wrong, **DUTY)
    sharp = mech.GearSpec(228, 2.87 * mm, 22.5 * deg, internal=True, root_fillet=0 * mm)
    with pytest.raises(AicadError, match="no root fillet"):
        mech.Rating(mech.Mesh(PLANET, sharp), rim_b=9 * mm, **DUTY)
    bearings = [(0 * mm, ball_bearing("6204")), (100 * mm, ball_bearing("6204"))]
    with pytest.raises(AicadError, match="planet_bearing_load"):
        mech.ShaftLoads(gears=[(GB.rating(**DUTY).ring_mesh, "a", 50 * mm, 0 * deg)], bearings=bearings,
                        speed=100 * rpm)
