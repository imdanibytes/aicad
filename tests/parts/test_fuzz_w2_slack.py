"""Fuzzing W2's slack and radius (spec §13.2, pure).

- Slack: none on a still span between supports: the cut's exact length is its terms with the slack on the terminal
  and moving spans alone; it is monotonic in the slack and in every term, never below their sum, rounded up under
  10mm over it.
- The radius: k·d + D/2 is at least k·d + d/2 for any bundle at least the cable, monotonic in k, d and D.
- Sag: monotonic in the span and the extra length, 0 with none."""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import cable_rules as cr

lengths = st.floats(0, 3000)


@given(lengths, st.floats(0, 0.5), lengths, lengths, st.floats(0, 300), st.floats(0, 60), st.floats(0, 500),
       st.floats(0, 200), st.sampled_from(["free", "slack", "taut", "chain", "clamps", "ends", "loops", "clips"]),
       st.floats(0, 100))
def test_the_cut_puts_slack_only_where_it_belongs(free, slack, taut, chain, clamps, ends, loops, clips, grow, more):
    terms = {"free": free, "slack": slack, "chain": chain, "clamps": clamps, "ends": ends, "loops": loops,
             "clips": clips, "taut": taut}
    cut, exact = cr.cut(**terms)
    assert exact == pytest.approx(free * (1 + slack) + taut + chain + clamps + clips + ends + loops)
    assert exact >= free + taut + chain + clamps + clips + ends + loops - 1e-9
    assert cut % cr.ROUND.value == 0 and exact - 1e-6 <= cut < exact + cr.ROUND.value
    terms[grow] += more / 100 if grow == "slack" else more
    assert cr.cut(**terms)[0] >= cut


@given(st.floats(1, 15), st.floats(1, 40), st.floats(0, 60), st.floats(0, 5))
def test_the_radius_reads_to_the_inner_surface(k, d, extra, more):
    alone, bundled = cr.free_radius(k, d), cr.free_radius(k, d, d + extra)
    assert alone == pytest.approx(k * d + d / 2) and bundled >= alone - 1e-9
    assert cr.free_radius(k + more, d) >= alone and cr.free_radius(k, d + more) >= alone


@given(st.floats(0, 2000), st.floats(0, 200), st.floats(0, 100), st.floats(0, 50))
def test_sag_grows_with_span_and_slack(length, extra, more_l, more_x):
    assert cr.sag(length, 0) == 0
    assert cr.sag(length + more_l, extra) >= cr.sag(length, extra) - 1e-12
    assert cr.sag(length, extra + more_x) >= cr.sag(length, extra) - 1e-12
