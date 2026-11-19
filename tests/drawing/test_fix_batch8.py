"""M9 fix batch 8 (the after-probe): a crowded view (hole ids running together, holes whose marks meet, texts that
overlap) counts like a dropped mark in the sheet and scale search, and what is still crowded is noted; a declared
distance replaces the automatic size it repeats; a half bore's id sits by its arc, not in the empty space below the
part; a body joined from several solids that no `Dim` names is an `undimensioned-body` info, and `drawings.md` says
what is dimensioned automatically."""
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st

from aicad import Auto, Box, Dim, Holes, Part, build, mm, xyz
from aicad.drawing import sheet as sheets
from aicad.drawing.dimension import LabelMark
from aicad.drawing.lint import BODY_CODE, undimensioned_body
from aicad.drawing.model import Arc, Seg, Text
from aicad.drawing.place import APART, READ, _close_holes, _text_clashes, meets, place_marks, text_box
from aicad.drawing.kernel.drawing import part_drawing, without_repeats
from aicad.drawing.kernel.drawing_export import index_md

# --- crowding counts in the search (fix 1) -------------------------------------------------------------------------


def _row(n: int, pitch: float, r: float = 0.5) -> list:
    return [LabelMark((5.0 + i * pitch, 5.0), f"A{i + 1}", r) for i in range(n)]


def test_ids_running_together_are_crowded_at_a_small_scale_and_clean_at_a_large_one():
    marks = _row(12, 5.0)
    box = (0.0, 0.0, 70.0, 10.0)
    small = place_marks(box, marks, (0.0, 0.0), 0.2, name="top")
    assert small.crowded > 0 and len([n for n in small.notes if n.startswith("crowded: ")]) == small.crowded
    big = place_marks(box, marks, (0.0, 0.0), 2.0, name="top")
    assert big.crowded == 0 and not [n for n in big.notes if n.startswith("crowded")]
    ids = [t for t in big.prims if isinstance(t, Text) and t.text.startswith("A")]
    assert len(ids) == 12
    boxes = [text_box(t) for t in ids]
    assert not any(meets(a, b, READ - 1e-6) for i, a in enumerate(boxes) for b in boxes[:i])


def test_holes_whose_marks_meet_on_the_sheet_are_crowded_unless_they_meet_in_the_model():
    pair = [LabelMark((0.0, 0.0), "A1", 2.0), LabelMark((7.0, 0.0), "B1", 2.0)]  # 3mm apart in the model
    assert [(a, b) for a, b, _ in _close_holes(pair, 0.2)] == [("A1", "B1")]  # 0.6mm on the sheet
    assert _close_holes(pair, 1.0) == []
    touching = [LabelMark((0.0, 0.0), "A1", 2.0), LabelMark((4.0 + APART / 2, 0.0), "B1", 2.0)]
    assert _close_holes(touching, 0.2) == []  # under APART apart: no scale parts them, so never counted


def test_overlapping_texts_are_found():
    a, b, c = Text((0.0, 0.0), "M5 THRU", 3.5), Text((5.0, 1.0), "A1", 2.5), Text((40.0, 0.0), "B1", 2.5)
    assert _text_clashes([a, b, c]) == [("M5 THRU", "A1")]


