"""Fuzzing W1's rules' arithmetic (W1 spec §10.2, pure Python): the cut and the layout.

- The cut (`cable_rules.cut`): a multiple of 10mm, never below the sum of its terms and under 10mm above it, and never
  shorter when any allowance, the slack or a loop grows; its A-620 band never shrinks as it grows.
- The layout (`cable_rules.layout`): the heaviest two at the walls, a separator between neighbours exactly where
  d1 + d2 ≤ 1.2·hi, each slot d + max(0.1·d, 1mm), the slots in order across the width without overlapping (with
  the separators' thickness between) and inside the walls whenever they fit, and the same cables listed in any
  order laid out the same.
"""
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad.parts import cable_rules as cr

lengths = st.floats(0, 3000)


@given(lengths, st.floats(0, 0.5), lengths, st.floats(0, 300), st.floats(0, 60), st.floats(0, 500),
       st.sampled_from(["ends", "slack", "loops", "clamps", "free", "chain"]), st.floats(0, 100))
def test_the_cut_is_rounded_up_and_monotonic(free, slack, chain, clamps, ends, loops, grow, more):
    terms = {"free": free, "slack": slack, "chain": chain, "clamps": clamps, "ends": ends, "loops": loops}
    cut, exact = cr.cut(**terms)
    assert cut % cr.ROUND == 0 and exact - 1e-6 <= cut < exact + cr.ROUND
    assert exact == pytest.approx(free * (1 + slack) + chain + clamps + ends + loops)
    terms[grow] += more / 100 if grow == "slack" else more
    longer, _ = cr.cut(**terms)
    assert longer >= cut and cr.band(longer) >= cr.band(cut)


cables = st.lists(st.tuples(st.floats(3, 14), st.one_of(st.none(), st.floats(10, 300))), min_size=1, max_size=6)


@given(cables, st.floats(10, 120), st.floats(8, 30), st.one_of(st.none(), st.floats(0.5, 3)), st.randoms())
def test_the_layout_follows_igus(items, inner_w, inner_h, separator, rnd):
    named = [(f"c{i}", d, g, f"c{i}") for i, (d, g) in enumerate(items)]
    lay = cr.layout(named, inner_w, inner_h, separator)
    weight = {n: (-1.0 if g is None else g) for n, _, g, _ in named}
    ranked = sorted(weight.values(), reverse=True)
    assert weight[lay.names[0]] == ranked[0]
    if len(named) > 1:
        assert weight[lay.names[-1]] == ranked[1]
    assert lay.slots == pytest.approx([cr.slot(d) for d in lay.ods])
    assert lay.separators == tuple(a + b <= 1.2 * inner_h + 1e-9 for a, b in zip(lay.ods, lay.ods[1:]))
    t = separator or 0.0
    for i in range(len(lay.names) - 1):
        gap = lay.offsets[i + 1] - lay.offsets[i]
        assert gap >= (lay.slots[i] + lay.slots[i + 1]) / 2 + (t if lay.separators[i] else 0) - 1e-6 or \
            lay.used > inner_w
    if lay.used <= inner_w:
        assert lay.offsets[0] - lay.slots[0] / 2 >= -inner_w / 2 - 1e-6
        assert lay.offsets[-1] + lay.slots[-1] / 2 <= inner_w / 2 + 1e-6
    shuffled = list(named)
    rnd.shuffle(shuffled)
    assert cr.layout(shuffled, inner_w, inner_h, separator) == lay
