"""The goldens' shared comparison (`tests.golden_compare`): float noise passes (a printed figure's last digit, a
1e-9 drift), anything else fails (a word, a count, a 1% change in a full-precision float)."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from tests.golden_compare import assert_entries, mismatch, same

TIP = ("tip_ok straddles: along x at x.plate -150mm: 0.071–0.4 N/µm (75.7µm–420µm at 30N, "
       "centre 260µm); 14 derived, 2 typical; first mode 38.9Hz; stretch 0.3427792418766354mm")


@pytest.mark.parametrize("got", [
    TIP.replace("0.071", "0.072"),  # a 3-figure bound a last digit apart
    TIP.replace("75.7", "75.8"),
    TIP.replace("420µm", "419µm"),  # a 3-digit whole figure
    TIP.replace("38.9Hz", "39.0Hz"),
    TIP.replace("0.3427792418766354", "0.3427791791387919"),  # a full-precision float's late digits (theaiserver)
    TIP + "; y.bed–base with ≥ 0.000412N a screw",  # a near-zero figure's absolute noise (theaiserver: 0.000414N)
])
def test_float_noise_in_text_passes(got):
    want = TIP + "; y.bed–base with ≥ 0.000414N a screw" if got.endswith("a screw") else TIP
    assert same(got, want), mismatch(got, want)


@pytest.mark.parametrize("got", [
    TIP.replace("derived", "typical", 1),  # a changed word
    TIP.replace("14 derived", "15 derived"),  # a changed count
    TIP.replace("30N", "31N"),
    TIP.replace("0.071", "0.073"),  # two last digits off
    TIP.replace("75.7", "76.7"),
    TIP.replace("0.3427792418766354", "0.3462070342954017"),  # a 1% change in a full-precision float
    TIP.replace("; first", ", first"),
    TIP + " ",
])
def test_anything_else_in_text_fails(got):
    assert not same(got, TIP)


@given(st.floats(min_value=-1e6, max_value=1e6, allow_nan=False), st.floats(min_value=-1e-9, max_value=1e-9))
def test_a_1e9_drift_passes(x, drift):
    assert same({"measured": {"value": x * (1 + drift)}, "location": [x + drift, 0.0, -0.0]},
                {"measured": {"value": x}, "location": [x, 0.0, 0.0]})


@given(st.floats(min_value=1e-3, max_value=1e6), st.sampled_from([1.01, 0.99]))
def test_a_1pc_change_fails(x, k):
    assert not same([x * k], [x])
    assert not same({"value": x * k}, {"value": x})


def test_structure_compares_strictly():
    assert not same([1.0, 2.0], [1.0, 2.0, 3.0])  # a count of entries
    assert not same({"a": 1.0}, {"a": 1.0, "b": None})
    assert not same(3, 4)  # ints exactly
    assert not same(True, 1)
    assert not same(None, 0.0)
    assert not same("pass", "fail")
    assert same({"status": "pass", "n": 3, "x": None}, {"status": "pass", "n": 3, "x": None})
    with pytest.raises(AssertionError, match=r"checks\[1\] differs"):
        assert_entries("k", "checks", [{"m": "a 1"}, {"m": "b 2"}], [{"m": "a 1"}, {"m": "b 3"}])
    with pytest.raises(AssertionError, match=r"(?s)checks\[0\] differs.*and 1 more:\n checks\[2\]: "):  # every one named
        assert_entries("k", "checks", [{"m": "a 1"}, 5, "x"], [{"m": "a 2"}, 5, "y"])
    with pytest.raises(AssertionError, match="2 entries, golden 3"):
        assert_entries("k", "checks", [1, 2], [1, 2, 3])


@pytest.mark.parametrize("got,want", [
    ("source parts/router.py:1105", "source parts/router.py:1106"),  # a source's line
    ("x.rods[100]", "x.rods[101]"),
    ("a M100 screw", "a M101 screw"),
    ("Check(source='tests/mech/test_members_golden.py:161')", "Check(source='tests/mech/test_members_golden.py:162')"),
])
def test_numbers_in_names_and_references_are_exact(got, want):
    assert not same(got, want)
    assert same("read x1.02 across", "read x1.03 across")  # a figure after a letter keeps its allowance


def test_a_near_zero_figure_has_an_absolute_allowance():
    assert same("with ≥ 0.000412N a screw", "with ≥ 0.000414N a screw")  # theaiserver's weak_router
    assert not same("with ≥ 0.000435N a screw", "with ≥ 0.000414N a screw")  # 2.1e-5 apart
    assert not same("with ≥ 0.0414N a screw", "with ≥ 0.0416N a screw")  # a last-digit pair 2 apart, not near zero
    assert not same("12 screws", "13 screws")