class Rail(Part):
    """A 240mm bar with a row of 20 M3 clearance holes 12mm apart: at 1:2 their ids run together."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(240 * mm, 30 * mm, 8 * mm)
        self.row = Holes(3.4 * mm, at=[xyz(x=(-114 + 12 * i) * mm, y=0 * mm) for i in range(20)]).through(
            self.body.top)


def test_a_crowded_part_climbs_to_a_scale_where_nothing_is_crowded():
    r = build(Rail(), checks=False)
    sheet, notes = part_drawing(r, "rail", r.profile)
    assert not [n for n in notes if n.startswith(("crowded", "texts overlap", "not placed"))], notes
    assert sheets.scale_value(sheets.parse_scale(sheet.scale)) >= 1.0
    texts = [p for v in sheet.views for p in v.prims if isinstance(p, Text)]
    assert _text_clashes(texts) == []


def test_crowding_left_at_a_forced_scale_is_noted():
    r = build(Rail(), checks=False)
    sheet, notes = part_drawing(r, "rail", r.profile, scale="1:5")
    assert sheet.scale == "1:5" and [n for n in notes if n.startswith("crowded")]


# --- a declared distance replaces the automatic size it repeats (fix 2) --------------------------------------------


class Slab(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 8 * mm)
        self.h = Holes(5 * mm, at=[xyz(x=-10 * mm, y=0 * mm)]).through(self.body.top)

    def drawing(self):
        yield Dim.distance(self.body.top, self.body.bottom)  # the overall Z size, again


def test_a_declared_distance_replaces_the_automatic_size_it_repeats():
    r = build(Slab(), checks=False)
    sheet, _ = part_drawing(r, "slab", r.profile)
    (dim,) = sheet.dims
    assert abs(dim["value"] - 8.0) < 1e-9 and dim["placed"] == "drawn"
    sizes = [x for x in sheet.auto if x["kind"] == "size"]
    assert sorted(x["axis"] for x in sizes) == ["x", "y"]  # z's 8 is the declared one's
    eights = [p for v in sheet.views for p in v.prims if isinstance(p, Text) and p.text == "8"]
    assert len(eights) == 1
    assert all(x["placed"] in ("drawn", "table") for x in sheet.auto)  # the refs follow the records left


def _size(axis: int, lo: float, hi: float, value=None) -> dict:
    e = [0.0, 0.0, 0.0]
    e[axis] = 1.0
    a, b = [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    a[axis], b[axis] = lo, hi
    return {"kind": "size", "a_pt": tuple(a), "b_pt": tuple(b), "direction": tuple(e),
            "value": hi - lo if value is None else value, "covers": (f"sized k {'xyz'[axis]}",)}


@settings(deadline=None, suppress_health_check=[HealthCheck.too_slow])
@given(axis=st.integers(0, 2), lo=st.floats(-200, 200), span=st.floats(0.5, 300), flip=st.booleans(),
       off=st.sampled_from([0.0, 1e-3, 0.5]), across=st.floats(-50, 50))
def test_fuzz_a_repeat_is_dropped_exactly_when_its_span_is_the_declared_ones(axis, lo, span, flip, off, across):
    """The invariant: an automatic size is dropped iff a declared distance spans the same interval along the same
    direction (either sense, anywhere across it) with the same value; the marks' refs then follow."""
    from aicad.drawing.dimension import DimMark

    auto = [_size(0, 0.0, 10.0), _size(axis, lo, lo + span)]
    d = _size(axis, lo + off, lo + span + off)
    a, b = list(d["a_pt"]), list(d["b_pt"])
    a[(axis + 1) % 3] = b[(axis + 1) % 3] = across
    if flip:
        a, b = b, a
    dec = {**d, "kind": "distance", "a_pt": tuple(a), "b_pt": tuple(b),
           "direction": tuple(-c for c in d["direction"]) if flip else d["direction"]}
    marks = {"top": [DimMark("linear", "10", (0, 0), (10, 0), (1, 0), ref=("auto", 0)),
                     DimMark("linear", "s", (0, 0), (0, 1), (0, 1), ref=("auto", 1))]}
    got, got_marks, covers = without_repeats(auto, marks, [dec])
    want = [i for i, x in enumerate(auto) if all(abs(p - q) <= 1e-6 for p, q in zip(x["direction"], d["direction"]))
            and abs(x["a_pt"][axis] - (lo + off)) <= 1e-6 and abs(x["b_pt"][axis] - (lo + span + off)) <= 1e-6
            and abs(x["value"] - dec["value"]) <= 1e-6]
    assert [x for i, x in enumerate(auto) if i not in want] == got
    if want:
        assert covers == {0: tuple(c for i in want for c in auto[i]["covers"])}
        assert [m.ref for m in got_marks["top"]] == [("auto", i) for i in range(len(got))]
    else:
        assert got_marks == marks and covers == {}


