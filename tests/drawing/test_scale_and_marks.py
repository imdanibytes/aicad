"""M9b fix batch 5 (the Tasks 8-9 review's parts): the sheet never lowers its scale over a dropped mark, far-side
holes say so, leaders cross nothing hard (another leader, a hole circle, a visible line inside the view) and hole ids
read as their own hole's, fillet and chamfer callouts in the view that shows the edge, a pocket dimensioned once, a
clip mount through a thin wall `THRU`, a press fit read by its name, and a dimension too short for its text set
outside its extension lines."""
import math
from itertools import pairwise

import pytest

from aicad import M3 as M3_
from aicad import (
    M3_HEATSET,
    M4,
    M5,
    M5_FLAT,
    Assembly,
    Box,
    Chamfer,
    Extrude,
    Fillet,
    Holes,
    Part,
    Sketch,
    build,
    hole,
    mm,
    xyz,
)
from aicad.drawing import sheet as sheets
from aicad.drawing.dimension import CalloutMark, LabelMark
from aicad.drawing.model import Arc, Poly, Seg, Text
from aicad.drawing.place import _crosses, _natural, _seg_circle, seg_hits, text_box
from aicad.drawing.kernel import drawing as kdrawing
from aicad.drawing.kernel.drawing import find_made, part_drawing
from aicad.kernel.fab_bom import bom_build
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.shop_frame import shop_frame
from aicad.kits.wiring import Clip


