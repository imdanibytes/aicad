"""M9b Task 8 (spec §8): a made part's automatic dimensions and callouts. The overall sizes equal `measure bbox(...)`
along the world axis each shop axis lies on; every hole of the hole table is located by exactly one ordinate on
each edge of the view that sees it end on, its value the table's mouth within 1e-6 and `measure <hole>.axis` turned
into the shop frame; the origin is marked 0; every hole is in exactly one callout (one per feature and face), its
table id printed beside it; a pocket's depth and plan sizes equal `measure`'s; a fillet and a chamfer get one
callout each; `Auto(False)` leaves them out. The callouts' golden strings, one per M6a hole variant."""
import pytest

from aicad import (
    M3,
    M3_HEATSET,
    M4,
    M5,
    M5_FLAT,
    Assembly,
    Auto,
    Box,
    Chamfer,
    Extrude,
    Fillet,
    Holes,
    Part,
    Sketch,
    build,
    deg,
    hole,
    mm,
    xyz,
)
from aicad.drawing import callouts
from aicad.drawing.dimension import CalloutMark, LabelMark, OrdinateMark, dim_prims
from aicad.drawing.model import Seg, Text
from aicad.fab.tables import HoleCall
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_dims import _Shop
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.measure_expr import measure
from aicad.kernel.shop_frame import shop_frame
from aicad.kits.wiring import Clip

AXES = "xyz"


