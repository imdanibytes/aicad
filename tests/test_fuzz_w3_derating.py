"""W3 Task 3 fuzz: a supply's derating is non-increasing in ambient, 1.0 at or below its first point and not rated
(None) past its last, for every catalogue row and for any curve the author gives."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.devices.device_catalogue import SUPPLIES, SupplySpec

names = st.sampled_from(sorted(SUPPLIES))
ambient = st.floats(min_value=-30, max_value=100, allow_nan=False)


@given(names, ambient, ambient)
def test_a_curveless_row_is_rated_flat_within_its_working_range_and_not_outside_it(name, a, b):
    """Every catalogue row has its curve now (fix batch 3), so this checks the unread
    answer for a row that has none: 1.0 inside the maker's range, None outside it, never a number that rises. Interpolation is the next test's."""
    s = SUPPLIES[name]
    lo, hi = sorted((a, b))
    f1, f2 = s.derate(lo)[0], s.derate(hi)[0]
    if s.curve is None:
        for t, f in ((lo, f1), (hi, f2)):
            assert (f == 1.0) if s.temp[0] <= t <= s.temp[1] else f is None
    else:
        inside = s.temp[0] <= lo and hi <= s.temp[1]
        assert not inside or f2 is None or (f1 is not None and f2 <= f1 + 1e-12)


@st.composite
def curves(draw):
    n = draw(st.integers(2, 5))
    temps = sorted(draw(st.lists(st.integers(0, 90), min_size=n, max_size=n, unique=True)))
    fr = sorted(draw(st.lists(st.floats(0.05, 1.0), min_size=n, max_size=n)), reverse=True)
    return tuple(zip(temps, fr))


@given(curves(), ambient, ambient)
def test_any_curve_is_one_at_the_start_none_past_the_end_and_non_increasing(curve, a, b):
    s = SupplySpec(name="P", volts=24, amps=10, watts=240, curve=curve, source="s")
    lo, hi = sorted((a, b))
    f1, f2 = s.derate(lo)[0], s.derate(hi)[0]
    assert f2 is None or (f1 is not None and f2 <= f1 + 1e-12)
    if lo <= curve[0][0]:
        assert f1 == 1.0
    if hi > curve[-1][0]:
        assert f2 is None
