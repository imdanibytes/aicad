"""M9b Task 9 (spec §9): the placement rule, `drawing.place`: ordinates jogged apart along their edge, linear
dimensions in bands with the shortest nearest, a dimension that finds no band listed `not placed`, callouts on a
shoulder outside the view, and a dense view's holes in a hole table; `drawing.sheet` lays the tables out and marks
each record `placed`."""
from itertools import pairwise

from aicad.drawing import sheet
from aicad.drawing.dimension import CalloutMark, CutOutMark, DimMark, LabelMark, OrdinateMark
from aicad.drawing.model import Poly, Seg, Text, View2D
from aicad.drawing.place import BAND, FIRST, PITCH, MarkPlacement, meets, place_marks, spread, text_box
from aicad.drawing.sheet import Item


def test_spread_keeps_order_and_pitch_and_moves_the_least():
    assert spread([0.0, 10.0, 20.0], -5, 30) == [0.0, 10.0, 20.0]  # already apart: unmoved
    got = spread([10.0, 10.5, 11.0], 0, 30)
    assert got == [10.5 - PITCH, 10.5, 10.5 + PITCH]  # a cluster spreads about its mean
    got = spread([0.0, 0.5], 0, 30)
    assert got == [0.0, PITCH]  # clamped at the edge's end
    assert spread([0.0, 1.0, 2.0], 0, 2 * PITCH - 0.1) is None  # no room: None


def test_close_ordinates_are_jogged_with_kinked_lines():
    marks = [OrdinateMark("bottom", x, f"{x:g}", (x, 5.0), 1.0, (f"A{i}",), False, "x", ("auto", i))
             for i, x in enumerate((10.0, 11.0, 12.0, 40.0))]
    got = place_marks((0.0, 0.0, 60.0, 30.0), marks, (0.0, 0.0), 1.0)
    texts = sorted((p for p in got.prims if isinstance(p, Text)), key=lambda t: t.at[0])
    xs = [t.at[0] for t in texts]
    assert all(b - a >= PITCH - 1e-9 for a, b in pairwise(xs))
    assert sum(isinstance(p, Poly) for p in got.prims) >= 2  # the outer two of the three jogged
    assert not got.table and set(got.outcomes.values()) == {"drawn"}


def test_linear_dimensions_go_in_bands_shortest_nearest():
    marks = [DimMark("linear", "100", (0.0, 50.0), (100.0, 50.0), (1.0, 0.0), expr="long", ref=("auto", 0)),
             DimMark("linear", "30", (0.0, 40.0), (30.0, 40.0), (1.0, 0.0), expr="short", ref=("auto", 1))]
    got = place_marks((0.0, 0.0, 100.0, 50.0), marks, (0.0, 0.0), 1.0)
    level = {t.text: t.at[1] for t in got.prims if isinstance(t, Text)}
    assert level["30"] < level["100"]  # above the view, the shorter nearer
    assert abs((level["100"] - level["30"]) - BAND) < 1e-9 and abs(level["30"] - 50.0 - FIRST - 1.0) < 1e-9


def test_a_dimension_with_no_free_band_is_listed_not_placed():
    marks = [DimMark("linear", f"{i}", (0.0, 50.0), (100.0, 50.0), (1.0, 0.0), expr=f"d{i}", ref=("dims", i))
             for i in range(16)]  # the same span sixteen times: seven bands a side
    got = place_marks((0.0, 0.0, 100.0, 50.0), marks, (0.0, 0.0), 1.0)
    missed = [r for r, v in got.outcomes.items() if v == "not placed"]
    assert len(missed) == 16 - 14 == got.unplaced
    assert sorted(got.notes) == sorted(f"not placed: d{r[1]}" for r in missed)


def test_a_callout_sits_outside_the_view_on_a_shoulder():
    marks = [CalloutMark((20.0, 20.0), "2× ⌀5.5 THRU", 2.75, ("A1", "A2"), "+Z", ("auto", 0)),
             LabelMark((20.0, 20.0), "A1", 2.75)]
    got = place_marks((0.0, 0.0, 80.0, 60.0), marks, (0.0, 0.0), 1.0)
    [t] = [p for p in got.prims if isinstance(p, Text) and p.text.startswith("2×")]
    assert not meets(text_box(t), (0.0, 0.0, 80.0, 60.0))
    shoulders = [p for p in got.prims if isinstance(p, Seg) and abs(p.a[1] - p.b[1]) < 1e-9 and
                 abs(abs(p.a[0] - p.b[0]) - 5.0) < 1e-9]
    assert shoulders


