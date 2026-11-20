"""Fuzz the sheet-goods rules (plan rev 2 item 10, `aicad.kits.framing.board_rules`) and their nesting
(`aicad.kits.wood.guillotine`): `nest` places every piece once or leaves it
out only when no sheet sold holds it; each piece lies inside its sheet at its own size, turned only where its grain
lets it; no two pieces on a sheet overlap and each pair is a kerf apart; the offcut left never overlaps a piece; each
sheet is bought as the smallest size sold that holds its layout. And `nail_row`'s fewest nails keep within the most
spacing and never outnumber the room at the least. `ci` profile in the suite; `--hypothesis-profile=fuzz` for more."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.kits.wood import guillotine
from aicad.kits.framing import board_rules as rules
from aicad.kits.framing.framing_rules import NAILS

E = 1e-6
DIAMETERS = sorted({d for d, _ in NAILS.values()})

pieces = st.lists(st.tuples(st.integers(50, 2600), st.integers(50, 1400), st.booleans()), min_size=1, max_size=24)
sizes = st.lists(st.tuples(st.integers(600, 3050), st.integers(600, 1525)), min_size=1, max_size=3)


def _apart(a, b, kerf) -> bool:
    """Whether rectangles `(x, y, dx, dy)` `a` and `b` are at least `kerf` apart along x or y."""
    return (a[0] + a[2] + kerf <= b[0] + E or b[0] + b[2] + kerf <= a[0] + E or
            a[1] + a[3] + kerf <= b[1] + E or b[1] + b[3] + kerf <= a[1] + E)


def _overlap(a, b) -> bool:
    return not (a[0] + a[2] <= b[0] + E or b[0] + b[2] <= a[0] + E or a[1] + a[3] <= b[1] + E or
                b[1] + b[3] <= a[1] + E)


@given(pieces, sizes, st.sampled_from((0.0, 3.0, 4.5)))
def test_nest_places_each_piece_once_inside_a_sheet_a_kerf_apart(raw, sold, kerf):
    ps = [guillotine.Piece(i, float(L), float(w), turns) for i, (L, w, turns) in enumerate(raw)]
    sheets, unplaced = guillotine.nest(ps, sold, kerf)
    sold_ = guillotine.sizes_of(sold)
    keys = [p.piece.key for s in sheets for p in s.placed] + [p.key for p in unplaced]
    assert sorted(keys) == list(range(len(ps)))  # each piece placed once, or left out
    for p in unplaced:  # left out only when no size sold holds it
        assert not any(guillotine.fits_sheet(p.length, p.width, p.turns, s) for s in sold_), p
    for s in sheets:
        assert s.size in sold_ and s.placed
        L, W = s.size
        rects = []
        for p in s.placed:
            assert (p.dx, p.dy) == ((p.piece.width, p.piece.length) if p.turned else (p.piece.length, p.piece.width))
            assert p.piece.turns or not p.turned  # turned only where its grain lets it
            assert p.x >= -E and p.y >= -E and p.x + p.dx <= L + E and p.y + p.dy <= W + E
            rects.append((p.x, p.y, p.dx, p.dy))
        for i, a in enumerate(rects):
            for b in rects[i + 1:]:
                assert _apart(a, b, kerf), (a, b)
        for f in s.free:
            assert f[0] >= -E and f[1] >= -E and f[0] + f[2] <= L + E and f[1] + f[3] <= W + E
            assert not any(_overlap(f, r) for r in rects), (f, rects)
        ex, ey = max(r[0] + r[2] for r in rects), max(r[1] + r[3] for r in rects)
        smaller = [z for z in sold_ if z[0] * z[1] < L * W - E and ex <= z[0] + E and ey <= z[1] + E]
        assert not smaller, (s.size, smaller)  # the smallest size sold that holds it
        assert 0 < s.yield_ <= 1 + E and math.isclose(s.used + s.offcut, L * W)


@given(st.floats(20, 3000), st.floats(5, 120), st.sampled_from(DIAMETERS), st.booleans())
def test_nail_row_keeps_its_fewest_within_the_spacings(length, width, d, on_edge):
    # a member `width` wide under a 1220mm-wide sheet `length` long, along its grain; on the sheet's edge or its middle
    half = 610.0
    y0 = -half if on_edge else -width / 2
    poly = [(0.0, y0), (length, y0), (length, y0 + width), (0.0, y0 + width)]
    outline = [(0.0, -half), (length, -half), (length, half), (0.0, half)]
    row = rules.nail_row(poly, (1.0, 0.0), outline, d)
    assert row.edge == on_edge and row.most == (rules.EDGE_MOST if on_edge else rules.FIELD_MOST)
    if row.fewest == 0:
        assert row.room == 0
        return
    assert 1 <= row.fewest <= row.room and row.usable <= length + E
    if row.fewest > 1:
        assert row.usable / (row.fewest - 1) <= row.most + E  # the fewest keep within the most
    assert row.room == 1 or row.usable / (row.room - 1) >= row.least - E  # and the room keeps the least
