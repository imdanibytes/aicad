"""W3 Task 1 fuzz: volts times amps is a power whose watts are their product, a Power.into window is accepted exactly
when 0 < low <= high, and a bad value is always refused with `bad-power`, never a built-in exception."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import A, Power, V, W
from aicad.core.graph import ModelError

volts = st.floats(min_value=1, max_value=400, allow_nan=False)
amps = st.floats(min_value=0.01, max_value=60, allow_nan=False)


@given(volts, amps)
def test_volts_times_amps_is_their_product_in_watts(v, a):
    p = (v * V) * (a * A)
    assert p.dim == "power" and p.to(W) == pytest.approx(v * a, rel=1e-9)
    assert ((v * V) * (a * A) / (v * V)).to(A) == pytest.approx(a, rel=1e-9)


@given(st.floats(min_value=-10, max_value=500, allow_nan=False), st.floats(min_value=-10, max_value=500, allow_nan=False))
def test_a_window_is_accepted_exactly_when_ordered_and_positive(lo, hi):
    ok = 0 < lo <= hi
    try:
        got = Power.into((lo * V, hi * V))
    except ModelError as err:
        assert not ok and err.code == "bad-power"
    else:
        assert ok and got.window == (lo * V, hi * V)


@given(st.one_of(st.floats(allow_nan=True, allow_infinity=True), st.integers(), st.text(max_size=4), st.none()))
def test_bad_amps_and_share_are_refused_with_bad_power(x):
    for make in (lambda: Power.out(48 * V, x), lambda: Power.into(24 * V, share=x), lambda: Power.into(24 * V, amps=x)):
        try:
            make()
        except ModelError as err:
            assert err.code == "bad-power"


@given(st.one_of(st.floats(allow_nan=True, allow_infinity=True), st.integers(), st.text(max_size=4), st.none()))
def test_a_plain_value_given_as_amps_is_always_refused(x):
    """No plain number, text or None is a current: `amps=` takes a Quantity (M5 of the Task 1 review)."""
    makes = [lambda: Power.out(48 * V, x)] + ([] if x is None else [lambda: Power.into(24 * V, amps=x)])
    for make in makes:
        with pytest.raises(ModelError) as err:
            make()
        assert err.value.code == "bad-power"
