"""Fuzz the framing rules (the garden shed): `framing_rules.lay_out` keeps every piece, puts each on one length with
its kerfs and end trims inside it, buys each length as the shortest sold that holds it, and leaves out only pieces
longer than the longest stock; `inset` of a convex patch never grows it, and `fits` never counts more nails as the
spacing or the inset grows; and a face nail through a board flat on another passes exactly when its pointside
penetration is 8d or more; `tributary` shares a member's whole length among its bearings, each share holding its
bearing, and more bearings never raise one; and an anchor's net uplift falls as the dead load rises and rises with
the wind, for both ratings. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""

from hypothesis import assume, given, settings
from hypothesis import strategies as st

from aicad import Assembly, build, mm
from aicad.processes.timber import framing_rules as rules
from aicad.cards import timber
from aicad.processes.timber.kernel.framing_measured import area, hull, inset
from aicad.processes.timber.framing_rules import fits
from aicad.kits import framing

STOCK = [q.value for q in timber.metric(47, 100).stock_lengths]

@given(st.lists(st.integers(50, 8000), min_size=1, max_size=40))
def test_lay_out_keeps_every_piece_on_one_length(pieces):
    laid = rules.lay_out(pieces, STOCK)
    assert sorted(p for _, ps in laid for p in ps) == sorted(pieces)
    for length, ps in laid:
        need = sum(ps) + rules.KERF * (len(ps) - 1) + 2 * rules.END_TRIM
        if length is None:
            assert len(ps) == 1 and ps[0] + 2 * rules.END_TRIM > max(STOCK)
            continue
        assert length in STOCK and need <= length + 1e-6
        shorter = [s for s in STOCK if s < length]
        assert not shorter or need > max(shorter) + 1e-6  # the shortest that holds it

@given(st.lists(st.integers(50, 8000), min_size=1, max_size=40), st.sampled_from([2400.0, 3600.0, 4800.0, 6000.0]))
def test_lay_out_under_longest_keeps_every_piece_and_buys_over_it_only_when_a_piece_needs_it(pieces, longest):
    laid = rules.lay_out(pieces, STOCK, longest)
    assert sorted(p for _, ps in laid for p in ps) == sorted(pieces)
    reach = max(s for s in STOCK if s <= longest) - 2 * rules.END_TRIM
    for length, ps in rules.over_longest(laid, longest):
        assert min(ps) > reach  # nothing that fits a capped length rides on a longer one
    for length, ps in laid:
        if length is not None:
            assert sum(ps) + rules.KERF * (len(ps) - 1) + 2 * rules.END_TRIM <= length + 1e-6


points = st.lists(st.tuples(st.floats(-200, 200), st.floats(-200, 200)), min_size=3, max_size=12)

@given(points, st.floats(0, 40), st.floats(0, 40))
def test_inset_shrinks_and_fits_is_monotone(pts, d1, d2):
    poly = hull(pts)
    assume(len(poly) >= 3 and area(poly) > 1)
    lo, hi = sorted((d1, d2))
    a, b = inset(poly, lambda p, q: lo), inset(poly, lambda p, q: hi)
    assert area(b) <= area(a) + 1e-6 <= area(poly) + 2e-6
    for s in (5.0, 12.0, 30.0):
        assert fits(b, s, s) <= fits(a, s, s)
        assert fits(a, 2 * s, s) <= fits(a, s, s) and fits(a, s, 2 * s) <= fits(a, s, s)

S = timber.metric(47, 100)
THIN = timber.metric(38, 89)

class Flat(Assembly):
    size = "3.35x75"

    def build(self):
        self.lower = framing.member((0 * mm, -300 * mm, 50 * mm), (0 * mm, 300 * mm, 50 * mm), spec=S, up=(1, 0, 0))
        self.upper = framing.member((-300 * mm, 0 * mm, 92.5 * mm), (300 * mm, 0 * mm, 92.5 * mm), spec=THIN,
                                    up=(0, 1, 0))
        self.n = framing.nail(self.upper, self.lower, nails=1, size=self.size, predrill=True)

    def checks(self):
        yield from framing.checks(self)

@settings(deadline=None, max_examples=16)
@given(st.sampled_from(sorted(rules.NAILS)))
def test_a_face_nail_passes_exactly_at_8d(size):
    d, length = rules.nail(size)
    r = build(type("F", (Flat,), {"size": size})())
    (c,) = [c for c in r.checks if c.name.startswith("framing")]
    reach = length - 38
    room = fits(inset(hull([(0, 0), (100, 0), (100, 89), (0, 89)]), lambda p, q: rules.EDGE_PRE * d),
                rules.ALONG_PRE * d, rules.ACROSS_PRE * d)
    assert c.passed == (reach >= rules.PENETRATION * d - 1e-9 and room >= 1), (size, c.message)


@given(st.floats(100, 3000), st.lists(st.floats(0, 1), min_size=1, max_size=6, unique=True), st.floats(0, 1))
def test_tributary_shares_the_whole_length(length, at, extra):
    bearings = [f * length for f in at]
    shares = rules.tributary(bearings, length)
    assert abs(sum(shares) - length) < 1e-6 and all(s >= 0 for s in shares)
    e = extra * length
    assume(all(abs(e - b) > 1e-3 for b in bearings))
    more = rules.tributary(bearings + [e], length)
    assert abs(sum(more) - length) < 1e-6 and all(m <= s + 1e-6 for m, s in zip(more, shares))


@given(st.floats(0, 10), st.floats(0, 10), st.floats(0, 5), st.sampled_from(["allowable", "characteristic"]))
def test_uplift_load_is_monotone(wind, dead, more, basis):
    base = rules.uplift_load(wind, dead, basis)
    assert rules.uplift_load(wind + more, dead, basis) >= base - 1e-12
    assert rules.uplift_load(wind, dead + more, basis) <= base + 1e-12
