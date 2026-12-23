"""Property-based fuzz of the fatigue checks (loads from the model, task E; `ci` runs a few examples,
`--hypothesis-profile=fuzz` many):

- a spring's fatigue margin (the stroke its Goodman line stands less the stroke it takes) falls as its stroke grows,
  from any longest length: a shorter shortest length never passes where a longer one fails; its fatigue strength is
  never negative, never rises with the cycles, and peening never lowers it;
- Goodman's safety meets its limits: on the line it is 1; with no mean it is the strength over the amplitude, with no
  amplitude the ultimate over the mean; it falls as either stress grows;
- a cycled wall's Goodman safety rises with its thickness, a Lamé cylinder's in tension and a clamped plate's in
  bending, at any Kt, cycles, surface and metal; and the fatigue strength never rises with the cycles."""
import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import mm
from aicad.kits import mech
from aicad.structure import fatigue

WIRES = st.sampled_from(sorted(mech.spring.FATIGUE))
METALS = st.sampled_from(["steel", "steel_4130", "stainless_316", "aluminium_6061", "brass"])
SURFACES = st.sampled_from(sorted(fatigue.SURFACES))


@st.composite
def springs(draw):
    d = draw(st.floats(0.5, 10))
    w = draw(st.floats(4, 20))
    n = draw(st.floats(3, 20))
    over_solid = draw(st.floats(1.2, 4))  # the free length over the solid one
    return mech.CompressionSpring(d * mm, w * d * mm, n, (n + 2) * d * over_solid * mm, material=draw(WIRES))


@given(springs(), st.floats(0, 1), st.floats(0, 1), st.floats(0, 1), st.floats(4, 9), st.booleans())
def test_a_springs_fatigue_margin_falls_with_its_stroke(s, a, b, c, lg_n, peened):
    lo_, hi_ = s.solid.value, s.free.value
    longest = lo_ + (hi_ - lo_) * (0.5 + 0.5 * c)
    short1, short2 = sorted(lo_ + (longest - lo_) * x for x in (a, b))
    assume(short2 < longest - 1e-6)
    t1 = s.stress(longest * mm)
    allow = s.fatigue_strength(t1, cycles=10 ** lg_n, peened=peened)
    margins = [allow - (s.stress(x * mm) - t1) for x in (short1, short2)]
    assert margins[0] <= margins[1] + 1e-9
    if lg_n >= 4:
        [one] = s.fatigue_checks(short1 * mm, longest * mm, cycles=10 ** lg_n, peened=peened)
        [two] = s.fatigue_checks(short2 * mm, longest * mm, cycles=10 ** lg_n, peened=peened)
        assert not (one.ok and not two.ok)


@given(springs(), st.floats(0, 1500), st.floats(3, 9), st.floats(3, 9))
def test_a_springs_fatigue_strength_is_ordered(s, lower, lg_a, lg_b):
    few, many = sorted((10 ** lg_a, 10 ** lg_b))
    plain = s.fatigue_strength(lower, cycles=many)
    assert plain >= 0
    assert s.fatigue_strength(lower, cycles=few) >= plain - 1e-9
    assert s.fatigue_strength(lower, cycles=many, peened=True) >= plain - 1e-9


@given(st.floats(1, 2000), st.floats(1, 3000), st.floats(0, 1))
def test_goodmans_line_limits(strength, ultimate, share):
    # a point on the line: amplitude share x Sf, mean (1 - share) x Sut
    assert fatigue.goodman_safety(share * strength, (1 - share) * ultimate, strength, ultimate) == pytest.approx(1)
    assert fatigue.goodman_safety(strength / 2, 0, strength, ultimate) == pytest.approx(2)
    assert fatigue.goodman_safety(0, ultimate / 4, strength, ultimate) == pytest.approx(4)
    a, m = share * strength, (1 - share) * ultimate
    assert fatigue.goodman_safety(a * 1.1 + 1e-6, m, strength, ultimate) < fatigue.goodman_safety(a, m, strength,
                                                                                                    ultimate) + 1e-12


def _safety(metal, cycles, surface, kt, p, r_i, t, plate):
    if plate:  # a clamped round plate of radius r_i: 0.75 p (a/t)^2, bending
        sigma, load = 0.75 * p * (r_i / t) ** 2, "bending"
    else:  # Lamé at the bore, tension
        r_o = r_i + t
        sigma, load = p * (r_o ** 2 + r_i ** 2) / (r_o ** 2 - r_i ** 2), "tension"
    half = kt * sigma / 2
    strength = fatigue.fatigue_strength(metal, cycles, surface=surface, t=t, load=load)
    return fatigue.goodman_safety(half, half, strength, fatigue.metal(metal).ultimate)


@given(METALS, st.floats(3, 10), SURFACES, st.floats(1, 6), st.floats(0.01, 50), st.floats(1, 100),
       st.floats(0.2, 200), st.floats(1.01, 3), st.booleans())
def test_a_cycled_walls_safety_rises_with_its_thickness(metal, lg_n, surface, kt, p, r_i, t, grow, plate):
    thin = _safety(metal, 10 ** lg_n, surface, kt, p, r_i, t, plate)
    thick = _safety(metal, 10 ** lg_n, surface, kt, p, r_i, t * grow, plate)
    assert thick >= thin * (1 - 1e-9)
    assert math.isfinite(thin) and thin > 0


@given(METALS, SURFACES, st.floats(0.2, 300), st.sampled_from(["tension", "bending"]), st.floats(3, 10),
       st.floats(3, 10))
def test_the_fatigue_strength_never_rises_with_the_cycles(metal, surface, t, load, lg_a, lg_b):
    few, many = sorted((10 ** lg_a, 10 ** lg_b))
    a = fatigue.fatigue_strength(metal, few, surface=surface, t=t, load=load)
    b = fatigue.fatigue_strength(metal, many, surface=surface, t=t, load=load)
    assert a >= b * (1 - 1e-12)
    assert b <= fatigue.F_LOW[load] * fatigue.metal(metal).ultimate + 1e-9
