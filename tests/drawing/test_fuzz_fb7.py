"""M9 fix batch 7 fuzz: the placement's obstacle grid, made faster (`_Space._seg_entries` column by column with a box
pre-check, `_box_entries` a generator), still finds everything a test could meet: every entry whose box the padded
segment passes through, and the entries whose boxes meet a padded box (to a hair), each once."""
from hypothesis import given
from hypothesis import strategies as st

from aicad.drawing.place import _Space, seg_hits

coord = st.floats(-150, 150, allow_nan=False)
point = st.tuples(coord, coord)
size = st.floats(0.1, 40, allow_nan=False)


def _space(view, segs, texts):
    sp = _Space(view)
    for p, q in segs:
        sp.add_seg(p, q, "visible")
    for (x, y), (w, h) in texts:
        sp.add_text((x, y, x + w, y + h))
    return sp


def _entries(sp):
    seen = {}
    for es in sp.grid.values():
        for e in es:
            seen[id(e)] = e
    return list(seen.values())


@given(st.tuples(st.floats(-60, -1), st.floats(-60, -1), st.floats(1, 60), st.floats(1, 60)),
       st.lists(st.tuples(point, point), max_size=25), st.lists(st.tuples(point, st.tuples(size, size)), max_size=25),
       point, point, st.sampled_from([0.0, 0.2, 0.4]))
def test_a_segment_finds_every_entry_it_could_meet(view, segs, texts, p, q, pad):
    sp = _space(view, segs, texts)
    got = sp._near_seg(p, q, pad)
    assert len({id(e) for e in got}) == len(got)  # each once
    ids = {id(e) for e in got}
    for e in _entries(sp):
        if seg_hits(p, q, e[-1], pad):
            assert id(e) in ids, (e, p, q, pad)


@given(st.tuples(st.floats(-60, -1), st.floats(-60, -1), st.floats(1, 60), st.floats(1, 60)),
       st.lists(st.tuples(point, point), max_size=25), st.lists(st.tuples(point, st.tuples(size, size)), max_size=25),
       point, st.tuples(size, size), st.sampled_from([0.0, 0.4]))
def test_a_box_finds_exactly_the_entries_whose_boxes_meet_it(view, segs, texts, at, wh, pad):
    sp = _space(view, segs, texts)
    box = (at[0], at[1], at[0] + wh[0], at[1] + wh[1])
    got = sp._near(box, pad)
    assert len({id(e) for e in got}) == len(got)
    assert {id(e) for e in got} >= {id(e) for e in _entries(sp) if _touches(box, e[-1], pad)}
    assert {id(e) for e in got} <= {id(e) for e in _entries(sp) if _touches(box, e[-1], pad + 1e-6)}


def _touches(box, r, pad):
    """Whether `r` meets `box` grown by `pad`, edges included (the grid's pre-check is closed; `meets` is open)."""
    return r[0] <= box[2] + pad and box[0] - pad <= r[2] and r[1] <= box[3] + pad and box[1] - pad <= r[3]