# --- a half bore's id by its arc (fix 3) ---------------------------------------------------------------------------


def test_a_half_bores_id_sits_by_its_arc_not_below_the_part():
    """P14 (the clamp cap): a 52mm bore centred on the part's bottom edge; the view's box runs below it (its centre
    line), but its id belongs by the drawn arc, above the edge."""
    lines = [Seg((0.0, 0.0), (16.0, 0.0), "visible"), Seg((68.0, 0.0), (84.0, 0.0), "visible"),
             Seg((84.0, 0.0), (84.0, 31.0), "visible"), Seg((84.0, 31.0), (0.0, 31.0), "visible"),
             Seg((0.0, 31.0), (0.0, 0.0), "visible"), Arc((42.0, 0.0), 26.0, 0.0, 180.0, "visible")]
    got = place_marks((0.0, -28.0, 84.0, 33.0), [LabelMark((42.0, 0.0), "A1", 26.0)], (0.0, 0.0), 1.0, lines)
    (t,) = [p for p in got.prims if isinstance(p, Text) and p.text == "A1"]
    assert text_box(t)[1] > 0.0 and got.crowded == 0


# --- the body's steps are reported (fix 4) -------------------------------------------------------------------------


class Ribbed(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.floor = Box(100 * mm, 60 * mm, 10 * mm)
        self.rib = Box(10 * mm, 60 * mm, 20 * mm).at(40 * mm, 0 * mm, 10 * mm)


class RibbedBare(Ribbed):  # no automatic dimensions: the steps only a Dim gives
    def drawing(self):
        yield Auto(False)


class RibbedDeclared(RibbedBare):
    def drawing(self):
        yield Auto(False)
        yield Dim.distance(self.floor.top, self.floor.bottom)
        yield Dim.distance(self.rib.left, self.rib.right)


def test_a_body_of_joined_solids_whose_steps_nothing_dimensions_is_an_undimensioned_body_info():
    r = build(RibbedBare(), checks=False)
    sheet, _ = part_drawing(r, "ribbed_bare", r.profile)
    (f,) = [d for d in sheet.findings if d.code == BODY_CODE]
    assert "joins 2 solids (floor, rib)" in f.message and "drawing()" in f.message and f.level == "info"
    for cls in (RibbedDeclared, Ribbed):  # a Dim naming each solid; the automatic step dimensions (2026-10-27)
        r = build(cls(), checks=False)
        sheet, _ = part_drawing(r, r.built.part.path, r.profile)
        assert not [d for d in sheet.findings if d.code == BODY_CODE], cls
    r = build(Slab(), checks=False)  # one solid: nothing to say
    assert not [d for d in part_drawing(r, "slab", r.profile)[0].findings if d.code == BODY_CODE]


def test_undimensioned_body_names_the_solids_no_dim_names():
    solids = [("p.floor", 1), ("p.ribs", 2)]
    (d,) = undimensioned_body("p", solids, [{"located": ("p.floor",), "sized": (), "placed": "drawn"}])
    assert "joins 3 solids (floor, ribs x2)" in d.message and "walls and steps of ribs are not dimensioned" in d.message
    assert undimensioned_body("p", solids, [{"located": ("p.floor", "p.ribs"), "sized": (), "placed": "drawn"}]) == []
    assert undimensioned_body("p", solids, [{"located": ("p.floor", "p.ribs"), "sized": (),
                                             "placed": "not placed"}])  # a Dim not placed names nothing
    assert undimensioned_body("p", [("p.body", 1)], []) == []


def test_drawings_md_says_what_is_dimensioned_automatically_and_counts_the_body():
    row = {"id": "P01", "number": "x-P01", "designation": "base", "sheet": "A3", "scale": "1:2", "files": [],
           "notes": [], "diagnostics": [{"code": "undimensioned-body", "message": "m"}]}
    md = index_md("x", [row], None)
    assert "Dimensioned automatically: the overall size, holes, pockets, fillets and chamfers, a body's walls and " \
        "steps" in md
    assert "| undimensioned | body | tolerance |" in md
    assert "| none (see GAPS.md) | 0 | 1 | 0 |" in md


# --- the review of batch 8 -----------------------------------------------------------------------------------------


class Fitted(Part):
    """An 80 x 40 plate with a limits dimension and an H7 bore: neither is crowding."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 40 * mm, 10 * mm)
        self.bore = Holes(8 * mm, at=[xyz(x=0 * mm, y=0 * mm)]).through(self.body.top)

    def drawing(self):
        yield Dim.distance(self.body.left, self.body.right, tol=(0.1 * mm, 0 * mm))
        yield Dim.diameter("bore", fit="H7")


def test_a_toleranced_dimensions_stacked_limits_are_not_crowding():
    from aicad.drawing.dimension import DimMark, dim_texts

    upper, lower = dim_texts((0.0, 0.0), "40 +0.1/0", 3.5, "middle")[1:]
    assert not meets(text_box(upper), text_box(lower))  # the stack's boxes clear
    got = place_marks((0.0, 0.0, 80.0, 40.0), [DimMark("linear", "40 +0.1/0", (0.0, 40.0), (80.0, 40.0), (1.0, 0.0),
                                                        ref=("dims", 0))], (0.0, 0.0), 1.0)
    assert got.crowded == 0 and not [n for n in got.notes if n.startswith(("crowded", "texts overlap"))]
    r = build(Fitted(), checks=False)
    sheet, notes = part_drawing(r, "fitted", r.profile)
    assert (sheet.size, sheet.scale) == ("A4", "1:1"), (sheet.size, sheet.scale, notes)
    assert not [n for n in notes if n.startswith(("crowded", "texts overlap"))], notes


class SlabRight(Slab):
    def drawing(self):
        yield Dim.distance(self.body.top, self.body.bottom, view="right")  # Z again, on another view


def test_a_declared_distance_on_another_view_replaces_nothing():
    r = build(SlabRight(), checks=False)
    sheet, _ = part_drawing(r, "slab_right", r.profile)
    assert sheet.dims[0]["view"] == "right" and sheet.dims[0]["placed"] == "drawn"
    assert sorted(x["axis"] for x in sheet.auto if x["kind"] == "size") == ["x", "y", "z"]


def test_a_declared_distance_not_placed_keeps_the_automatic_size(monkeypatch):
    from aicad.drawing import place

    linears = place._linears

    def no_declared(marks, *a):
        mine = [m for m in marks if m.ref and m.ref[0] == "dims"]
        prims, missed = linears([m for m in marks if m not in mine], *a)
        return prims, missed + mine

    monkeypatch.setattr(place, "_linears", no_declared)
    r = build(Slab(), checks=False)
    sheet, notes = part_drawing(r, "slab", r.profile)
    assert sheet.dims[0]["placed"] == "not placed"
    (z,) = [x for x in sheet.auto if x["kind"] == "size" and x["axis"] == "z"]
    assert z["placed"] == "drawn" and abs(z["value"] - 8.0) < 1e-9


def test_a_scale_dropping_a_mark_never_beats_one_drawing_all_crowded():
    def size_at(v):
        return (60 * v, 40 * v)
    # 1:1 drops one; 2:1 draws all with three crowded; 5:1 drops one: 2:1 (summing, 1:1 or 5:1 would win)
    counts = {1.0: (1, 0), 2.0: (0, 3), 5.0: (1, 0)}
    assert sheets.choose(size_at, largest=60, unplaced=lambda v: counts.get(v, (2, 0))) == ("A4", False, (2, 1))
    assert sheets._rank(3) == (3, 0)