def test_two_holes_are_close_whatever_lies_between_their_centres():
    from aicad.drawing.place import _close_holes

    small_between = [LabelMark((0.0, 0.0), "A", 1.0), LabelMark((10.0, 0.0), "B", 1.0),
                     LabelMark((15.0, 0.0), "C", 11.5)]
    assert ("A", "C", 1.25) in _close_holes(small_between, 0.5)


def test_a_dense_view_locates_its_cut_outs_by_a_table():
    """More cut-outs than ordinates read for: each by its id, its corner and its size, those alike sized once."""
    at = [(10.0 * i, 20.0 * j) for i in range(8) for j in range(2)]
    marks = [CutOutMark((x + 2, y + 2), f"A{i + 1}", (("x", f"{x:g}"), ("y", f"{y:g}")), "4 × 4 THRU", ("auto", i))
             for i, (x, y) in enumerate(at)]
    got = place_marks((0.0, 0.0, 80.0, 30.0), marks, (0.0, 0.0), 1.0)
    cells = [p.text for p in got.table_prims if isinstance(p, Text)]
    assert set(got.outcomes.values()) == {"table"} and {"Cut-out", "X", "Y", "A1-A16", "4 × 4 THRU"} <= set(cells)
    assert cells.count("4 × 4 THRU") == 1 and {"A1", "A16"} <= {p.text for p in got.prims if isinstance(p, Text)}
    few = place_marks((0.0, 0.0, 80.0, 30.0), marks[:4], (0.0, 0.0), 1.0)
    assert not few.table_prims


def test_compose_keeps_the_better_of_its_two_layouts(monkeypatch):
    def placed(box, marks, origin, s, lines=(), name="", keep=(), table_on_cross=False):
        lost = 2 if table_on_cross else 0
        return MarkPlacement(prims=(), notes=("second",) if table_on_cross else ("first",), outcomes={}, unplaced=lost,
                             table=table_on_cross, extent=(0.0, 0.0, 10.0, 10.0), crossed=0 if table_on_cross else 1,
                             crowded=0)

    monkeypatch.setattr(sheet, "place_marks", placed)
    view = View2D.of("top", [Poly(((0.0, 0.0), (10.0, 0.0), (10.0, 10.0), (0.0, 10.0), (0.0, 0.0)))])
    item = Item("top", view, (0, 0), marks=(DimMark("linear", "10", (0, 0), (10, 0), (1, 0)),))
    assert "first" in sheet.compose((item,), {"title": "t"}, sheet="A4", scale=(1, 1)).notes


def _dense(n=16):
    holes = [(10.0 + 10 * (i % 8), 10.0 + 20 * (i // 8)) for i in range(n)]
    marks = [LabelMark(h, f"A{i + 1}", 1.5) for i, h in enumerate(holes)]
    k = 0
    for edge, j in (("bottom", 0), ("left", 1)):
        for v in sorted({h[j] for h in holes}):
            ids = tuple(f"A{i + 1}" for i, h in enumerate(holes) if h[j] == v)
            marks.append(OrdinateMark(edge, v, f"{v:g}", None, 0.0, ids, False, "xy"[j], ("auto", k)))
            k += 1
    marks.append(CalloutMark(holes[0], f"{n}× ⌀3 THRU", 1.5, tuple(f"A{i + 1}" for i in range(n)), "+Z",
                             ("auto", k)))
    return marks


def test_a_dense_view_locates_its_holes_by_a_table():
    got = place_marks((0.0, 0.0, 100.0, 50.0), _dense(), (0.0, 0.0), 1.0)
    assert got.table and set(got.outcomes.values()) == {"table"}
    cells = [p.text for p in got.table_prims if isinstance(p, Text)]
    assert {"Hole", "X", "Y", "Holes", "Size", "A1-A16", "16× ⌀3 THRU"} <= set(cells)
    assert {f"A{i}" for i in range(1, 17)} <= set(cells)
    drawn = [p.text for p in got.prims if isinstance(p, Text)]
    assert {f"A{i}" for i in range(1, 17)} <= set(drawn) and "16× ⌀3 THRU" not in drawn


def test_compose_lays_the_table_out_and_marks_the_records():
    view = View2D.of("top", [Poly(((0.0, 0.0), (100.0, 0.0), (100.0, 50.0), (0.0, 50.0), (0.0, 0.0)))])
    marks = _dense()
    items = [Item("top", view, (0, 0), marks=tuple(marks))]
    auto = tuple({"kind": type(m).__name__} for m in marks if getattr(m, "ref", ()))
    sh = sheet.compose(items, {}, auto=auto)
    assert [v.key for v in sh.views] == ["top", "top holes"]
    t, h = sh.view("top").box, sh.view("top holes").box
    assert not meets(t, h)  # the table is clear of the view
    assert {r["placed"] for r in sh.auto} == {"table"}
