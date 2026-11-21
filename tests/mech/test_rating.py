"""`mech.Rating`, `mech.ShaftLoads` and the keys (the helical reducer, `examples/reducer`): the mesh forces' closed forms,
ISO 6336's factors against their textbook values, the refusals, a shaft's statics (equilibrium, which bearing takes
the thrust), the ball bearing's equivalent load and life, and DIN 6885's keys."""
import math

import pytest

from aicad import N, deg, m, mm, rpm
from aicad.errors import AicadError
from aicad.kits import mech
from aicad.kits.mech.rating import HOUR, dynamic_factor, equivalent_load, tooth_form
from aicad.kits.mech import ball_bearing

P = mech.GearSpec(19, 2 * mm, helix_angle=15 * deg, hand="left")
G = mech.GearSpec(67, 2 * mm, helix_angle=15 * deg, hand="right")


def _rating(torque=17.0, width=26, mesh=None, **kw):
    return mech.Rating(mesh or mech.Mesh(P, G), torque=torque * N * m, speed=400 * rpm, width=width * mm, **kw)


def test_the_mesh_forces_are_the_closed_forms():
    r = _rating()
    d1 = P.pitch_d.value
    ft = 2 * 17000 / d1
    assert r.ft.value == pytest.approx(ft)
    assert r.fa.value == pytest.approx(ft * math.tan(math.radians(15)))
    assert r.fr.value == pytest.approx(ft * math.tan(math.radians(mech.Mesh(P, G).working_pressure_angle.value)))
    assert r.torque_b.to(N * m) == pytest.approx(17 * 67 / 19 * 0.98)
    assert r.speed_b.value == pytest.approx(400 * 19 / 67)


def test_the_factors_are_the_textbook_ones():
    spur = mech.Mesh(mech.GearSpec(20, 2 * mm), mech.GearSpec(40, 2 * mm))
    r = _rating(mesh=spur, width=20)
    inputs = dict((k, v) for k, v, _ in r.inputs)
    assert inputs["Z_E"] == pytest.approx(189.8, abs=0.1)
    assert inputs["Z_H"] == pytest.approx(2.495, abs=0.002)  # 20deg spur, unshifted
    assert inputs["Z_beta"] == 1.0
    y_f, y_s = inputs["Y_F, Y_S (a)"]
    assert 1.5 < y_f < 1.9 and 1.6 < y_s < 2.0  # ISO 6336-3 z=20, x=0 at the outer point of single contact
    assert 2.7 < y_f * y_s < 3.2


def test_tooth_form_falls_with_more_teeth():
    forms = []
    for z in (17, 25, 40, 80):
        g = mech.GearSpec(z, 1 * mm)
        _, _, ra, _ = g.radii()
        forms.append(tooth_form(z, 0.0, math.radians(20), 0.0, g.pitch_d.value, 2 * ra, 1.0, 1.25, 0.38, 1.6)[0])
    assert forms == sorted(forms, reverse=True)


def test_dynamic_factor_grows_with_speed_and_coarser_gears():
    assert dynamic_factor(1, 8) < dynamic_factor(10, 8)
    assert dynamic_factor(5, 10) < dynamic_factor(5, 6)
    assert dynamic_factor(0, 8) == pytest.approx(1.0)


def test_stresses_scale_with_torque():
    a, b = _rating(10), _rating(40)
    assert b.contact_stress.value == pytest.approx(2 * a.contact_stress.value)  # sqrt(4)
    assert b.bending_stress[0].value == pytest.approx(4 * a.bending_stress[0].value)


def test_the_checks_pass_and_fail():
    names = {c.name: c.ok for c in _rating().checks()}
    assert all(names.values()) and len(names) == 4
    over = {c.name: c.ok for c in _rating(torque=400).checks()}
    assert not over["19/67T m2: pitting"]
    narrow = [c for c in _rating(width=8).checks() if c.name.endswith("overlap ratio")]
    assert narrow[0].ok and "warning" in narrow[0].note


@pytest.mark.parametrize("bad", [
    dict(torque=-1 * N * m), dict(material="cheese"), dict(accuracy=4), dict(efficiency=1.2), dict(application=0.5)])
