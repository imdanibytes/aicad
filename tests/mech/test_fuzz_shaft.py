"""Property-based fuzz of a shaft read from the model and its beam (loads from the model, plan rev 2 item 6): over
random helical gears, places, frames and loads,

- the beam is in equilibrium: the gears' forces and the bearings' reactions add to nothing, so do their moments,
  and the moment past the shaft's far end is nothing;
- `Shaft.of` reads what the typed form takes, for any frame of the train, link direction, input turn, gear place
  (either way up on its shaft) and bearing places:
  each gear's middle along the shaft and its direction to its mate, the bearings' places, the
  turning sense, and so the same reactions;
- the deflections and slopes go as the load (a linear beam), the twist as the torque;
- DIN 743's fatigue safety at a notch is never above the line to yield's (sigma_FK / (1 + sigma_mv/sigma_a)) nor
  above the mean-stress line's, and it falls as the steady torque on it grows; a compressive axial mean never
  reads worse than none.

`ci` runs a few examples; `--hypothesis-profile=fuzz` runs many."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import N, deg, m, mm, rpm
from aicad.kits import mech
from aicad.kits.mech import ball_bearing
from aicad.kits.mech.shaft_strength import SHAFT_STEELS, gamma_f, k1, k2, mean_stresses, notch_safety, roughness
from tests.mech.shaft_rig import MESH, rig

helical = st.builds(lambda z1, ratio, mod, helix, hand: mech.Mesh(
    mech.GearSpec(z1, mod * mm, helix_angle=helix * deg, hand=hand),
    mech.GearSpec(int(z1 * ratio), mod * mm, helix_angle=helix * deg, hand="left" if hand == "right" else "right")),
    st.integers(18, 30), st.floats(1.5, 4), st.sampled_from([1.5, 2.0, 3.0]), st.floats(0, 25),
    st.sampled_from(["right", "left"]))
gear = st.tuples(st.sampled_from(["a", "b"]), st.floats(10, 90), st.floats(0, 360))


def _shaft(meshes, gears, torque, thrust="cross", turning="ccw"):
    made = []
    for mesh, (role, z, toward) in zip(meshes, gears):
        r = mech.Rating(mesh, torque=torque * N * m, speed=500 * rpm, width=20 * mm)
        made.append((r, role, z * mm, toward * deg))
    return mech.ShaftLoads(gears=made, speed=500 * rpm, turning=turning, thrust=thrust,
                      bearings=[(0 * mm, ball_bearing("6206")), (100 * mm, ball_bearing("6206"))],
                      steps=[(-10 * mm, 40 * mm, 30 * mm), (40 * mm, 120 * mm, 35 * mm)], coupling=110 * mm)


@given(st.lists(helical, min_size=1, max_size=2), st.lists(gear, min_size=2, max_size=2), st.floats(1, 200),
       st.sampled_from(["cross", 0, 1]), st.sampled_from(["ccw", "cw"]))
def test_the_beam_is_in_equilibrium(meshes, gears, torque, thrust, turning):
    shaft = _shaft(meshes, gears, torque, thrust, turning)
    beam = shaft.beam()
    f = [sum(force[k] for force, _ in beam.forces) for k in range(3)]
    scale = max(abs(c) for force, _ in beam.forces for c in force)
    assert f == pytest.approx([0, 0, 0], abs=1e-9 * scale)
    moment = [0.0, 0.0]
    for (fx, fy, fz), (px, py, pz) in beam.forces:
        moment[0] += py * fz - pz * fy
        moment[1] += pz * fx - px * fz
    assert moment == pytest.approx([0, 0], abs=1e-9 * scale * 200)
    mx, my, t, n = beam.at(1000.0)  # past the far end: every load on the near side
    assert (mx, my, n) == pytest.approx((0, 0, 0), abs=1e-9 * scale * 200) and t == pytest.approx(0, abs=1e-6 * scale)


normals = st.sampled_from(["+x", "-x", "+y", "-y", "+z", "-z", (1, 1, 0), (0.3, -0.5, 0.8)])


@given(normals, st.floats(-180, 180), st.floats(0, 360), st.floats(-90, 90), st.floats(0, 30), st.floats(0, 30),
       st.floats(-40, -20), st.floats(30, 46), st.floats(12, 26), st.floats(12, 26), st.booleans(), st.booleans(),
       st.booleans())
def test_shaft_of_reads_what_the_typed_form_takes(normal, turn, link_at, input_turn, n_gear, n_wheel, b0, b1,
                                                  wp, wg, wheel_side, flip_p, flip_g):
    r = rig(normal=normal, at=(3.0, -4.0, 20.0), turn=turn, link_at=link_at, input_turn=input_turn, n_gear=n_gear,
            n_wheel=n_wheel, bearings=(b0, b1), wheel_bearings=(b0, b1), width_p=wp, width_g=wg, flip_pinion=flip_p,
            flip_wheel=flip_g)
    rating = mech.Rating(MESH, torque=20 * N * m, speed=500 * rpm, width=min(wp, wg) * mm)
    shaft, bearings = (r.shaft_g, [r.bearing_g0, r.bearing_g1]) if wheel_side else (r.shaft_p,
                                                                                     [r.bearing_p0, r.bearing_p1])
    read = mech.ShaftLoads.of(r, shaft, train=r.train(), ratings=[rating], bearings=bearings)
    poses = r.train().poses(input_turn * deg)
    # by hand: both faces start on the train's n 0, the gear n along its shaft: the overlap's middle n + w/2; the
    # mate in the link's direction (the wheel's back toward the pinion), less the shaft's own turn; a gear flipped on
    # its shaft spans the same face and turns with the shaft
    if wheel_side:
        z, toward, role, turning = n_wheel + min(wp, wg) / 2, link_at + 180 - poses[r.wheel].turn.value, "b", "cw"
    else:
        z, toward, role, turning = n_gear + min(wp, wg) / 2, link_at - input_turn, "a", "ccw"
    typed = mech.ShaftLoads(gears=[(rating, role, z * mm, toward * deg)], speed=read.speed, turning=turning,
                       bearings=[((b + 7) * mm, ball_bearing("6204")) for b in (b0, b1)])
    [g] = read.gears
    assert g.role == role and g.z == pytest.approx(z, abs=1e-6)
    assert math.cos(g.toward - math.radians(toward)) == pytest.approx(1, abs=1e-9)
    assert [zz for zz, _ in read.bearings] == pytest.approx([b0 + 7, b1 + 7], abs=1e-6)
    assert read.turning == turning
    for (a, b), (c, d) in zip(read.reactions, typed.reactions):
        assert a.value == pytest.approx(c.value, rel=1e-6, abs=1e-6) and b.value == pytest.approx(d.value, abs=1e-6)


@given(st.lists(helical, min_size=1, max_size=2), st.lists(gear, min_size=2, max_size=2), st.floats(1, 100),
       st.floats(1.5, 5))
def test_deflection_goes_as_the_load(meshes, gears, torque, k):
    a = _shaft(meshes, gears, torque).stiffness()
    b = _shaft(meshes, gears, k * torque).stiffness()
    for (_, sa), (_, sb) in zip(a["bearings"], b["bearings"]):
        assert sb == pytest.approx(k * sa, rel=1e-9, abs=1e-15)
    for (_, _, wa, sa), (_, _, wb, sb) in zip(a["gears"], b["gears"]):
        assert wb == pytest.approx(k * wa, rel=1e-9, abs=1e-15) and sb == pytest.approx(k * sa, rel=1e-9, abs=1e-15)
    assert b["twist"][0] == pytest.approx(k * a["twist"][0], rel=1e-9, abs=1e-15)


@given(st.floats(10, 60), st.floats(1.0, 3.0), st.floats(100, 1e6), st.floats(0, 3e6), st.floats(1.0, 3.0),
       st.sampled_from(sorted(SHAFT_STEELS)))
def test_din_743_fatigue_never_passes_either_line(d, beta, bending, torque, k, steel_name):
    steel = SHAFT_STEELS[steel_name]

    def at(t):
        return notch_safety("shoulder", 0, d, "x", (beta, beta, beta), steel, d, 6.3, bending, t, 0,
                            application=1.0, peak=1.0, reversing=False)

    got = at(torque)
    k1m, k1e = k1(d)
    rm_d, re_d = k1m * steel.tensile, k1e * steel.yield_strength
    s_wk = 0.5 * rm_d / (beta / k2(d) + 1 / roughness(6.3, rm_d)[0] - 1)
    psi = s_wk / (2 * rm_d - s_wk)
    s_fk = 1.2 * gamma_f("shoulder", beta) * re_d
    sigma_a = bending / (math.pi * d ** 3 / 32)
    ratio = math.sqrt(3) * torque / (math.pi * d ** 3 / 16) / sigma_a
    assert got.fatigue <= s_wk / (1 + psi * ratio) / sigma_a * (1 + 1e-9)
    assert got.fatigue <= s_fk / (1 + ratio) / sigma_a * (1 + 1e-9)
    assert at(k * torque).fatigue <= got.fatigue * (1 + 1e-9)


@given(st.floats(-500, 500), st.floats(0, 500), st.floats(1e3, 1e6), st.floats(0, 1e6), st.floats(1e3, 1e5))
def test_din_743_mean_stresses_and_compression(s_m, t_m, bending, torque, axial):
    mv, tmv = mean_stresses(s_m, t_m)
    assert mv >= 0 and tmv == pytest.approx(mv / math.sqrt(3))
    assert mv <= math.sqrt(s_m ** 2 + 3 * t_m ** 2) * (1 + 1e-9)  # compression never raises the mean
    steel = SHAFT_STEELS["42CrMo4"]

    def at(n):
        return notch_safety("shoulder", 0, 25, "x", (1.6, 1.6, 1.3), steel, 25, 6.3, bending, torque, n,
                            application=1.0, peak=1.0, reversing=False).fatigue

    assert at(-axial) >= at(0.0) * (1 - 1e-9) >= at(axial) * (1 - 1e-9)
