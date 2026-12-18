"""Property-based fuzz of `mech.Rating` and `mech.ShaftLoads` (the helical reducer): over random helical pairs (teeth,
module, helix angle, hand), torques, speeds and widths,

- the contact stress goes as the root of the torque and the root bending as the torque (the factors don't depend on
  it), the forces as the torque;
- ISO 6336-2's single pair factors Z_B and Z_D are never under 1, are 1 at an overlap ratio of 1 or more, and fall
  linearly to it from the spur pair's;
- a shaft carrying one gear between its bearings is in equilibrium: the two radial reactions add up to at least the
  gear's radial-plane load and the sum of their moments balances it; the thrust is the gear's axial force, on one
  bearing, and turning the shaft the other way sends it to the other bearing.

`ci` runs a few examples; `--hypothesis-profile=fuzz` runs many."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import N, deg, m, mm, rpm
from aicad.kits import mech
from aicad.kits.mech import ball_bearing
from aicad.kits.mech.rating import single_pair_factors

pairs = st.builds(lambda z1, ratio, mod, helix, hand: (
    mech.GearSpec(z1, mod * mm, helix_angle=helix * deg, hand=hand),
    mech.GearSpec(int(z1 * ratio), mod * mm, helix_angle=helix * deg, hand="left" if hand == "right" else "right")),
    st.integers(18, 30), st.floats(1.5, 5), st.sampled_from([1.0, 1.5, 2.0, 3.0]), st.floats(8, 25),
    st.sampled_from(["right", "left"]))


@given(pairs, st.floats(1, 200), st.floats(1.5, 4), st.floats(100, 3000), st.floats(10, 40))
def test_stress_scales_with_torque(pair, torque, k, speed, width):
    mesh = mech.Mesh(*pair)
    a = mech.Rating(mesh, torque=torque * N * m, speed=speed * rpm, width=width * mm)
    b = mech.Rating(mesh, torque=k * torque * N * m, speed=speed * rpm, width=width * mm)
    assert b.ft.value == pytest.approx(k * a.ft.value)
    assert b.fa.value == pytest.approx(k * a.fa.value) and b.fr.value == pytest.approx(k * a.fr.value)
    assert b.contact_stress.value == pytest.approx(math.sqrt(k) * a.contact_stress.value)
    for sa, sb in zip(a.bending_stress, b.bending_stress):
        assert sb.value == pytest.approx(k * sa.value)
    assert all(math.isfinite(s) and s > 0 for s in (a.contact_safety, *a.bending_safety))


@given(st.integers(17, 40), st.floats(1.2, 6), st.floats(0, 0.6), st.floats(0, 2))
def test_single_pair_factors_are_bounded_and_interpolate(z1, ratio, shift, eps_b):
    p, g = mech.GearSpec(z1, 2 * mm, shift=shift), mech.GearSpec(int(z1 * ratio), 2 * mm)
    mesh = mech.Mesh(p, g)
    a_wt, eps = math.radians(mesh.working_pressure_angle.value), mesh.contact_ratio
    spur = single_pair_factors(p, g, a_wt, eps, 0.0)
    got = single_pair_factors(p, g, a_wt, eps, eps_b)
    assert all(math.isfinite(f) and f >= 1.0 for f in spur + got)
    e = min(eps_b, 1.0)
    for s0, s in zip(spur, got):
        assert s == pytest.approx(max(1.0, s0 - e * (s0 - 1)))
    if eps_b >= 1:
        assert got == (1.0, 1.0)


@given(pairs, st.floats(1, 100), st.floats(10, 90), st.floats(0, 360), st.sampled_from(["a", "b"]))
def test_a_shaft_is_in_equilibrium(pair, torque, z, toward, role):
    r = mech.Rating(mech.Mesh(*pair), torque=torque * N * m, speed=500 * rpm, width=20 * mm)
    bearings = [(0 * mm, ball_bearing("6205")), (100 * mm, ball_bearing("6205"))]
    ccw = mech.ShaftLoads(gears=[(r, role, z * mm, toward * deg)], bearings=bearings, speed=500 * rpm)
    cw = mech.ShaftLoads(gears=[(r, role, z * mm, toward * deg)], bearings=bearings, speed=500 * rpm, turning="cw")
    [((fx, fy, fz), _)] = ccw._forces()
    radial = math.hypot(fx, fy)
    (ra, aa), (rb, ab) = ccw.reactions
    assert ra.value + rb.value >= radial * (1 - 1e-9)
    assert abs(fz) == pytest.approx(r.fa.value) and aa.value + ab.value == pytest.approx(abs(fz))
    assert ccw.net_thrust.value == pytest.approx(-cw.net_thrust.value)
    if abs(fz) > 1e-9:
        assert ccw.thrust_on != cw.thrust_on
