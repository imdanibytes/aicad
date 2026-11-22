"""F1 Task 2: rule C's invariants over grips, targets and caps (`ci`: 25 examples; `fuzz`: 1000)."""
from hypothesis import given, strategies as st

from aicad import M3, M4, M5, M6
from aicad.hole.checks import derived_length, stock_lengths

grips = st.floats(0.0, 60.0, allow_nan=False)
targets = st.floats(1.0, 20.0, allow_nan=False)  # each test lifts a target under least to least, as rule C does
caps = st.none() | st.floats(0.5, 40.0, allow_nan=False)
screws = st.sampled_from([M3, M4, M5, M6])


@given(screws, grips, targets, caps)
def test_a_length_is_stock_within_its_cap_and_engages_at_least_least(screw, grip, target, cap):
    least = screw.d.value
    target = max(target, least)
    n, short = derived_length(screw, grip, target, least, cap)
    if n is None:
        assert short
        return
    assert n in stock_lengths(screw)  # its standard's own (the fasteners spec)
    assert n - grip >= least - 1e-9
    assert cap is None or n - grip <= cap + 1e-9
    assert short == (n - grip < target - 1e-9)


@given(screws, grips, targets, caps)
def test_not_short_is_the_shortest_that_reaches_the_target(screw, grip, target, cap):
    target = max(target, screw.d.value)
    n, short = derived_length(screw, grip, target, screw.d.value, cap)
    if n is not None and not short:
        assert not [L for L in stock_lengths(screw) if L < n and L - grip >= target - 1e-9 and (cap is None or L - grip <= cap)]


@given(screws, grips, targets, caps)
def test_short_is_the_longest_within_the_cap(screw, grip, target, cap):
    least = screw.d.value
    n, short = derived_length(screw, grip, target, least, cap)
    if n is not None and short:
        assert not [L for L in stock_lengths(screw) if L > n and L - grip >= least and (cap is None or L - grip <= cap + 1e-9)]


@given(screws, grips, targets, st.floats(0.5, 40.0))
def test_a_deeper_cap_never_shortens_the_screw(screw, grip, target, cap):
    a, _ = derived_length(screw, grip, target, screw.d.value, cap)
    b, _ = derived_length(screw, grip, target, screw.d.value, cap + 5.0)
    assert a is None or (b is not None and b >= a)
