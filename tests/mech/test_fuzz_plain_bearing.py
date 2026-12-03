"""Fuzzing plain bearings (`aicad.kits.mech.plain_bearing`) over random sizes, fits, speeds and loads:

- the oil clearance never falls as the journal's deviations fall or the bore's rise (looser fits), and its spread is
  the two diameters' tolerances and twice the wall's;
- Sommerfeld's number rises with the speed and falls with the clearance; the short bearing's eccentricity answers
  its S back, and falls as S rises;
- the least film is over 0 and at most half the diametral clearance;
- the end float's spread is the space's tolerance and every stack item's."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.core.iso286 import Tolerance
from aicad.core.units import N, mm, rpm
from aicad.kits import mech
from aicad.kits.mech import plain_bearing as P

ds = st.floats(min_value=10.0, max_value=300.0, allow_nan=False)
ratios = st.floats(min_value=0.2, max_value=1.5, allow_nan=False)
clearances = st.floats(min_value=0.0003, max_value=0.003, allow_nan=False)  # of d, diametral
viscosities = st.floats(min_value=0.002, max_value=0.2, allow_nan=False)
speeds = st.floats(min_value=10.0, max_value=20000.0, allow_nan=False)
loads = st.floats(min_value=1.0, max_value=200000.0, allow_nan=False)
dev = st.floats(min_value=-0.05, max_value=0.05, allow_nan=False)
width = st.floats(min_value=0.0, max_value=0.03, allow_nan=False)
grow = st.floats(min_value=0.0, max_value=0.02, allow_nan=False)


def _bearing(journal, housing, wall=(-0.01, -0.015)):
    shell = mech.BearingShellSpec(50 * mm, 25 * mm, 2 * mm, wall_tol=Tolerance(wall[0] * mm, wall[1] * mm))
    return mech.PlainBearing(shell, journal=Tolerance.shaft(journal[0] * mm, journal[1] * mm),
                             housing=Tolerance.hole(housing[0] * mm, housing[1] * mm), load=1000 * N, speed=1000 * rpm,
                             viscosity=0.02)


@given(dev, width, dev, width, grow, grow)
def test_clearance_is_monotonic_in_the_fit(j, jw, h, hw, looser_j, looser_h):
    journal, housing = (j, j - jw), (h + hw, h)
    base = _bearing(journal, housing).clearance_range
    loose = _bearing((journal[0] - looser_j, journal[1] - looser_j),
                     (housing[0] + looser_h, housing[1] + looser_h)).clearance_range
    assert loose[0] >= base[0] - 1e-6 and loose[1] >= base[1] - 1e-6
    assert abs((base[1] - base[0]) - (jw + hw + 2 * 0.005)) < 1e-5


@given(ds, ratios, clearances, viscosities, speeds, loads, st.floats(min_value=1.01, max_value=10.0))
def test_sommerfeld_rises_with_speed_and_falls_with_clearance(d, ld, c, mu, n, w, k):
    f = P.film(d, d * ld, c * d, mu, n, w)
    faster = P.film(d, d * ld, c * d, mu, n * k, w)
    looser = P.film(d, d * ld, c * d * k, mu, n, w)
    assert faster.s > f.s and looser.s < f.s
    assert faster.e <= f.e + 1e-9  # more S, a more centred journal


@given(ds, ratios, clearances, viscosities, speeds, loads)
def test_the_least_film_is_within_half_the_clearance(d, ld, c, mu, n, w):
    f = P.film(d, d * ld, c * d, mu, n, w)
    assert 0 < f.h_min <= c * d / 2
    assert 0 < f.e < 1
    if 1e-6 < f.e < 1 - 1e-6:
        assert math.isclose(P.short_bearing_s(f.e, ld), f.s, rel_tol=1e-6)


stack_items = st.lists(st.tuples(st.floats(min_value=0.5, max_value=30.0), dev, width), min_size=1, max_size=4)


@given(st.floats(min_value=40.0, max_value=80.0), dev, width, stack_items)
def test_end_float_spread_is_the_stack_of_tolerances(space, s_dev, s_w, items):
    ef = mech.EndFloat((space * mm, Tolerance((s_dev + s_w) * mm, s_dev * mm)),
                       [(n * mm, Tolerance((lo + w) * mm, lo * mm)) for n, lo, w in items])
    lo, hi = ef.range
    assert abs((hi - lo) - (s_w + sum(w for _, _, w in items))) < 1e-5


@given(st.floats(min_value=0.2, max_value=10.0, allow_nan=False), st.floats(min_value=1.01, max_value=4.0))
def test_side_flow_is_linear_in_the_feed(feed, k):
    """#59.4: Shigley's side flow doubles with the feed pressure, and is over 0."""
    from aicad.core.units import bar

    b = _bearing((-0.01, -0.02), (0.02, 0.0))
    q = b.side_flow(feed * bar)
    assert q > 0
    assert b.side_flow(feed * k * bar) == pytest.approx(k * q, rel=1e-9)


@given(clearances, st.floats(min_value=1.01, max_value=3.0))
def test_side_flow_rises_with_the_clearance_cubed_or_more(c, k):
    """At a fixed eccentricity the flow goes as c^3; a looser bearing never passes less."""
    q1 = mech.side_flow(25.0, c * 25, 12.5, 3.0, 0.01, 0.5)
    q2 = mech.side_flow(25.0, c * 25 * k, 12.5, 3.0, 0.01, 0.5)
    assert q2 == pytest.approx(q1 * k ** 3, rel=1e-9)
