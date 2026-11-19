"""M9 fuzz (spec §1, Principle 3): `drawing_views`' hidden-line coverage. A hidden line behind visible lines along it
keeps exactly the gaps between them (less `COINCIDE` at each side), wherever the picture is turned and moved; and
hidden lines that overlap give the same pieces in any order."""
import math

from hypothesis import given
from hypothesis import strategies as st

from aicad.drawing.model import Seg, canonical
from aicad.drawing.kernel.drawing_views import COINCIDE, _dedupe, _Grid

LENGTH = 80


def _place(x, y, turn, at):
    c, s = math.cos(turn), math.sin(turn)
    return (at[0] + c * x - s * y, at[1] + s * x + c * y)


cuts = st.lists(st.integers(0, LENGTH), min_size=2, max_size=10, unique=True).map(sorted).filter(
    lambda xs: len(xs) % 2 == 0)
turn = st.floats(0, 2 * math.pi, allow_nan=False)
at = st.tuples(st.floats(-200, 200, allow_nan=False), st.floats(-200, 200, allow_nan=False))


@given(cuts, turn, at)
def test_the_hidden_line_keeps_the_gaps(xs, t, o):
    spans = list(zip(xs[::2], xs[1::2]))  # visible, each 1mm or more long and 1mm or more apart
    visible = [Seg(_place(a, 0, t, o), _place(b, 0, t, o)) for a, b in spans]
    gaps, x = [], 0.0
    for a, b in spans:
        if a > x:
            gaps.append((x + (COINCIDE if x > 0 else 0.0), a - COINCIDE))
        x = b
    if x < LENGTH:
        gaps.append((x + COINCIDE, float(LENGTH)))
    got = _dedupe([Seg(_place(0, 0, t, o), _place(LENGTH, 0, t, o), "hidden")], _Grid(visible))
    # back into the line's own coordinate
    c, s = math.cos(t), math.sin(t)
    pieces = sorted(sorted(((p.a[0] - o[0]) * c + (p.a[1] - o[1]) * s, (p.b[0] - o[0]) * c + (p.b[1] - o[1]) * s))
                    for p in got)
    assert len(pieces) == len(gaps)
    for (a, b), (ga, gb) in zip(pieces, gaps):
        assert abs(a - ga) < 2e-3 and abs(b - gb) < 2e-3


@given(st.lists(st.tuples(st.integers(0, 60), st.integers(1, 30)), min_size=1, max_size=6), st.randoms(
    use_true_random=False))
def test_overlapping_hidden_lines_any_order(spans, rnd):
    lines = [Seg((a, 0), (a + n, 0), "hidden") for a, n in spans]
    other = list(lines)
    rnd.shuffle(other)
    first = canonical(_dedupe(lines, _Grid([])))
    assert first == canonical(_dedupe(other, _Grid([])))
    union = set()
    for a, n in spans:
        union |= set(range(2 * a, 2 * (a + n)))  # half-mm cells
    drawn = sum(math.dist(p.a, p.b) for p in first)
    assert abs(drawn - len(union) / 2) < 0.02 * len(spans)  # each overlap drawn once (less COINCIDE at a join)
