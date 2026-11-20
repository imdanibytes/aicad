"""Fuzz the solid-wood cut list's layout (`aicad.kits.wood.wood_layout`) and mixed sawing (`aicad.kits.wood.wood_rules`): the packing
never overlaps two blanks (each at least the kerf apart, along the board or across it), keeps each inside its board,
places or leaves out every blank exactly once, uses no more boards than blanks, buys each board in a size sold, and
takes a glue-up's blanks in order; a glue-up of mixed sawings moves across its width by the sum of its boards'. `ci`
profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.wood import wood_rules as rules
from aicad.kits.wood.wood_layout import Blank, lay_out, overlaps

SIZES = st.lists(st.tuples(st.sampled_from((1800.0, 2400.0, 3000.0, 3600.0)), st.sampled_from((100.0, 150.0, 250.0))),
                 min_size=1, max_size=4, unique=True)
BLANK = st.tuples(st.floats(20, 4000), st.floats(10, 300))
PANEL = st.tuples(st.integers(2, 6), st.floats(200, 2000), st.floats(40, 200))


def _blanks(singles, panels):
    out = [Blank(("s", i), f"s{i}", length, width) for i, (length, width) in enumerate(singles)]
    for p, (n, length, width) in enumerate(panels):
        out += [Blank(("p", p), f"p{p} {i + 1}/{n}", length, width, ("p", p), i) for i in range(n)]
    return out


@given(st.lists(BLANK, max_size=14), st.lists(PANEL, max_size=3), SIZES, st.floats(0, 6))
def test_the_layout_never_overlaps_and_keeps_inside(singles, panels, sizes, kerf):
    blanks = _blanks(singles, panels)
    layout = lay_out(blanks, sizes, kerf)
    sold = {(max(s), min(s)) for s in sizes}
    placed = [c.blank for b in layout.boards for c in b.cuts]
    assert sorted(map(id, placed + list(layout.unplaced))) == sorted(map(id, blanks))
    assert len(layout.boards) <= len(blanks)
    for b in layout.boards:
        assert (b.length, b.width) in sold and b.cuts
        for c in b.cuts:
            assert c.x >= -1e-9 and c.x + c.blank.length <= b.length + 1e-6
            assert c.y >= -1e-9 and c.y + c.blank.width <= b.width + 1e-6
        for i, c in enumerate(b.cuts):
            assert not any(overlaps(c, o, kerf) for o in b.cuts[i + 1:])
        assert 0 < b.yield_ <= 1 + 1e-9
    for blank in layout.unplaced:  # left out only when no board sold holds it
        assert not any(blank.length <= s[0] + 1e-9 and blank.width <= s[1] + 1e-9 for s in sold)
    for panel, where in layout.panels().items():  # a matched panel is one board; its blanks run in order
        assert layout.matched(panel) == (None not in where and len(set(where)) == 1)
        seen = [w for w in where if w is not None]
        assert seen == sorted(seen, key=seen.index)  # each board's run is consecutive
        runs = [w for i, w in enumerate(seen) if i == 0 or w != seen[i - 1]]
        assert len(runs) == len(set(runs))


@given(st.lists(BLANK, min_size=1, max_size=8), st.lists(BLANK, min_size=1, max_size=8), st.floats(0, 6))
def test_offcuts_never_overlap(first, then, kerf):
    sizes = [(3600.0, 250.0), (2400.0, 150.0)]
    boards = lay_out(_blanks(first, []), sizes, kerf).boards
    again = lay_out([Blank(("t", i), f"t{i}", length, width) for i, (length, width) in enumerate(then)], sizes, kerf,
                    offcuts=boards)
    for b in boards + again.boards:
        for c in b.cuts:
            assert c.x >= -1e-9 and c.x + c.blank.length <= b.length + 1e-6
            assert c.y >= -1e-9 and c.y + c.blank.width <= b.width + 1e-6
        for i, c in enumerate(b.cuts):
            assert not any(overlaps(c, o, kerf) for o in b.cuts[i + 1:])


WOODS = [n for n in rules.species_names() if not rules.species(n).stable]


@given(st.sampled_from(WOODS), st.lists(st.tuples(st.sampled_from(rules.SAWN), st.floats(20, 300)), min_size=2,
                                        max_size=8), st.floats(0, 60), st.floats(61, 95), st.floats(4, 14))
def test_mixed_movement_adds_over_the_boards(name, boards, rh1, rh2, made):
    sp = rules.species(name)
    sawn, widths = zip(*boards)
    mixed = rules.with_shares(sawn, widths) if len(set(sawn)) > 1 else sawn[0]
    s = rules.Season(rules.emc(rh1), rules.emc(rh2), made)
    total = sum(widths) * sum(s.strains(rules.coefficient(sp, mixed, "width")))
    each = sum(w * sum(s.strains(rules.coefficient(sp, k, "width"))) for k, w in boards)
    assert math.isclose(total, each, rel_tol=1e-9, abs_tol=1e-12)
    worst = max(rules.coefficient(sp, k, "thickness") for k in sawn)
    assert rules.coefficient(sp, mixed, "thickness") == worst
