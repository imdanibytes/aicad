"""M9b Task 9 fuzz (spec §9, §16): a random view (a box, holes of random sizes, their ordinates, ids and callouts,
the overall sizes and a declared dimension across it) placed at a random scale: no two placed texts overlap, none
crosses the view's outline, and every dimension is either placed (drawn, or in the hole table) or listed `not
placed`."""
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad.drawing.dimension import CalloutMark, DimMark, LabelMark, OrdinateMark
from aicad.drawing.model import Text
from aicad.drawing.place import LABEL, READ, meets, place_marks, seg_hits, text_box


def _marks(w, h, holes, groups):
    """The marks `kernel.drawing_auto` makes for these holes (`(x, y, r)`), the callouts by `groups`."""
    marks = [DimMark("linear", f"{w:g}", (0.0, h), (w, h), (1.0, 0.0), expr="bbox(p)", ref=("auto", 0)),
             DimMark("linear", f"{h:g}", (w, 0.0), (w, h), (0.0, 1.0), expr="bbox(p)", ref=("auto", 1))]
    ids = []
    for i, (x, y, r) in enumerate(holes):
        hid = f"{'ABC'[groups[i]]}{i + 1}"
        ids.append(hid)
        marks.append(LabelMark((x, y), hid, r))
    n = 2
    for edge, k in (("bottom", 0), ("left", 1)):
        values = {}
        for (x, y, r), hid in zip(holes, ids):
            values.setdefault(round((x, y)[k], 6), []).append((hid, (x, y), r))
        values.setdefault(0.0, [])
        for v, got in sorted(values.items()):
            start = min(got, key=lambda g: g[1][1 - k]) if got else None
            marks.append(OrdinateMark(edge, v, f"{v:g}", start[1] if start else None, start[2] if start else 0.0,
                                      tuple(g[0] for g in got), False, "xy"[k], ("auto", n)))
            n += 1
    for g in sorted(set(groups)):
        mine = [i for i in range(len(holes)) if groups[i] == g]
        x, y, r = holes[mine[0]]
        marks.append(CalloutMark((x, y), f"{len(mine)}× ⌀{2 * r:g} THRU", r, tuple(ids[i] for i in mine), "+Z",
                                 ("auto", n)))
        n += 1
    if len(holes) > 1:
        (x0, y0, _), (x1, y1, _) = holes[0], holes[1]
        marks.append(DimMark("linear", f"{abs(x1 - x0):g}", (x0, y0), (x1, y1), (1.0, 0.0), expr="distance(a, b)",
                             ref=("dims", 0)))
    return marks


@st.composite
def views(draw):
    w, h = draw(st.integers(20, 400)), draw(st.integers(10, 300))
    n = draw(st.integers(0, 20))
    holes = []
    for _ in range(n):
        r = draw(st.sampled_from([1.25, 1.65, 2.75, 4.0, 6.0]))
        if w <= 2 * r + 2 or h <= 2 * r + 2:
            continue
        x = draw(st.integers(int(r) + 1, int(w - r) - 1))
        y = draw(st.integers(int(r) + 1, int(h - r) - 1))
        if all((x - a) ** 2 + (y - b) ** 2 > (r + c + 1) ** 2 for a, b, c in holes):
            holes.append((float(x), float(y), r))
    groups = [draw(st.integers(0, 2)) for _ in holes]
    s = draw(st.sampled_from([2.0, 1.0, 0.5, 0.2]))
    return float(w), float(h), holes, groups, s


@settings(deadline=None)
@given(views())
def test_placed_texts_never_meet_and_every_dimension_is_accounted_for(view):
    w, h, holes, groups, s = view
    marks = _marks(w, h, holes, groups)
    got = place_marks((0.0, 0.0, w, h), marks, (0.0, 0.0), s, name="top")
    texts = [p for p in got.prims if isinstance(p, Text)]
    boxes = [text_box(t) for t in texts]
    cells = [p for p in got.table_prims if isinstance(p, Text)]  # the table: a view of its own on the sheet
    for group in (texts, cells):
        bs = [text_box(t) for t in group]
        for i in range(len(bs)):
            for j in range(i):
                assert not meets(bs[i], bs[j]), (group[i], group[j])
    B = (0.0, 0.0, w * s, h * s)
    edges = (((B[0], B[1]), (B[2], B[1])), ((B[2], B[1]), (B[2], B[3])), ((B[2], B[3]), (B[0], B[3])),
             ((B[0], B[3]), (B[0], B[1])))
    for t, b in zip(texts, boxes):
        assert not any(seg_hits(p, q, b) for p, q in edges), t
    refs = [m.ref for m in marks if getattr(m, "ref", ())]
    assert set(got.outcomes) == set(refs)
    assert set(got.outcomes.values()) <= {"drawn", "table", "not placed"}
    missed = [m for m in marks if getattr(m, "ref", ()) and got.outcomes[m.ref] == "not placed"]
    listed = [n for n in got.notes if n.startswith("not placed:") and "hole id" not in n]
    assert len(listed) == len(missed)
    for m in missed:
        assert any((getattr(m, "expr", "") or m.text) in n for n in listed)
    dropped = [n for n in got.notes if "hole id" in n]
    assert got.unplaced == len(missed) + len(dropped)
    # fix batch 8: a hole id short of `READ` from another text is counted crowded and noted, as are close holes
    crowded = [n for n in got.notes if n.startswith(("crowded:", "texts overlap:"))]
    assert got.crowded == len(crowded)
    ids = {m.text for m in marks if isinstance(m, LabelMark)}
    loose = {n.split()[4] for n in crowded if n.startswith("crowded: the id of ")}
    for i, t in enumerate(texts):
        if t.text in ids and t.text not in loose and t.height == LABEL:
            assert not any(meets(boxes[i], boxes[j], READ - 1e-6) for j in range(len(texts))
                           if j != i and texts[j].text not in loose), t  # only a crowded id may come nearer
    # every hole is located: by an ordinate drawn, or by the hole table
    if got.table:
        assert {m.text for m in marks if isinstance(m, LabelMark)} <= {t.text for t in cells}
    else:
        for m in marks:
            if isinstance(m, OrdinateMark):
                assert got.outcomes[m.ref] == "drawn"