class Variants(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(220 * mm, 110 * mm, 20 * mm)
        top = self.body.top

        def at(i, j=0):
            return [xyz(x=(-100 + 18 * i) * mm, y=(-45 + 20 * j) * mm)]

        self.clear = Holes(hole.clearance(M5), at=at(0) + at(0, 1)).through(top)
        self.clear_close = Holes(hole.clearance(M5, fit="close"), at=at(0, 2)).through(top)
        self.cbore = Holes(hole.clearance(M5, seat="counterbore"), at=at(1)).through(top)
        self.csink = Holes(hole.clearance(M5_FLAT, seat="countersink"), at=at(2)).through(top)
        self.tap_blind = Holes(hole.tapped(M4, thread_length=10 * mm), 14 * mm, at=at(3) + at(3, 1)).through(top)
        self.tap_thru = Holes(hole.tapped(M5), at=at(4)).through(top)
        self.tap_blind2 = Holes(hole.tapped(M5), 9 * mm, at=at(4, 2)).through(top)
        self.insert = Holes(hole.insert(M3_HEATSET), at=at(5)).through(top)
        self.pilot = Holes(hole.pilot(M3_, "machine"), 10 * mm, at=at(6)).through(top)
        self.pilotf = Holes(hole.pilot(M3_, "forming"), 10 * mm, at=at(6, 2)).through(top)
        self.slot = Holes(hole.clearance(M5, slot=6 * mm, along="x"), at=at(7) + at(7, 2)).through(top)
        self.bore = Holes(hole.bore(8 * mm, fit="snug"), at=at(8)).through(top)
        self.bore_p = Holes(hole.bore(8 * mm, fit="press"), 10 * mm, at=at(8, 2)).through(top)
        self.plain = Holes(6 * mm, at=at(9)).through(top)
        self.plain_blind = Holes(6 * mm, 5 * mm, at=at(9, 2)).through(top)
        self.cb_slot = Holes(hole.clearance(M4, seat="counterbore", slot=3 * mm, along="y"), at=at(9, 3)).through(top)
        self.nut = Holes(hole.nut_trap(M4), at=at(10)).through(self.body.bottom)
        self.side_y = Holes(hole.tapped(M3_), 6 * mm, at=[xyz(x=-50 * mm, z=10 * mm)]).through(self.body.front)
        self.side_by = Holes(hole.tapped(M3_), 6 * mm, at=[xyz(x=50 * mm, z=10 * mm)]).through(self.body.back)
        self.side_l = Holes(hole.tapped(M3_), 6 * mm, at=[xyz(y=10 * mm, z=10 * mm)]).through(self.body.left)


class Hosted(Assembly):
    def build(self):
        self.plate = Variants().at(0 * mm, 0 * mm, 0 * mm)
        self.c = Clip("HT_MB4A", on=self.plate, face="+z", at=xyz(x=90 * mm, y=40 * mm), along="x", fix="screw")


class Thin(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(80 * mm, 60 * mm, 3 * mm)


class ThinHosted(Assembly):
    def build(self):
        self.plate = Thin()
        self.c = Clip("HT_MB4A", on=self.plate, face="+z", at=xyz(x=10 * mm, y=5 * mm), along="x", fix="screw")
        self.d = Clip("HT_MB4A", on=self.plate, face="-z", at=xyz(x=-20 * mm, y=5 * mm), along="y", fix="screw")


class Edgy(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 15 * mm)
        self.round = Fillet(5 * mm, edges_between=(self.body.front, self.body.left))
        self.edge = Chamfer(1 * mm, edges_of=self.body.top)
        self.under = Extrude(Sketch.rect(30 * mm, 20 * mm).on(self.body.bottom, offset=(20 * mm, 10 * mm)), 4 * mm,
                             cut=True)
        self.sx = Holes(hole.tapped(M4), 8 * mm, at=[xyz(y=-20 * mm, z=5 * mm), xyz(y=20 * mm, z=10 * mm)]).through(
            self.body.right)
        self.sxl = Holes(hole.tapped(M4), 8 * mm, at=[xyz(y=-20 * mm, z=5 * mm)]).through(self.body.left)
        self.h = Holes(hole.clearance(M4), at=[xyz(x=40 * mm, y=0 * mm)]).through(self.body.bottom)


class Crowd(Part):
    """12 one-hole features crowded on a small plate: 12 distinct callouts, not dense."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 8 * mm)
        specs = [hole.clearance(M3_), hole.clearance(M3_, seat="counterbore"), hole.tapped(M3_), hole.clearance(M4),
                 hole.tapped(M4), hole.pilot(M3_, "machine"), hole.clearance(M3_, fit="close"),
                 hole.insert(M3_HEATSET), hole.clearance(M3_, fit="loose"), hole.tapped(M3_, thread_length=4 * mm),
                 hole.bore(4 * mm, fit="slide"), hole.clearance(M4, seat="counterbore")]
        for i, s in enumerate(specs):
            x, y = -15 + 10 * (i % 4), -10 + 10 * (i // 4)
            depth = [5 * mm] if s.purpose in ("tapped", "pilot") else []
            setattr(self, f"h{i}", Holes(s, *depth, at=[xyz(x=x * mm, y=y * mm)]).through(self.body.top))


def _drawn(model, path):
    """`(result, sheet, notes, items)`: the part's drawing and the items its sheet was composed of."""
    got = {}
    compose = kdrawing.sheets.compose

    def spy(items, fields, **kw):
        got["items"] = items
        return compose(items, fields, **kw)

    r = build(model, checks=False)
    kdrawing.sheets.compose = spy
    try:
        sheet, notes = part_drawing(r, path, r.profile)
    finally:
        kdrawing.sheets.compose = compose
    return r, sheet, notes, got["items"]


@pytest.fixture(scope="module")
def parts():
    return {"hosted": _drawn(Hosted(), "plate"), "thin": _drawn(ThinHosted(), "plate"),
            "edgy": _drawn(Edgy(), "edgy"), "crowd": _drawn(Crowd(), "crowd")}


def _placements(sheet, items):
    k = sheets.scale_value(sheets.parse_scale(sheet.scale))
    cache = sheets.Placements()
    return [(it, p) for it in items if (p := sheets._placement(it, k, cache)) is not None]


def _of(sheet, kind):
    return [r for r in sheet.auto if r["kind"] == kind]


# --- the sheet ------------------------------------------------------------------------------------------------------


def test_the_scale_is_never_lowered_over_a_dropped_mark():
    """1:1 fits A2 alone, 1:2 fits A3 but drops a mark: 1:1 on A2, not 1:5 (Hosted's case)."""
    def size_at(v):
        return (500.0 * v, 300.0 * v)

    def unplaced(v):
        return 1 if abs(v - 0.5) < 1e-9 else 0

    assert sheets.choose(size_at, unplaced=unplaced) == ("A2", False, (1, 1))
    assert sheets.choose(size_at) == ("A3", False, (1, 2))  # the plain rule, every mark placed
    # every scale drops one: the fewest dropped, then the ladder's order
    assert sheets.choose(size_at, unplaced=lambda v: 1 if v > 0.3 else 2) == ("A2", False, (1, 1))
    assert sheets.choose(size_at, sheet="A3", unplaced=unplaced) == ("A3", False, (1, 5))  # A3 alone: 1:5 there


def test_hosted_takes_a_larger_sheet_not_a_smaller_scale(parts):
    _, sheet, _, _ = parts["hosted"]
    assert (sheet.size, sheet.scale) == ("A2", "1:1")
    assert {r["placed"] for r in sheet.auto} <= {"drawn", "table"}


# --- callouts and leaders ---------------------------------------------------------------------------------------------


def test_far_side_holes_say_so(parts):
    _, sheet, _, _ = parts["hosted"]
    far = [r for r in _of(sheet, "callout") if r["far"]]
    assert {(r["feature"], r["face"]) for r in far} >= {("hosted.plate.nut", "-Z")}
    nut = next(r for r in far if r["feature"] == "hosted.plate.nut")
    assert nut["view"] == "top" and nut["text"].endswith(", from -Z (far side)")
    near = [r for r in _of(sheet, "callout") if r["face"] == "+Z"]
    assert near and not any(r["far"] or "far side" in r["text"] for r in near)
    table = next(v for v in sheet.views if v.key == "top holes")
    cells = [p.text for p in table.prims if isinstance(p, Text)]
    assert "Face" in cells and "-Z" in cells
    _, sheet, _, _ = parts["edgy"]
    assert any(r["far"] and r["text"].endswith("from -X (far side)") for r in _of(sheet, "callout"))


def test_a_far_side_hole_alone_gives_the_table_a_face_column():
    from aicad.drawing.place import _hole_tables, _tables

    calls = [CalloutMark((0.0, 0.0), "⌀3 THRU, from -Z (far side)", 1.5, ("A1",), "-Z", far=True)]
    cells = [p.text for p in _tables(_hole_tables([LabelMark((0.0, 0.0), "A1", 1.5)], [], calls), 100.0)
             if isinstance(p, Text)]
    assert "Face" in cells and "-Z" in cells


def _circles(item, k):
    return [(m.at[0] * k, m.at[1] * k, m.r * k, m.text) for m in item.marks if isinstance(m, LabelMark)]


@pytest.mark.parametrize("name", ["hosted", "thin", "edgy", "crowd"])
def test_leaders_cross_nothing_hard(parts, name):
    _, sheet, _, items = parts[name]
    k = sheets.scale_value(sheets.parse_scale(sheet.scale))
    for it, p in _placements(sheet, items):
        assert p.crossed == 0, (name, it.key)
        segs = [(a, b) for P, Q, S, _ in p.leaders for a, b in ((P, Q), (Q, S))]
        for i, (a, b) in enumerate(segs):
            for c, d in segs[:i]:
                assert not _crosses(a, b, c, d), (name, it.key, (a, b), (c, d))
        holes = _circles(it, k)
        for P, Q, _, C in p.leaders:
            for x, y, r, _ in holes:
                if math.dist((x, y), C) > 1e-6:
                    assert not _seg_circle(P, Q, (x, y), r), (name, it.key, P, Q, (x, y))


@pytest.mark.parametrize("name", ["hosted", "thin", "edgy", "crowd"])
def test_hole_ids_sit_by_their_own_holes(parts, name):
    """An id is nearer its own hole than any other callout's (by circle or by centre): Crowd's L1 is not beside K1."""
    _, sheet, _, items = parts[name]
    k = sheets.scale_value(sheets.parse_scale(sheet.scale))
    for it, p in _placements(sheet, items):
        holes = {t: (x, y, r) for x, y, r, t in _circles(it, k)}
        for t in (q for q in p.prims if isinstance(q, Text) and q.text in holes):
            box = text_box(t)
            mid = ((box[0] + box[2]) / 2, (box[1] + box[3]) / 2)

            def gap(x, y, r, box=box):
                return math.hypot(max(box[0] - x, 0.0, x - box[2]), max(box[1] - y, 0.0, y - box[3])) - r

            x, y, r = holes[t.text]
            for o, (ox, oy, orr) in holes.items():  # a hole straight through from the far side shares its spot
                if _natural(o)[0] != _natural(t.text)[0] and math.dist((ox, oy), (x, y)) > 1e-6:
                    assert gap(ox, oy, orr) > gap(x, y, r) or math.dist(mid, (ox, oy)) > math.dist(mid, (x, y)), \
                        (name, t.text, o)


def test_crowd_is_drawn_enlarged_with_every_callout(parts):
    _, sheet, _, _ = parts["crowd"]
    assert sheets.scale_value(sheets.parse_scale(sheet.scale)) > 1
    assert {r["placed"] for r in sheet.auto} == {"drawn"}


def test_fillet_and_chamfer_callouts_point_at_their_edges(parts):
    _, sheet, _, items = parts["edgy"]
    edges = {r["feature"]: r for r in _of(sheet, "edge")}
    assert edges["edgy.round"]["view"] == "top" and edges["edgy.round"]["text"] == "R5"
    assert edges["edgy.edge"]["view"] in ("front", "right") and edges["edgy.edge"]["text"] == "C1"  # a closed loop
    for r in edges.values():
        it = next(i for i in items if i.key == r["view"])
        mark = next(m for m in it.marks if isinstance(m, CalloutMark) and m.text == r["text"])
        # the leader's tip is on a line of the view: the fillet's arc, the chamfer's bevel
        near = []
        for q in it.view.prims:
            if isinstance(q, Arc):
                near.append(abs(math.dist(q.c, mark.at) - q.r))
            elif isinstance(q, (Seg, Poly)):
                pts = [q.a, q.b] if isinstance(q, Seg) else list(q.points)
                for a, b in pairwise(pts):
                    d = (b[0] - a[0], b[1] - a[1])
                    n = d[0] ** 2 + d[1] ** 2 or 1.0
                    t = max(0.0, min(1.0, ((mark.at[0] - a[0]) * d[0] + (mark.at[1] - a[1]) * d[1]) / n))
                    near.append(math.dist(mark.at, (a[0] + d[0] * t, a[1] + d[1] * t)))
        assert min(near) < 0.05, r["feature"]


def test_a_pocket_is_dimensioned_once(parts):
    _, sheet, _, _ = parts["edgy"]
    sizes = [r for r in _of(sheet, "size") if "edgy.under" in r["sized"]]
    assert [r["what"] for r in sizes] == ["depth"]
    corners = [r for r in _of(sheet, "ordinate") if "edgy.under" in r["located"]]
    assert corners and all("edgy.under" in r["sized"] for r in corners)
    assert not sheet.findings


# --- holes, fits and dimensions ---------------------------------------------------------------------------------------


def test_a_clip_mount_through_a_thin_wall_is_thru(parts):
    r, sheet, _, _ = parts["thin"]
    bom = bom_build(r, r.profile)
    node, parent, _ = find_made(r, "plate", bom)
    rows, _ = hole_rows(node, shop_frame(node, r.profile), r.profile, {}, assembly=parent)
    assert len(rows) == 2 and all(x.depth == "thru" and x.call.depth is None for x in rows)
    texts = sorted(x["text"] for x in _of(sheet, "callout"))
    assert texts == ["⌀3.4 THRU", "⌀3.4 THRU, from -Z (far side)"]


def test_a_press_fit_reads_its_name(parts):
    r, sheet, notes, _ = parts["hosted"]
    call = next(x for x in _of(sheet, "callout") if x["feature"] == "hosted.plate.bore_p")
    gap = "press fit at ⌀8: give the interference on the drawing"
    assert call["text"] == "⌀8 (press fit) ↧10" and call["gaps"] == (gap,)
    assert not any("fit fit" in n or "no ISO 286" in n for n in notes)
    bom = bom_build(r, r.profile)
    node, parent, _ = find_made(r, "plate", bom)
    rows, _ = hole_rows(node, shop_frame(node, r.profile), r.profile, {}, assembly=parent)
    assert next(x for x in rows if x.feature == "bore_p[0]").for_ == "press fit"


@pytest.mark.parametrize("name", ["hosted", "thin", "edgy", "crowd"])
def test_no_dimension_text_meets_a_dimension_line(parts, name):
    """A span too short for its text (ThinHosted's 3, Hosted's 20 at 1:5) sets it outside its extension lines."""
    _, sheet, _, _ = parts[name]
    for v in sheet.views:
        texts = [p for p in v.prims if isinstance(p, Text) and getattr(p, "layer", "") == "dims"]
        segs = [p for p in v.prims if isinstance(p, Seg) and p.kind == "dim"]
        for t in texts:
            box = text_box(t)
            box = (box[0] + 0.05, box[1] + 0.05, box[2] - 0.05, box[3] - 0.05)
            assert not any(seg_hits(s.a, s.b, box) for s in segs), (name, v.key, t.text)


def test_short_spans_put_text_and_arrows_outside():
    from aicad.drawing.dimension import DimMark, _linear

    def at(q):
        return q

    got = _linear(DimMark("linear", "3", (0.0, 0.0), (3.0, 0.0), (1.0, 0.0)), (0.0, -5.0, 3.0, 0.0), at)
    (t,) = [p for p in got if isinstance(p, Text)]
    assert t.at[0] > 3.0 + 1.0  # past the end it reads toward
    line = max((p for p in got if isinstance(p, Seg) and abs(p.a[1] - p.b[1]) < 1e-9), key=lambda p: abs(p.b[0] - p.a[0]))
    assert min(line.a[0], line.b[0]) < 0.0 and max(line.a[0], line.b[0]) > text_box(t)[2] - 1e-6


def test_the_drawings_are_deterministic(parts):
    from aicad.drawing.svg import write_svg

    _, again, _, _ = _drawn(Crowd(), "crowd")
    assert write_svg(again) == write_svg(parts["crowd"][1])
