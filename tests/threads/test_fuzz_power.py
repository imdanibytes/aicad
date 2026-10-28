"""Property-based fuzz of the power-screw equation (`aicad.thread.power`): over random threads, torques, frictions and
collars,

- the force goes as the torque (linear: twice the torque, twice the force);
- more friction, a larger collar or a coarser lead never gives more force;
- the torque the force needs, by Shigley's raising-torque form, is the torque given (the equation inverted).

`ci` runs a few examples; `--hypothesis-profile=fuzz` runs many."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import mm, thread
from aicad.core.units import Quantity
from aicad.thread.power import power_screw_force

specs = st.one_of(
    st.builds(lambda d, p: thread.trapezoidal(f"Tr{d}x{p}"), st.sampled_from([10, 12, 16, 20, 24, 32]),
              st.sampled_from([2, 3, 4])),
    st.sampled_from([thread.metric(f"M{d}") for d in (6, 8, 10, 12, 16, 20)]))
torques = st.floats(0.5, 200)
mus = st.floats(0.0, 0.4)
collars = st.one_of(st.none(), st.floats(5, 60))


@given(specs, torques, st.floats(1.01, 20), mus, collars)
def test_the_force_goes_as_the_torque(spec, t, k, mu, collar):
    c = None if collar is None else collar * mm
    a = thread.clamp_force(spec, torque=Quantity(t, "torque"), friction=mu, collar=c).value
    b = thread.clamp_force(spec, torque=Quantity(k * t, "torque"), friction=mu, collar=c).value
    assert b == pytest.approx(k * a, rel=1e-12)


@given(specs, torques, mus, st.floats(0.0, 0.2), collars, st.floats(0, 20))
def test_friction_and_collars_cost_force(spec, t, mu, more, collar, wider):
    torque = Quantity(t, "torque")
    base = thread.clamp_force(spec, torque=torque, friction=mu, collar=None if collar is None else collar * mm).value
    rough = thread.clamp_force(spec, torque=torque, friction=min(mu + more, 0.99),
                               collar=None if collar is None else collar * mm).value
    assert rough <= base * (1 + 1e-12)
    if collar is not None:
        wide = thread.clamp_force(spec, torque=torque, friction=mu, collar=(collar + wider) * mm).value
        assert wide <= base * (1 + 1e-12)
    coarse = thread.clamp_force(spec, torque=torque, friction=mu, collar=None if collar is None else collar * mm,
                                starts=2).value
    assert coarse <= base * (1 + 1e-12)


@given(st.floats(5, 60), st.floats(0.5, 12), st.floats(0, 30), st.floats(0.0, 0.3), st.floats(0, 40),
       st.floats(1, 50000))
def test_the_raising_torque_inverts(d2, lead, flank, mu, rc, force):
    """Shigley's raising torque, F d_m/2 (l + pi mu d_m sec a) / (pi d_m - mu l sec a) + F mu r_c, gives back the
    force (sec a on the flank's half-angle a: the normal-plane approximation tan(rho') = mu / cos a)."""
    sec = 1 / math.cos(math.radians(flank))
    if math.pi * d2 - mu * lead * sec <= 0:
        return
    t = force * d2 / 2 * (lead + math.pi * mu * d2 * sec) / (math.pi * d2 - mu * lead * sec) + force * mu * rc
    assert power_screw_force(t, d2, lead, flank, mu, rc, mu) == pytest.approx(force, rel=1e-9)
