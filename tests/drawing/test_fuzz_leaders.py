"""M9b fix batch 5 fuzz (spec §9): on a random view (`test_fuzz_place`'s), a callout's leader never runs through a
text; with none counted `crossed`, no two leaders (or shoulders) cross and none crosses a hole circle not its own;
every hole id reads as its own hole's; and the sheet choice (`choose(unplaced=)`) takes a step placing every mark
whenever one fits, never a smaller scale over a dropped mark than a fitting step that drops none."""
import math

from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.drawing import sheet as sheets
from aicad.drawing.dimension import LabelMark
from aicad.drawing.model import Text
from aicad.drawing.place import (
    _crosses,
    _natural,
    _seg_circle,
    place_marks,
    seg_hits,
    text_box,
)
from tests.drawing.test_fuzz_place import _marks, views


@settings(deadline=None)
@given(views())
def test_leaders_cross_no_text_and_nothing_hard_unless_counted(view):
    w, h, holes, groups, s = view
    marks = _marks(w, h, holes, groups)
    got = place_marks((0.0, 0.0, w, h), marks, (0.0, 0.0), s, name="top")
    boxes = [text_box(t) for t in got.prims if isinstance(t, Text)]
    for P, Q, S, _ in got.leaders:
        for a, b in ((P, Q), (Q, S)):
            assert not any(seg_hits(a, b, box, 0.1) for box in boxes), (a, b)
    if got.crossed == 0:
        segs = [(a, b) for P, Q, S, _ in got.leaders for a, b in ((P, Q), (Q, S))]
        for i, (a, b) in enumerate(segs):
            for c, d in segs[:i]:
                assert not _crosses(a, b, c, d)
        for P, Q, _, C in got.leaders:
            for x, y, r in holes:
                c = (x * s, y * s)
                if math.dist(c, C) > 1e-6:
                    assert not _seg_circle(P, Q, c, r * s)
    labels = {m.text: m for m in marks if isinstance(m, LabelMark)}
    for t in (p for p in got.prims if isinstance(p, Text) and p.text in labels):
        box = text_box(t)
        mid = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)
        m = labels[t.text]

        def gap(c, r, box=box):
            return math.hypot(max(box[0] - c[0], 0.0, c[0] - box[2]), max(box[1] - c[1], 0.0, c[1] - box[3])) - r

        C, R = (m.at[0] * s, m.at[1] * s), m.r * s
        for o in labels.values():
            if _natural(o.text)[0] != _natural(m.text)[0]:
                c, r = (o.at[0] * s, o.at[1] * s), o.r * s
                assert gap(c, r) > gap(C, R) or math.dist(mid, c) > math.dist(mid, C)


@settings(deadline=None)
@given(st.floats(50, 3000), st.floats(30, 2000), st.lists(st.integers(0, 3), min_size=5, max_size=5),
       st.sampled_from([None, 30.0, 400.0]))
def test_the_sheet_choice_never_lowers_the_scale_over_a_dropped_mark(w, h, drops, largest):
    by_scale = dict(zip((5.0, 2.0, 1.0, 0.5, 0.2), drops, strict=True))

    def size_at(v):
        return (w * v, h * v)

    def unplaced(v):
        return by_scale.get(v, 0)

    steps = sheets.ladder(largest)
    _, _, s = sheets.choose(size_at, largest=largest, unplaced=unplaced)
    k = sheets.scale_value(s)
    fits = [(t, n) for t, where in steps for n in sheets.ORDER if sheets._fit(size_at, n, t) is not None]
    if not fits:
        return
    clean = [(t, n) for t, n in fits if not unplaced(sheets.scale_value(t))]
    if clean:
        # every mark placed when any fitting step places them all
        assert not unplaced(k)
        # and no smaller scale than the first ladder step that holds the views on its own sheets with none dropped
        first = next(((t, n) for t, where in steps for n in where if sheets._fit(size_at, n, t) is not None
                      and not unplaced(sheets.scale_value(t))), None)
        if first is not None:
            assert k >= sheets.scale_value(first[0]) - 1e-12
    else:
        # fix batch 7: none places every mark: never below the first step that holds the views, the fewest dropped
        # from there up (enlargements up to 5:1 on any sheet included), the larger scale on a tie
        s0 = next(sheets.scale_value(t) for t, where in steps for n in where if sheets._fit(size_at, n, t) is not None)
        up = [sheets.scale_value(t) for t in sheets.SCALES if s0 - 1e-12 <= sheets.scale_value(t) <= 5 + 1e-12
              and any(sheets._fit(size_at, n, t) is not None for n in sheets.ORDER)]
        assert k >= s0 - 1e-12 and k in up
        clean_up = [v for v in up if not unplaced(v)]
        if clean_up:  # an enlargement placing every mark: the smallest such
            assert k == min(clean_up)
        else:
            assert (unplaced(k), -k) == min((unplaced(v), -v) for v in up)
