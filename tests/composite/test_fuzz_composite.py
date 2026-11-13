"""Property-based fuzz of the composite kit's pure pieces (`ci` runs a few examples, `--hypothesis-profile=fuzz`
many):

- an isotensoid of any radius and opening is its closed form, cos(gamma) = Y^3 sqrt(1 - Y0^2) / sqrt(Y^2 - Y0^2),
  ends where its tangent is axial again, just outside its opening, and its netting balance is 0;
- a vessel's capacity grows by its liner's bore over a longer cylinder, and its helical plies thicken toward the
  opening;
- the cylinder's layers are linear below the liner's yield, and after any autofrettage the wall at no pressure is in
  balance (the liner's compression held by the plies' tension);
- the liner's fatigue life falls as its stress swings further."""
import math

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import mm
from aicad.kits import composite
from aicad.kits.composite.analysis import VesselCylinder, _qbar, netting

RADII = st.floats(20, 200)
OPENINGS = st.floats(0.12, 0.6)


@given(RADII, OPENINGS)
def test_an_isotensoid_is_its_closed_form_and_in_balance(R, share):
    r0 = R * share
    dome = composite.Dome.isotensoid(R * mm, r0 * mm)
    y0 = share
    for (r, _), g in zip(dome.points, dome.gamma):
        if r < r0 + 0.05 * R:
            continue
        y = r / R
        assert math.cos(g) == pytest.approx(y ** 3 * math.sqrt(1 - y0 * y0) / math.sqrt(y * y - y0 * y0), abs=3e-3)
    lo, hi = y0 * (1 + 1e-9), 0.99  # where the tangent is axial again: Y^2 - Y0^2 = Y^6 (1 - Y0^2), just past Y0
    for _ in range(100):
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if mid * mid - y0 * y0 < mid ** 6 * (1 - y0 * y0) else (lo, mid)
    assert dome.end == pytest.approx(lo * R, rel=1e-3)
    v = composite.Vessel(dome, R * mm, liner=composite.Liner(composite.AL6061_T6, R / 30 * mm),
                         helical=composite.Plies(composite.T700_EPOXY, 2, R / 400 * mm),  # thin: the knee by
                         hoop=composite.Plies(composite.T700_EPOXY, 2, R / 400 * mm), band=0.1 * R * mm)  # the opening
    assert abs(netting(v, 10.0)["imbalance"]) < 0.01


@given(RADII, OPENINGS, st.floats(0, 3), st.floats(0.1, 2))
def test_capacity_grows_by_the_bore_and_the_plies_thicken_to_the_opening(R, share, length, longer):
    def vessel(L):
        return composite.Vessel(composite.Dome.isotensoid(R * mm, R * share * mm), L * mm,
                                liner=composite.Liner(composite.AL6061_T6, R / 30 * mm),
                                helical=composite.Plies(composite.T700_EPOXY, 2, R / 400 * mm), band=0.1 * R * mm)
    a, b = vessel(length * R), vessel((length + longer) * R)
    bore = R - R / 30
    assert b.capacity() - a.capacity() == pytest.approx(math.pi * bore ** 2 * longer * R, rel=1e-9)
    ts = [a.helical_t(R * (share + k * (1 - share) / 10)) for k in range(11)]
    assert all(x >= y - 1e-12 for x, y in zip(ts, ts[1:]))  # thickest at the opening
    assert ts[-1] == pytest.approx(R / 200)


@given(st.integers(1, 6), st.integers(1, 12), st.floats(1, 6), st.floats(30, 100))
def test_the_wall_is_linear_below_yield_and_balanced_after_autofrettage(helicals, hoops, wall, auto):
    v = composite.Vessel(composite.Dome.isotensoid(73.25 * mm, 16 * mm), 300 * mm,
                         liner=composite.Liner(composite.AL6061_T6, wall * mm),
                         helical=composite.Plies(composite.T700_EPOXY, helicals, 0.6 * mm),
                         hoop=composite.Plies(composite.T700_EPOXY, hoops, 0.4 * mm))
    cyl = VesselCylinder(v)
    small, double = cyl.path([1.0, 2.0])
    assert double.u == pytest.approx(2 * small.u, rel=1e-6) and double.ex == pytest.approx(2 * small.ex, rel=1e-6)
    _, zero = cyl.path([auto, 0.0])
    hoop = zero.liner[1] * cyl.layers[0].t
    axial = zero.liner[0] * cyl.layers[0].t * cyl.layers[0].r
    for layer in cyl.layers[1:]:
        q11, q12, q22 = _qbar(layer.lamina, layer.angle)
        et = zero.u / layer.r
        hoop += (q12 * zero.ex + q22 * et) * layer.t
        axial += (q11 * zero.ex + q12 * et) * layer.t * layer.r
    scale = composite.AL6061_T6.yield_ * wall
    assert hoop == pytest.approx(0, abs=1e-4 * scale) and axial == pytest.approx(0, abs=1e-4 * scale * 73)


@given(st.floats(20, 300), st.floats(10, 150), st.floats(1, 100))
def test_the_liners_life_falls_as_its_stress_swings_further(peak, amp, more):
    metal = composite.AL6061_T6
    assert metal.life(peak, amp + more) < metal.life(peak, amp)
    assert metal.life(-peak, amp) == math.inf  # a cycle wholly in compression starts no crack
