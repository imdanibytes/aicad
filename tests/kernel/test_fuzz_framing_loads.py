"""Fuzz the framing loads read from the model (plan rev 2 item 6, C): a nail's lateral capacity (Johansen, rope effect
included) and its withdrawal never fall as its point goes deeper or the timber gets denser; a span's reactions and a
rafter's thrust are linear in its loads (superposition) and the reactions sum to them; the imposed load patterned
never gives a bearing less than every bay loaded; a rafter's thrust is the same read from either end, and with its
lower bearing taking the whole vertical load it balances the moments about its top too, overhangs and all; an
overhang's tip drops more under more load; a notch's k_v stays in (0, 1] and the notched end's capacity never rises
as it deepens; and a sheathed panel's racking capacity never falls as it widens, its nails close up or each nail
carries more, in proportion to the nail. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""

import math

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad.processes.timber import framing_rules as rules
from aicad.processes.timber.kernel import framing_measured as kf
from aicad.processes.timber.kernel import framing_spans

diameters = st.sampled_from([2.65, 2.8, 3.1, 3.35, 3.75, 4.0, 4.5])


def _lateral(d, t1, t2, rho):
    fh = rules.embedment(d, rho)
    return rules.johansen(fh, fh, t1, t2, d, rules.yield_moment(d), rules.withdrawal(d, t2, t1, rho))[0]


@given(diameters, st.floats(10, 100), st.floats(0, 120), st.floats(0, 120), st.floats(290, 500))
def test_capacity_never_falls_as_the_point_goes_deeper(d, t1, p1, p2, rho):
    lo, hi = sorted((p1, p2))
    assume(lo > 1)
    assert rules.withdrawal(d, hi, t1, rho) >= rules.withdrawal(d, lo, t1, rho) - 1e-9
    assert _lateral(d, t1, hi, rho) >= _lateral(d, t1, lo, rho) - 1e-6


@given(diameters, st.floats(10, 100), st.floats(5, 120), st.floats(290, 500), st.floats(290, 500))
def test_capacity_never_falls_as_the_timber_gets_denser(d, t1, t2, r1, r2):
    lo, hi = sorted((r1, r2))
    assert rules.withdrawal(d, t2, t1, hi) >= rules.withdrawal(d, t2, t1, lo) - 1e-9
    assert _lateral(d, t1, t2, hi) >= _lateral(d, t1, t2, lo) - 1e-6


@given(diameters, st.floats(5, 120), st.floats(290, 500))
def test_no_withdrawal_in_end_grain_or_short_of_8d(d, t1, rho):
    assert rules.withdrawal(d, 8 * d - 0.01, t1, rho) == 0.0
    assert rules.withdrawal(d, 20 * d, t1, rho, end_grain=True) == 0.0


beams = st.tuples(st.floats(0, 300), st.floats(300, 3000), st.floats(0, 300))  # left overhang, bay, right overhang
loads = st.tuples(st.floats(0, 5), st.lists(st.tuples(st.floats(0, 5000), st.floats(0, 1)), max_size=4))


def _layout(beam, interior):
    left, bay, right = beam
    length = left + bay + right
    bs = sorted({left, left + bay, *(left + f * bay for f in interior)})
    return bs, length


def _points(load, length):
    w, ps = load
    return w, [(p, f * length) for p, f in ps]


@given(beams, st.lists(st.floats(0.1, 0.9), max_size=2), loads, loads)
def test_reactions_are_linear_and_sum_to_the_loads(beam, interior, l1, l2):
    bs, length = _layout(beam, interior)
    assume(all(b - a > 50 for a, b in zip(bs, bs[1:])))
    (w1, p1), (w2, p2) = _points(l1, length), _points(l2, length)
    r1, r2 = framing_spans.reactions(bs, length, w1, p1), framing_spans.reactions(bs, length, w2, p2)
    both = framing_spans.reactions(bs, length, w1 + w2, p1 + p2)
    total = (w1 + w2) * length + sum(p for p, _ in p1 + p2)
    assert sum(both.values()) == pytest.approx(total, rel=1e-9, abs=1e-6)
    for b in bs:
        assert both[b] == pytest.approx(r1[b] + r2[b], rel=1e-9, abs=1e-6)
    twice = framing_spans.reactions(bs, length, 2 * w1, [(2 * p, t) for p, t in p1])
    for b in bs:
        assert twice[b] == pytest.approx(2 * r1[b], rel=1e-9, abs=1e-6)


@given(st.floats(500, 4000), st.floats(10, 60), loads, loads)
def test_a_rafters_thrust_is_linear_in_its_loads(length, pitch, l1, l2):
    c, s = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    (w1, p1), (w2, p2) = _points(l1, length), _points(l2, length)
    h1 = framing_spans.thrust(0.0, length, length, w1, p1, c, s)
    h2 = framing_spans.thrust(0.0, length, length, w2, p2, c, s)
    assert framing_spans.thrust(0.0, length, length, w1 + w2, p1 + p2, c, s) == pytest.approx(h1 + h2, rel=1e-9, abs=1e-6)
    assert h1 >= 0


@given(beams, st.lists(st.floats(0.1, 0.9), max_size=2), loads)
def test_the_imposed_load_patterned_never_gives_a_bearing_less(beam, interior, l1):
    bs, length = _layout(beam, interior)
    assume(all(b - a > 50 for a, b in zip(bs, bs[1:])))
    w, p = _points(l1, length)
    full, pattern = framing_spans.reactions(bs, length, w, p), framing_spans.pattern_reactions(bs, length, w, p)
    for b in bs:
        assert pattern[b] >= full[b] - 1e-6 * (1 + abs(full[b]))


ends = st.tuples(st.floats(0, 0.4), st.floats(0.6, 1.0))  # the lower and upper bearings, as fractions of its length


@given(st.floats(500, 4000), st.floats(10, 60), ends, loads)
def test_a_rafters_thrust_reads_the_same_from_either_end_and_balances_about_its_top(length, pitch, at, l1):
    c, s = math.cos(math.radians(pitch)), math.sin(math.radians(pitch))
    low, high = at[0] * length, at[1] * length
    w, p = _points(l1, length)
    h = framing_spans.thrust(low, high, length, w, p, c, s)
    # the member reversed: its start at the top end, every distance measured from the other end
    back = framing_spans.thrust(length - low, length - high, length, w, [(q, length - t) for q, t in p], c, s)
    assert back == pytest.approx(h, rel=1e-9, abs=1e-6)
    # the lower bearing takes the whole vertical load V; about the top bearing, V's lever (high - low) cos less the
    # thrust's (high - low) sin balances the loads' (high - t) cos, the overhangs' loads included
    v = w * length + sum(q for q, _ in p)
    loads_about_top = (w * (high ** 2 - (length - high) ** 2) / 2 + sum(q * (high - t) for q, t in p)) * c
    assert v * (high - low) * c - h * (high - low) * s == pytest.approx(loads_about_top, rel=1e-9, abs=1e-3)


@given(beams, st.floats(0.01, 5), st.floats(1, 3), st.floats(1e9, 1e12))
def test_an_overhangs_tip_drops_more_under_more_load(beam, w, k, ei):
    bs, length = _layout(beam, [])
    for (t1, l1), (t2, l2) in zip(framing_spans.tips(bs, length, w, [], ei), framing_spans.tips(bs, length, k * w, [], ei)):
        assert t1 >= 0 and l1 == l2 and t2 == pytest.approx(k * t1, rel=1e-9)


@given(st.floats(50, 400), st.floats(0.25, 1.0), st.floats(0.25, 1.0), st.floats(0, 400))
def test_k_v_stays_in_0_1_and_the_notched_end_weakens_as_it_deepens(h, a1, a2, x):
    # k_v itself is not monotone in h_ef / h (its sqrt(a (1 - a)) peaks at a half), but the notched end's shear
    # capacity k_v f_v b h_ef is: the deeper notch never carries more
    lo, hi = sorted((a1, a2))
    deep, shallow = rules.k_v(h, lo * h, x), rules.k_v(h, hi * h, x)
    assert 0 < deep <= 1 and 0 < shallow <= 1
    assert deep * lo <= shallow * hi + 1e-12
    assert rules.k_v(h, h, x) == 1.0


@given(st.floats(50, 2000), st.floats(50, 2000), st.floats(1000, 3000), st.floats(50, 300), st.floats(50, 300))
def test_racking_never_falls_as_a_panel_widens_or_its_nails_close(b1, b2, h, s1, s2):
    lo, hi = sorted((b1, b2))
    near, far = sorted((s1, s2))
    assert rules.racking_panel(500, hi, h, near) >= rules.racking_panel(500, lo, h, near) - 1e-9
    assert rules.racking_panel(500, lo, h, near) >= rules.racking_panel(500, lo, h, far) - 1e-9


@given(st.floats(50, 2000), st.floats(1000, 3000), st.floats(50, 300), st.floats(50, 2000), st.floats(1, 4))
def test_racking_is_in_proportion_to_each_nails_capacity(b, h, spacing, f, k):
    one = rules.racking_panel(f, b, h, spacing)
    assert rules.racking_panel(k * f, b, h, spacing) == pytest.approx(k * one, rel=1e-12)
    assert rules.racking_panel(k * f, b, h, spacing) >= one
