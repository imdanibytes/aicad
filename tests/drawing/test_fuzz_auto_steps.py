"""Fuzz of the automatic step dimensions and the flat view (2026-10-27): a floor with up to three ribs and bosses at
random places and sizes, the part placed at a random quarter turn: every solid face off the blank's own is an
ordinate equal to `measure`'s box of that solid in the shop frame, every face on the blank's is covered by its
overall size, each boss's diameter is its own, and with every record placed the body lint is clean. A flat pattern's
bend lines (random, square to its edges or not): each square one gets one ordinate from the blank's corner, equal to
its offset, one per value per edge, and a slanted one is noted, never dimensioned."""
from types import SimpleNamespace

import pytest
from hypothesis import given
from hypothesis import strategies as st

from aicad import Assembly, Box, Cylinder, Part, build, deg, mm
from aicad.drawing.lint import undimensioned_body
from aicad.drawing.model import Seg, View2D
from aicad.drawing.kernel.drawing_auto import auto_dims, body_needs, solid_items
from aicad.kits.sheet.kernel.drawing_flat import flat_dims
from aicad.kernel.shop_frame import shop_frame

# ribs across the floor's front half, bosses on its back half: none swallows another
rib = st.tuples(st.integers(-4, 4), st.integers(2, 8), st.integers(3, 20))  # x cell, width, height
boss = st.tuples(st.integers(-3, 3), st.integers(0, 2), st.integers(2, 6), st.integers(3, 15))  # x, y cells, r, h


@given(st.lists(rib, max_size=2, unique_by=lambda t: t[0]), st.lists(boss, max_size=2, unique_by=lambda t: t[0]),
       st.integers(0, 3))
def test_every_step_is_an_ordinate_of_its_solids_box(ribs, bosses, quarter):
    class Body(Part):
        process = "cnc"
        material = "aluminium_6061"

        def build(self):
            self.floor = Box(120 * mm, 60 * mm, 8 * mm)
            for i, (x, w, h) in enumerate(ribs):
                setattr(self, f"rib{i}", Box(w * mm, 20 * mm, h * mm).at(x * 12 * mm, -20 * mm, 8 * mm))
            for i, (x, y, r, h) in enumerate(bosses):
                setattr(self, f"boss{i}", Cylinder(r * mm, h * mm).at(x * 15 * mm, (y * 5 + 12) * mm, 8 * mm))

    class Holder(Assembly):
        def build(self):
            self.body = Body().at(0 * mm, 0 * mm, 0 * mm, turn=quarter * 90 * deg)

    r = build(Holder(), checks=False)
    node = r.built.children["body"]
    frame = shop_frame(node, r.profile)
    items, notes = solid_items(r, node, frame)
    assert not notes
    records, _, _ = auto_dims(r, node, r.built, frame, r.profile, ("front", "top", "right"), solids=(items, notes))
    size = frame.size
    by = {it["item"]: it for it in items}
    keys = set()
    for rec in records:
        keys |= set(rec.get("covers", ()))
        if rec["kind"] != "ordinate":
            continue
        for key in rec["covers"]:
            parts = key.split(" ")
            if parts[0] == "corner" and parts[1] in by and parts[3] in ("lo", "hi"):
                k = "xyz".index(parts[2])
                got = by[parts[1]][parts[3]][k]
                assert abs(got - rec["value"]) < 1e-6, (key, got, rec["value"])
                assert 1e-6 < got < size[k] - 1e-6  # never a face on the blank's own
    for it in items:
        for k, ax in enumerate("xyz"):
            for end in ("lo", "hi"):
                v = it[end][k]
                on_blank = abs(v) <= 1e-6 or abs(v - size[k]) <= 1e-6
                if on_blank:
                    assert f"corner {it['item']} {ax} {end}" in keys
        if it["round"] is not None:
            assert any(rec.get("what") == "diameter" and rec["sized"] == (it["item"],) and
                       abs(rec["value"] - it["round"][1]) < 1e-9 for rec in records)
    placed = [{**rec, "placed": "drawn"} for rec in records]
    solids = [(f.path, 1) for f in node.part.features if f.path in {it["feature"] for it in items}]
    assert undimensioned_body(node.part.path, solids, [], auto=placed, needs=body_needs(items, node)) == []


line = st.tuples(st.sampled_from(("v", "h", "slant")), st.integers(1, 99), st.integers(1, 99))


@given(st.lists(line, min_size=1, max_size=6))
def test_each_square_bend_line_is_one_ordinate_from_the_blanks_corner(lines):
    bends, want = [], {"bottom": set(), "left": set()}
    for kind, a, b in lines:
        if kind == "v":
            bends.append(SimpleNamespace(line=((float(a), 0.0), (float(a), 100.0))))
            want["bottom"].add(float(a))
        elif kind == "h":
            bends.append(SimpleNamespace(line=((0.0, float(a)), (100.0, float(a)))))
            want["left"].add(float(a))
        else:
            bends.append(SimpleNamespace(line=((float(a), 0.0), (float(b) + 0.5, 100.0))))
    edges = [Seg((0.0, 0.0), (100.0, 0.0)), Seg((100.0, 0.0), (100.0, 100.0)), Seg((100.0, 100.0), (0.0, 100.0)),
             Seg((0.0, 100.0), (0.0, 0.0))]
    view = View2D.of("flat", edges)
    records, marks, notes = flat_dims(view, SimpleNamespace(bends=bends), 3)
    assert [m.ref for m in marks] == [("auto", 3 + i) for i in range(len(records))]
    for edge in ("bottom", "left"):
        got = [r["value"] for r in records if r["kind"] == "ordinate" and r["edge"] == edge and not r["origin"]]
        assert sorted(got) == pytest.approx(sorted(want[edge]))
        assert len(got) == len(set(got))
    assert len(notes) == sum(1 for k, _, _ in lines if k == "slant")
    assert sorted(r["value"] for r in records if r["kind"] == "size") == [100.0, 100.0]
