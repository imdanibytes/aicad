"""M9b Task 8 fuzz (spec §8, §16): a plate with random hole layouts (one to three `Holes` features of random kinds,
from its top or its bottom, at distinct cells of a 10mm grid, the plate placed at a random quarter turn): every hole
of the hole table is located once on each edge of its view, at its mouth within 1e-6, and called out exactly once;
every ordinate value is distinct per edge; the overall sizes are the shop blank's. Task 10 (spec §10): with every
record placed, no feature is undimensioned; with one callout not placed, its feature alone is "not sized"."""
import numpy as np
import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import M3, M4, Assembly, Box, Holes, Part, build, deg, hole, mm, xyz
from aicad.drawing.lint import undimensioned
from aicad.drawing.kernel.drawing_auto import auto_dims, cut_items, features
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.shop_frame import shop_frame

KINDS = ("clearance", "tapped", "plain", "counterbore")
cells = st.lists(st.tuples(st.integers(0, 13), st.integers(0, 6)), min_size=1, max_size=6, unique=True)
feature = st.tuples(st.sampled_from(KINDS), st.booleans(), cells)


def _spec(kind):
    if kind == "clearance":
        return (hole.clearance(M3),)
    if kind == "tapped":
        return (hole.tapped(M4), 6 * mm)
    if kind == "counterbore":
        return (hole.clearance(M3, seat="counterbore"),)
    return (4 * mm,)


@given(st.lists(feature, min_size=1, max_size=3), st.integers(0, 3), st.integers(0, 99))
def test_every_hole_is_located_once_and_called_out_once(feats, quarter, drop):
    used = set()
    layout = []
    for kind, bottom, got in feats:  # the features' cells kept apart, so no two holes merge
        mine = [c for c in got if c not in used]
        used |= set(mine)
        if mine:
            layout.append((kind, bottom, mine))
    if not layout:
        return

    class Plate(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.body = Box(150 * mm, 80 * mm, 10 * mm)
            for i, (kind, bottom, mine) in enumerate(layout):
                face = self.body.bottom if bottom else self.body.top
                at = [xyz(x=(-65 + 10 * cx) * mm, y=(-30 + 10 * cy) * mm) for cx, cy in mine]
                setattr(self, f"h{i}", Holes(*_spec(kind), at=at).through(face))

    class Holder(Assembly):
        def build(self):
            self.p = Plate().at(10 * mm, 20 * mm, 0 * mm, turn=90 * quarter * deg)

    r = build(Holder(), checks=False)
    node = r.built.children["p"]
    frame = shop_frame(node, r.profile)
    rows, _ = hole_rows(node, frame, r.profile, {}, assembly=r.built)
    assert len(rows) == sum(len(m) for _, _, m in layout)
    records, marks, notes = auto_dims(r, node, r.built, frame, r.profile, ["front", "top", "iso"])
    assert not notes
    ordinates = [x for x in records if x["kind"] == "ordinate"]
    for row in rows:
        for edge, k in (("bottom", 0), ("left", 1)):
            hits = [o for o in ordinates if o["view"] == "top" and o["edge"] == edge
                    and any(h["hole"] == row.hole for h in o["holes"])]
            assert len(hits) == 1, (row.hole, edge)
            assert hits[0]["axis"] == "xy"[k]
            assert hits[0]["value"] == pytest.approx((row.x, row.y)[k], abs=1e-6)
    keys = [(o["view"], o["edge"], round(o["value"], 6)) for o in ordinates]
    assert len(keys) == len(set(keys))
    called = [h for x in records if x["kind"] == "callout" for h in x["holes"]]
    assert sorted(called) == sorted(row.hole for row in rows)
    sizes = sorted(x["value"] for x in records if x["kind"] == "size")
    assert sizes == pytest.approx(sorted(frame.size), abs=1e-9)
    assert np.allclose(sorted(frame.size), [10, 80, 150])
    assert sum(len(v) for v in marks.values()) >= len(ordinates) + len(rows)
    placed = [{**x, "placed": "drawn"} for x in records]
    found = features(node, r.built, rows, cut_items(r, node, frame)[0])
    assert undimensioned(node.part.path, found, placed, []) == []
    calls = [j for j, x in enumerate(placed) if x["kind"] == "callout"]
    i = calls[drop % len(calls)]
    placed[i] = {**placed[i], "placed": "not placed"}
    got = undimensioned(node.part.path, found, placed, [])
    assert [d.message for d in got] == [f"{placed[i]['feature']}: not sized"]