class Plate(Part):
    """160 x 90 x 12: clearance and counterbored holes from the top, taps from the bottom, two taps in the +x end, a
    pocket in the top, a fillet on one vertical edge and a chamfer round the bottom."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(160 * mm, 90 * mm, 12 * mm)
        top = self.body.top
        self.cl = Holes(hole.clearance(M5), at=[xyz(x=-60 * mm, y=-30 * mm), xyz(x=60 * mm, y=-30 * mm),
                                                xyz(x=-60 * mm, y=30 * mm)]).through(top)
        self.cb = Holes(hole.clearance(M4, seat="counterbore"), at=[xyz(x=-20 * mm, y=0 * mm)]).through(top)
        self.under = Holes(hole.tapped(M4), 8 * mm, at=[xyz(x=20 * mm, y=-30 * mm), xyz(x=60 * mm, y=30 * mm)]
                           ).through(self.body.bottom)
        self.side = Holes(hole.tapped(M3), 6 * mm, at=[xyz(y=-20 * mm, z=6 * mm), xyz(y=20 * mm, z=6 * mm)]
                          ).through(self.body.right)
        self.pocket = Extrude(Sketch.rect(30 * mm, 20 * mm).on(top, offset=(20 * mm, 10 * mm)), 4 * mm, cut=True)
        self.round = Fillet(3 * mm, edges_between=(self.body.front, self.body.left))
        self.edge = Chamfer(1 * mm, edges_of=self.body.bottom)


class Turned(Assembly):
    """The plate turned 90° about z and lifted, so its shop axes lie on other world axes; a clip screwed to it."""

    def build(self):
        self.plate = Plate().at(300 * mm, -40 * mm, 25 * mm, turn=90 * deg)
        self.c = Clip("HT_MB4A", on=self.plate, face="+z", at=xyz(x=40 * mm, y=-5 * mm), along="x", fix="screw")


@pytest.fixture(scope="module")
def drawn():
    r = build(Turned(), checks=False)
    node, parent = r.built.children["plate"], r.built
    frame = shop_frame(node, r.profile)
    rows, _ = hole_rows(node, frame, r.profile, {}, assembly=parent)
    sheet, notes = part_drawing(r, "turned.plate", r.profile)
    return r, node, frame, rows, sheet, notes


def _of(sheet, kind):
    return [x for x in sheet.auto if x["kind"] == kind]


def test_overall_sizes_equal_measure_bbox(drawn):
    r, _, frame, _, sheet, _ = drawn
    sizes = [x for x in _of(sheet, "size") if x["expr"] == "bbox(turned.plate)"]
    assert [(x["axis"], x["view"]) for x in sizes] == [("x", "top"), ("y", "top"), ("z", "front")]
    got = measure(r, "bbox(turned.plate)")["value"]["size"]
    assert {x["world_axis"] for x in sizes} == {"x", "y", "z"} and sizes[0]["world_axis"] == "y"  # turned 90°
    for x in sizes:
        assert x["value"] == pytest.approx(got[AXES.index(x["world_axis"])]["value"], abs=1e-6), x
        assert x["value"] == pytest.approx(frame.size[AXES.index(x["axis"])], abs=1e-9)
        assert x["sized"] == ("turned.plate",)


def _views(row):
    return {"+Z": "top", "-Z": "top", "+X": "right"}[row.face]


def test_every_hole_is_located_once_on_each_edge_at_its_mouth(drawn):
    r, node, frame, rows, sheet, _ = drawn
    ordinates = _of(sheet, "ordinate")
    shop = _Shop(node, frame)
    for row in rows:
        view = _views(row)
        for edge in ("bottom", "left"):
            hits = [o for o in ordinates if o["view"] == view and o["edge"] == edge
                    and any(h["hole"] == row.hole for h in o["holes"])]
            assert len(hits) == 1, (row.hole, edge, hits)
            o = hits[0]
            k = AXES.index(o["axis"])
            assert o["value"] == pytest.approx((row.x, row.y, row.z)[k], abs=1e-6)
            assert row.call.feature in o["located"]
            if row.path:  # the hole's axis as measure gives it, turned into the shop frame
                axis = measure(r, f"{row.path}.axis")["value"]
                p = shop.point([c["value"] if isinstance(c, dict) else c for c in axis["point"]])
                assert o["value"] == pytest.approx(p[k], abs=1e-6), (row.path, o)
    assert {row.hole for row in rows if not row.path} == {"E1"}  # the clip's mount: no path names it alone


def test_one_ordinate_per_distinct_value_and_the_origin_marked_0(drawn):
    *_, sheet, _ = drawn
    ordinates = _of(sheet, "ordinate")
    keys = [(o["view"], o["edge"], round(o["value"], 6)) for o in ordinates]
    assert len(keys) == len(set(keys))
    for view, edge in {(o["view"], o["edge"]) for o in ordinates}:
        zero = [o for o in ordinates if (o["view"], o["edge"]) == (view, edge) and o["value"] == 0]
        assert len(zero) == 1 and zero[0]["origin"] and zero[0]["text"] == "0"
    # holes in line share one: the plate's three clearance holes stand on two x values and two y values
    top_x = {o["value"]: o for o in ordinates if (o["view"], o["edge"]) == ("top", "bottom")}
    assert {h["hole"] for h in top_x[20.0]["holes"]} == {"A1", "A2"}


def test_every_hole_is_called_out_once(drawn):
    *_, rows, sheet, _ = drawn
    got = _of(sheet, "callout")
    ids = [h for c in got for h in c["holes"]]
    assert sorted(ids) == sorted(r.hole for r in rows)
    texts = {(c["feature"], c["face"]): (c["text"], c["lead"], c["view"]) for c in got}
    assert texts == {
        ("turned.plate.cl", "+Z"): ("3× ⌀5.5 THRU", "A1", "top"),
        ("turned.plate.cb", "+Z"): ("⌀4.5 THRU, ⌴ ⌀8 ↧4.2", "B1", "top"),
        # fix batch 5: `top` sees -Z's holes from the far side, and says so
        ("turned.plate.under", "-Z"): ("2× M4×0.7 ↧8, tap drill ⌀3.3 ↧8, from -Z (far side)", "C1", "top"),
        ("turned.plate.side", "+X"): ("2× M3×0.5 ↧6, tap drill ⌀2.5 ↧6", "D1", "right"),
        ("turned.c mount", "+Z"): ("M3×0.5 ↧6, tap drill ⌀2.5 ↧7.5", "E1", "top"),
    }


def test_the_hole_ids_and_marks_are_drawn(drawn):
    *_, rows, sheet, _ = drawn
    texts = {(v.key, p.text) for v in sheet.views for p in v.prims if isinstance(p, Text)}
    for row in rows:
        assert (_views(row), row.hole) in texts, row.hole
    top = {p.text for p in sheet.view("top").prims if isinstance(p, Text)}
    assert {"3× ⌀5.5 THRU", "0", "160", "90"} <= top


def test_a_pocket_has_its_depth_and_its_corners_once(drawn):
    r, *_, sheet, _ = drawn
    pocket = [x for x in _of(sheet, "size") if x["sized"] == ("turned.plate.pocket",)]
    depth = [x for x in pocket if x["what"] == "depth"]
    assert len(depth) == 1 == len(pocket) and depth[0]["view"] in ("front", "right") and depth[0]["axis"] == "z"
    assert depth[0]["value"] == pytest.approx(
        measure(r, "distance(turned.plate.pocket.end, turned.plate.body.top)")["value"]["value"], abs=1e-6)
    # fix batch 5: dimensioned once, its plan by its floor's corners' ordinates (no plan sizes besides), which
    # locate and size it
    corners = [o for o in _of(sheet, "ordinate") if "turned.plate.pocket" in o["located"]]
    assert all("turned.plate.pocket" in o["sized"] for o in corners) and {o["view"] for o in corners} == {"top"}
    box = measure(r, "bbox(turned.plate.pocket.end)")["value"]["size"]
    spans = []
    for edge in ("bottom", "left"):
        vals = sorted(o["value"] for o in corners if o["edge"] == edge)
        assert len(vals) == 2
        spans.append(vals[1] - vals[0])
    assert sorted(spans) == pytest.approx(sorted(b["value"] for b in box if b["value"] > 1e-6)) == [20, 30]


def test_fillets_and_chamfers_get_one_callout_each(drawn):
    *_, sheet, _ = drawn
    edges = {x["feature"]: (x["text"], x["view"]) for x in _of(sheet, "edge")}
    # fix batch 5: in the view that sees the edge end on (the round's edge runs along z: `top`); a chamfer of a
    # face's edges is one closed loop, `C1`, not a count of the faces it made
    assert edges["turned.plate.round"] == ("R3", "top")
    assert edges["turned.plate.edge"][0] == "C1" and edges["turned.plate.edge"][1] in ("front", "right")


def test_every_record_names_what_it_covers(drawn):
    *_, sheet, _ = drawn
    for x in sheet.auto:
        assert x["auto"] and isinstance(x["located"], tuple) and isinstance(x["sized"], tuple)
        assert x["located"] or x["sized"] or x.get("origin"), x


def test_auto_false_leaves_only_the_declared():
    class Bare(Plate):
        def drawing(self):
            yield Auto(False)

    r = build(Bare(), checks=False)
    sheet, _ = part_drawing(r, "bare", r.profile)
    assert sheet.auto == () and not [p for v in sheet.views for p in v.prims if getattr(p, "text", "") == "0"]


# --- the marks ------------------------------------------------------------------------------------------------------


def test_an_ordinate_runs_out_past_its_edge_with_its_value_turned():
    box = (0.0, 0.0, 100.0, 50.0)
    seg, text = dim_prims(OrdinateMark("bottom", 30.0, "30", (30.0, 20.0), 2.0), box, (10.0, 10.0), 0.5)
    assert isinstance(seg, Seg) and seg.a[0] == seg.b[0] == pytest.approx(25.0)
    assert min(seg.a[1], seg.b[1]) == pytest.approx(10.0 - 8.0) and max(seg.a[1], seg.b[1]) < 20.0
    assert text.angle == 90.0 and text.anchor == "end" and text.text == "30"
    seg, text = dim_prims(OrdinateMark("left", 40.0, "40"), box, (10.0, 10.0), 0.5)
    assert seg.a[1] == seg.b[1] == pytest.approx(30.0) and min(seg.a[0], seg.b[0]) == pytest.approx(2.0)
    assert text.angle == 0.0 and text.anchor == "end"


def test_a_callout_and_a_label_sit_beside_their_hole():
    prims = dim_prims(CalloutMark((10.0, 10.0), "2× ⌀5.5 THRU", 2.75), None, (0.0, 0.0), 1.0)
    assert [p.text for p in prims if isinstance(p, Text)] == ["2× ⌀5.5 THRU"]
    [label] = dim_prims(LabelMark((10.0, 10.0), "A1", 2.75), None, (0.0, 0.0), 1.0)
    assert label.text == "A1" and label.at[0] > 12.0 and label.at[1] < 8.0 and label.height == 2.5


# --- the golden callouts, one per M6a hole variant ------------------------------------------------------------------


class Variants(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(200 * mm, 100 * mm, 20 * mm)
        top = self.body.top

        def at(i, j=0):
            return [xyz(x=(-90 + 18 * i) * mm, y=(-40 + 20 * j) * mm)]

        self.clear = Holes(hole.clearance(M5), at=at(0) + at(0, 1)).through(top)
        self.cbore = Holes(hole.clearance(M5, seat="counterbore"), at=at(1)).through(top)
        self.csink = Holes(hole.clearance(M5_FLAT, seat="countersink"), at=at(2)).through(top)
        self.tap_blind = Holes(hole.tapped(M4, thread_length=10 * mm), 14 * mm, at=at(3) + at(3, 1)).through(top)
        self.tap_thru = Holes(hole.tapped(M5), at=at(4)).through(top)
        self.insert = Holes(hole.insert(M3_HEATSET), at=at(5)).through(top)
        self.pilot = Holes(hole.pilot(M3, "machine"), 10 * mm, at=at(6)).through(top)
        self.slot = Holes(hole.clearance(M5, slot=6 * mm, along="x"), at=at(7) + at(7, 2)).through(top)
        self.bore = Holes(hole.bore(8 * mm, fit="snug"), at=at(8)).through(top)
        self.plain = Holes(6 * mm, at=at(9)).through(top)
        self.cb_slot = Holes(hole.clearance(M4, seat="counterbore", slot=3 * mm, along="y"), at=at(9, 3)).through(top)


GOLDEN = {
    "variants.clear": "2× ⌀5.5 THRU",
    "variants.cbore": "⌀5.5 THRU, ⌴ ⌀10 ↧5.2",
    "variants.csink": "⌀5.5 THRU, ⌵ ⌀11.6 × 90°",
    "variants.tap_blind": "2× M4×0.7 ↧10, tap drill ⌀3.3 ↧14",
    "variants.tap_thru": "M5×0.8 THRU, tap drill ⌀4.2 THRU",
    "variants.insert": "⌀4 ↧6.7 for M3_HEATSET",
    "variants.pilot": "⌀2.6 ↧10 pilot for M3",
    "variants.slot": "2× slot 5.5 × 11.5 THRU",
    "variants.bore": "⌀8 H7 (+0.015/0) THRU",
    "variants.plain": "⌀6 THRU",
    "variants.cb_slot": "slot 4.5 × 7.5 THRU, ⌴ slot 8 × 11 ↧4.2",
}


def test_golden_callouts_per_hole_variant():
    r = build(Variants(), checks=False)
    node = r.built
    rows, _ = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    got = {c.feature: c.text for c in callouts.hole_callouts(rows)}
    assert got == GOLDEN
    assert all(not c.gaps for c in callouts.hole_callouts(rows))


def test_a_fit_outside_the_tables_is_a_gap_drawn_as_its_name():
    text, gaps = callouts.hole_text(HoleCall("bore", "bore", 3200.0, None, fit="H7"))
    assert text == "⌀3200 H7 THRU"
    assert gaps == ["fit not in the table: H7 at ⌀3200: ISO 286 covers sizes over 0 up to 3150mm"]
    text, gaps = callouts.hole_text(HoleCall("bore", "bore", 8.0, 10.0, fit="press: give the interference"), 2)
    # fix batch 5: a press fit reads its name; the sentence is in the gap alone
    assert text == "2× ⌀8 (press fit) ↧10" and gaps == ["press fit at ⌀8: give the interference"]
    text, gaps = callouts.hole_text(HoleCall("bore", "bore", 8.0, 10.0, fit="tight"))
    assert text == "⌀8 tight ↧10" and gaps == ["fit tight is no ISO 286 class (as H7): drawn as its name at ⌀8"]
    # final review: a printed part's fit names its allowance, which the drilled size holds; no gap
    text, gaps = callouts.hole_text(HoleCall("bore", "bore", 8.4, 10.0, fit="slide"))
    assert text == "⌀8.4 (slide fit) ↧10" and gaps == []


def test_edge_texts():
    assert callouts.edge_text("fillet", 3.0, 4) == "4× R3"
    assert callouts.edge_text("chamfer", 1.0) == "C1"
    assert callouts.thread_text("M4x0.7") == "M4×0.7"