def test_it_refuses_bad_inputs(bad):
    kw = dict(torque=10 * N * m, speed=400 * rpm, width=20 * mm) | bad
    with pytest.raises(AicadError):
        mech.Rating(mech.Mesh(P, G), **kw)


def test_it_refuses_a_rack():
    rack = mech.Mesh(mech.GearSpec(20, 2 * mm), mech.RackSpec.of(mech.GearSpec(20, 2 * mm)))
    with pytest.raises(AicadError, match="rack"):
        mech.Rating(rack, torque=1 * N * m, speed=100 * rpm, width=10 * mm)


def _shaft(**kw):
    r = _rating()
    args = dict(gears=[(r, "a", 30 * mm, 0 * deg)], bearings=[(0 * mm, ball_bearing("6204")),
                                                             (100 * mm, ball_bearing("6204"))],
                speed=400 * rpm)
    return r, mech.ShaftLoads(**(args | kw))


def test_a_shaft_is_in_equilibrium():
    r, sh = _shaft()
    (fa_r, _), (fb_r, _) = sh.reactions
    load = math.hypot(r.ft.value, r.fr.value)
    assert fa_r.value + fb_r.value >= load - 1e-6
    # the gear's load splits by the lever, 70/30; the axial force's moment at the pitch radius shifts it a little
    assert fa_r.value == pytest.approx(0.7 * load, rel=0.1) and fb_r.value == pytest.approx(0.3 * load, rel=0.25)
    assert abs(sh.net_thrust.value) == pytest.approx(r.fa.value)


def test_cross_located_thrust_goes_to_the_bearing_it_points_at():
    _, ccw = _shaft()
    _, cw = _shaft(turning="cw")
    assert ccw.net_thrust.value == pytest.approx(-cw.net_thrust.value)
    assert ccw.thrust_on != cw.thrust_on
    _, fixed = _shaft(thrust=1)
    assert fixed.thrust_on == 1 and fixed.reactions[0][1].value == 0


def test_a_shaft_refuses_a_bearing_without_ratings():
    with pytest.raises(AicadError, match="load ratings"):
        _shaft(bearings=[(0 * mm, ball_bearing("608")), (100 * mm, ball_bearing("608"))])


def test_equivalent_load():
    assert equivalent_load(1000, 0, 6550) == (1000, 0.19, 0.0)
    p, e, y = equivalent_load(1000, 100, 6550)  # Fa/Fr 0.1 under e
    assert p == 1000
    p, e, y = equivalent_load(1000, 600, 6550)  # Fa/C0 0.092: e about 0.285, Y about 1.52
    assert 0.28 < e < 0.30 and 1.45 < y < 1.55 and p == pytest.approx(560 + y * 600)


def test_l10_life_is_the_cube_law():
    _, sh = _shaft()
    [(p, l10, _), _] = sh.lives()
    c = ball_bearing("6204").dynamic_load.value
    assert l10 == pytest.approx((c / p) ** 3 * 1e6 / (60 * 400))
    checks = list(sh.checks(life=20000 * HOUR))
    assert len(checks) == 4 and all(c.ok for c in checks)


def test_parallel_keys():
    assert mech.parallel_key(12 * mm).name == "4x4"
    assert mech.parallel_key(25 * mm).name == "8x7"
    assert mech.parallel_key(30 * mm).name == "8x7" and mech.parallel_key(30.1 * mm).name == "10x8"
    with pytest.raises(AicadError):
        mech.parallel_key(80 * mm)
    [ok] = mech.key_checks(25 * mm, 60 * N * m, 30 * mm)
    assert ok.ok  # 2*60000/(25*3*30) = 53MPa
    [cast] = mech.key_checks(25 * mm, 60 * N * m, 30 * mm, hub="cast iron")
    assert not cast.ok


def test_the_deep_groove_bearings_have_load_ratings():
    b = ball_bearing("6204-2RS")
    assert b.bore.value == 20 and b.dynamic_load.value == pytest.approx(13500)
    assert ball_bearing("6205").static_load.value == pytest.approx(7800)
