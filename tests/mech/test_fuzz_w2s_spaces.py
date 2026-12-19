"""Property-based fuzz of `mech.Space` and `mech.every_ok` (one motion state, W2 spec §4): random small spaces (one to
three params of a few integers, a random filter), a random analytic test (a weighted sum less a threshold, or its sign
as a bool), read by `spaces.scan` and by `every_ok`'s measurer, against a brute count over `itertools.product`.

The invariants:

- the space holds exactly the product's configurations its filter keeps, in order (`len` and iteration);
- `scan` counts the passing ones as a brute count does, and keeps the `k` passing of least margin and the `k` failing
  of greatest, as sorting every margin does;
- `every_ok` passes exactly when that count matches `expect`, every failing margin is at or under `-margin` and
  every passing one at or over `clear`.

`ci` runs a few examples; the `fuzz` profile runs `FUZZ_EXAMPLES` (`AICAD_FUZZ_W2S_SPACES` overrides it):

    uv run pytest -q -p no:randomly tests/mech/test_fuzz_w2s_spaces.py --hypothesis-profile=fuzz
"""
import itertools
import os
from types import SimpleNamespace

from hypothesis import Phase, given, settings
from hypothesis import strategies as st

from aicad.kits import mech
from aicad.kits.mech.kernel.every_measured import run_every
from aicad.kits.mech.spaces import TOL, scan

FUZZ = settings.default.max_examples >= 1000
FUZZ_EXAMPLES = int(os.environ.get("AICAD_FUZZ_W2S_SPACES", "500"))
NODE = SimpleNamespace(part=SimpleNamespace(path="rig"))


def examples(ci: int) -> settings:
    return settings(max_examples=FUZZ_EXAMPLES if FUZZ else ci, deadline=None,
                    phases=[p for p in Phase if p is not Phase.explain])


@st.composite
def cases(draw):
    n = draw(st.integers(1, 3))
    params = {f"p{i}": draw(st.lists(st.integers(-4, 4), min_size=1, max_size=5)) for i in range(n)}
    mod, keep = draw(st.integers(1, 4)), draw(st.integers(0, 3))
    weights = [draw(st.integers(-3, 3)) for _ in range(n)]
    threshold = draw(st.integers(-6, 6)) + draw(st.sampled_from([0.0, 0.5]))
    flag = draw(st.booleans())
    k = draw(st.integers(1, 4))
    return params, mod, keep, weights, threshold, flag, k


def _space(params, mod, keep):
    def where(c):
        return sum(c.values()) % mod != keep % mod or mod == 1

    return mech.Space(params=params, where=where), where


def _margin(weights, threshold):
    def test(c):
        return sum(w * v for w, v in zip(weights, c.values())) - threshold

    return test


@given(case=cases())
@examples(60)
def test_scan_is_a_brute_count(case):
    params, mod, keep, weights, threshold, flag, k = case
    space, where = _space(params, mod, keep)
    configs = [dict(zip(params, combo)) for combo in itertools.product(*params.values())]
    configs = [c for c in configs if where(c)]
    assert list(space) == configs and len(space) == len(configs)
    margin = _margin(weights, threshold)
    test = (lambda c: margin(c) >= 0) if flag else margin
    got = scan(space, test, k)
    margins = [margin(c) for c in configs]
    assert got.total == len(configs) and got.passing == sum(m >= 0 for m in margins)
    if flag:
        assert [c for _, _, c in got.least] == [c for c, m in zip(configs, margins) if m >= 0][:k]
        assert [c for _, _, c in got.closest] == [c for c, m in zip(configs, margins) if m < 0][:k]
    else:
        assert [m for m, _, _ in got.least] == sorted(m for m in margins if m >= 0)[:k]
        assert [m for m, _, _ in got.closest] == sorted((m for m in margins if m < 0), reverse=True)[:k]
        assert all(margin(c) == m and configs[i] == c for m, i, c in (*got.least, *got.closest))


@given(case=cases(), expect=st.sampled_from(["one", "all", "none", 0, 1, 2, 5]), band=st.sampled_from([0, 0.5, 1.5]),
       clear=st.sampled_from([0, 0.5, 1.5]))
@examples(60)
def test_every_ok_passes_as_its_count_and_margins_say(case, expect, band, clear):
    params, mod, keep, weights, threshold, _, k = case
    space, _ = _space(params, mod, keep)
    margin = _margin(weights, threshold)
    decl = mech.every_ok.__wrapped__("fuzz", space, margin, expect=expect, margin=band, clear=clear, k=k)
    result = run_every(NODE, decl, SimpleNamespace(level="fast"))
    margins = [margin(c) for c in space]
    passing = sum(m >= 0 for m in margins)
    count_ok = passing == {"one": 1, "all": len(margins), "none": 0}.get(expect, expect)
    # margin= binds the failing configurations alone, clear= the passing ones
    band_ok = all(m >= clear - TOL if m >= 0 else m <= -band + TOL for m in margins)
    assert result.passed == (bool(margins) and count_ok and band_ok), result.message
    if margins:
        assert result.measured == passing
