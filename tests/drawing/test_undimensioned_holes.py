"""M9 fix batch 6 (the Tasks 10 and 12 review's probes, made regression tests; and two later items): the
`undimensioned-feature` lint per hole and per direction (a declared `Dim` covers only the holes it names, along its own
direction); a pocket sized by its depth and both plan sizes, each instance of a patterned one on its own; a through
cut located and sized; other cuts reported `not checked` until a declared `Dim` names them; a clip's mount coverable
by a declared `Dim`. The assembly drawing of a node counts the rows under it and numbers the sheet by its full path; a
body with no BOM row is drawn, unballooned; a row's balloon reserves its spot for the instance it points at only. The
fab pack retries a refused drawing only for what its declarations caused, and says what it left out. Asymmetric
limits are stacked (ISO 129-1 §8)."""
import numpy as np
import pytest

from aicad import (
    M4,
    M5,
    Assembly,
    Auto,
    Box,
    Cut,
    Datum,
    Dim,
    Extrude,
    Holes,
    Part,
    Pose,
    Revolve,
    Section,
    Shell,
    Sketch,
    build,
    hole,
    mm,
    xyz,
)
from aicad.diagnostics import Diagnostic
from aicad.drawing import sheet as sheets
from aicad.drawing import text as text_metrics
from aicad.drawing.dimension import (
    DimMark,
    dim_prims,
    dim_texts,
    split_limits,
    text_width,
)
from aicad.drawing.lint import CODE, gaps
from aicad.drawing.model import Unsized, Sheet, Text
from aicad.drawing.kernel import drawing_assembly as da
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_export import _drawn_leniently
from aicad.kernel.fab_bom import bom_build
from aicad.hole.kernel.fab_holes import hole_rows
from aicad.kernel.render import deepest_spots
from aicad.kernel.shop_frame import shop_frame

from .test_auto_dims import Turned


class Base(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(100 * mm, 60 * mm, 10 * mm)


def _drawn(cls, **kw):
    r = build(cls(), checks=False)
    sheet, notes = part_drawing(r, r.built.part.path, r.profile, **kw)
    return r, sheet, notes


def _found(sheet) -> list:
    return [d.message for d in sheet.findings]


# --- a declared Dim covers only what it names, along its own direction -----------------------------------------


class OneDim(Base):
    def build(self):
        super().build()
        self.h = Holes(hole.clearance(M4), at=[xyz(x=-30 * mm, y=-10 * mm), xyz(x=30 * mm, y=20 * mm)]
                       ).through(self.body.top)

    def drawing(self):
        yield Auto(False)
        yield Dim.distance(self.body.left, "h[0]", view="top")
        yield Dim.diameter("h[0]", view="top")


class BothOfOne(OneDim):
    def drawing(self):
        yield Auto(False)
        yield Dim.distance(self.body.left, "h[0]", view="top")
        yield Dim.distance(self.body.front, "h[0]", view="top")
        yield Dim.diameter("h[0]", view="top")


class AllOfIt(OneDim):
    def drawing(self):
        yield Auto(False)
        for i in (0, 1):
            yield Dim.distance(self.body.left, f"h[{i}]", view="top")
            yield Dim.distance(self.body.front, f"h[{i}]", view="top")
        yield Dim.diameter("h", view="top")  # a whole Holes: each of its holes


class Slanted(OneDim):
    def drawing(self):
        yield Auto(False)
        yield Dim.distance("h[0]", "h[1]", view="top")  # axis to axis, at a slant: neither x nor y
        yield Dim.diameter("h", view="top")


class Prefix(Base):
    def build(self):
        super().build()
        self.screws = Holes(hole.clearance(M4), at=[xyz(x=-30 * mm, y=-10 * mm)]).through(self.body.top)
        self.screws_b = Holes(hole.clearance(M5), at=[xyz(x=30 * mm, y=20 * mm)]).through(self.body.top)

    def drawing(self):
        yield Auto(False)
        yield Dim.distance(self.body.left, self.screws_b, view="top")
        yield Dim.distance(self.body.front, self.screws_b, view="top")
        yield Dim.diameter(self.screws_b, view="top")


def test_a_declared_dim_covers_only_the_holes_it_names_and_its_own_direction():
    _, sheet, _ = _drawn(OneDim)  # h[1] has nothing, h[0] its x only
    assert _found(sheet) == ["one_dim.h: neither located nor sized on its drawing"]
    assert [d["covers"] for d in sheet.dims] == [("located A1 x",), ("sized A1",)]
    _, sheet, _ = _drawn(BothOfOne)  # h[0] covered, h[1] still not
    assert _found(sheet) == ["both_of_one.h: neither located nor sized on its drawing"]
    _, sheet, _ = _drawn(AllOfIt)
    assert _found(sheet) == []
    assert sheet.dims[-1]["covers"] == ("sized A1", "sized A2")
    _, sheet, _ = _drawn(Slanted)
    assert sheet.dims[0]["covers"] == () and _found(sheet) == ["slanted.h: not located"]


def test_a_prefix_of_another_features_name_covers_nothing_of_it():
    _, sheet, _ = _drawn(Prefix)
    assert _found(sheet) == ["prefix.screws: neither located nor sized on its drawing"]


# --- pockets: depth and both plan sizes, per instance; through cuts; other cuts ------------------------------------


class PatPocket(Base):
    def build(self):
        super().build()
        self.pk = Extrude(Sketch.rect(10 * mm, 10 * mm).on(self.body.top).at_each([(-20 * mm, 0 * mm),
                                                                                  (20 * mm, 0 * mm)]),
                          3 * mm, cut=True)


class PatHalf(PatPocket):
    def drawing(self):
        yield Auto(False)
        yield Dim.distance(self.body.left, "pk[0].side[-u]", view="top")
        yield Dim.distance(self.body.front, "pk[0].side[-v]", view="top")
        yield Dim.distance("pk[0].side[-u]", "pk[0].side[+u]", view="top")
        yield Dim.distance("pk[0].side[-v]", "pk[0].side[+v]", view="top")
        yield Dim.distance(self.body.top, "pk[0].end", view="front")


class PatAll(PatHalf):
    def drawing(self):
        yield from super().drawing()
        yield Dim.distance(self.body.right, "pk[1].side[+u]", view="top")
        yield Dim.distance(self.body.back, "pk[1].side[+v]", view="top")
        yield Dim.distance("pk[1].side[-u]", "pk[1].side[+u]", view="top")
        yield Dim.distance("pk[1].side[-v]", "pk[1].side[+v]", view="top")
        yield Dim.distance(self.body.top, "pk[1].end", view="front")


def test_each_instance_of_a_patterned_pocket_is_dimensioned():
    _, sheet, _ = _drawn(PatPocket)
    assert _found(sheet) == []
    corners = [r for r in sheet.auto if r["kind"] == "ordinate" and not r["origin"]]
    # the instances' floors (shop x 25-35 and 65-75, y 25-35), not the pattern's one box (25-75)
    assert sorted((r["edge"], r["value"]) for r in corners) == [
        ("bottom", 25.0), ("bottom", 35.0), ("bottom", 65.0), ("bottom", 75.0), ("left", 25.0), ("left", 35.0)]
    assert {x for r in corners for x in r["located"]} == {"pat_pocket.pk[0]", "pat_pocket.pk[1]"}
    (depth,) = [r for r in sheet.auto if r.get("what") == "depth"]
    assert depth["value"] == 3.0 and depth["sized"] == ("pat_pocket.pk[0]", "pat_pocket.pk[1]")
    _, sheet, _ = _drawn(PatHalf)
    assert _found(sheet) == ["pat_half.pk: neither located nor sized on its drawing"]  # pk[1] has nothing
    _, sheet, _ = _drawn(PatAll)
    assert _found(sheet) == []


class Pocket(Base):
    def build(self):
        super().build()
        self.pocket = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.body.top), 3 * mm, cut=True)


class PlanOnly(Pocket):
    def drawing(self):
        yield Auto(False)
        yield Dim.distance(self.body.left, self.pocket.side["-u"], view="top")
        yield Dim.distance(self.body.front, self.pocket.side["-v"], view="top")
        yield Dim.distance(self.pocket.side["-u"], self.pocket.side["+u"], view="top")
        yield Dim.distance(self.pocket.side["-v"], self.pocket.side["+v"], view="top")


def test_a_pocket_is_sized_by_its_depth_and_both_plan_sizes():
    _, sheet, _ = _drawn(Pocket)
    assert _found(sheet) == []
    _, sheet, _ = _drawn(PlanOnly)  # no depth
    assert _found(sheet) == ["plan_only.pocket: not sized"]
    _, sheet, notes = _drawn(Pocket, views=["front", "iso"])  # no view sees it end on
    assert any("not placed: the pocket pocket.pocket's location and plan sizes" in n for n in notes)
    assert _found(sheet) == ["pocket.pocket: neither located nor sized on its drawing"]  # its depth alone drawn


class Through(Base):
    def build(self):
        super().build()
        self.slot = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.body.top, offset=(10 * mm, 5 * mm)), None, cut=True)


class ThroughBare(Through):
    def drawing(self):
        yield Auto(False)


def test_a_through_cut_is_located_and_sized_by_its_walls():
    _, sheet, _ = _drawn(Through)
    assert _found(sheet) == []
    corners = sorted((r["edge"], r["value"]) for r in sheet.auto if r["kind"] == "ordinate" and not r["origin"])
    assert corners == [("bottom", 50.0), ("bottom", 70.0), ("left", 30.0), ("left", 40.0)]
    assert not [r for r in sheet.auto if r.get("what") == "depth"]  # a through cut has none
    _, sheet, _ = _drawn(ThroughBare)
    assert _found(sheet) == ["through_bare.slot: neither located nor sized on its drawing"]


class Rev(Base):
    def build(self):
        super().build()
        self.groove = Revolve(Sketch.rect(4 * mm, 2 * mm).on(self.body.top, offset=(12 * mm, 0 * mm)), axis="v",
                              offset=-12 * mm, cut=True)


class RevDeclared(Rev):
    def drawing(self):
        yield Dim.distance(self.body.left, self.groove, view="top")
        yield Dim.diameter(self.groove.side["+u"], view="top")


class Tool(Part):
    def build(self):
        self.body = Box(10 * mm, 10 * mm, 30 * mm)


class Cutter(Assembly):
    def build(self):
        self.plate = Base()
        self.tool = Tool().at(20 * mm, 0 * mm, 0 * mm)
        self.notch = Cut(self.plate, by=self.tool)


class Hollow(Base):
    def build(self):
        super().build()
        self.cavity = Shell(self.body.top, 2 * mm)


def test_other_cuts_are_not_checked_until_a_dim_names_them():
    _, sheet, _ = _drawn(Hollow)
    [d] = sheet.findings
    assert d.message.startswith("hollow.cavity: not checked (shell)") and d.code == CODE and d.source
    # drawings, round two: a revolve cut is dimensioned by its profile, an assembly's cut by its region
    _, sheet, _ = _drawn(Rev)
    assert _found(sheet) == []
    _, sheet, _ = _drawn(RevDeclared)
    assert _found(sheet) == []
    r = build(Cutter(), checks=False)
    sheet, _ = part_drawing(r, "cutter.plate", r.profile)
    assert sheet.findings == ()


def test_a_clip_mount_is_coverable_by_declared_dims(monkeypatch):
    from .test_auto_dims import Plate

    r = build(Turned(), checks=False)
    sheet, _ = part_drawing(r, "turned.plate", r.profile)
    assert sheet.findings == ()
    monkeypatch.setattr(Plate, "drawing", lambda self: iter([
        Auto(False), Dim.distance(self.body.left, "c_mount.faces", view="top"),
        Dim.distance(self.body.front, "c_mount.faces", view="top"), Dim.diameter("c_mount.faces", view="top")]))
    r = build(Turned(), checks=False)
    sheet, _ = part_drawing(r, "turned.plate", r.profile)
    assert "turned.c mount" not in {m.split(":")[0] for m in _found(sheet)}
    assert [d["covers"] for d in sheet.dims] == [("located E1 x",), ("located E1 y",), ("sized E1",)]


# --- the assembly drawing --------------------------------------------------------------------------------------


class Blk(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(40 * mm, 30 * mm, 10 * mm)


class Tall(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(10 * mm, 10 * mm, 80 * mm)


class Printed(Part):
    process = "none"  # neither made nor bought (`bought = False`, as a weld cope's envelope): no BOM row (an SLS part
    bought = False    # was one until the small gaps, 2026-10-27, listed SLS parts among the made ones)

    def build(self):
        self.body = Box(20 * mm, 20 * mm, 20 * mm)


class Sub(Assembly):
    def build(self):
        self.a = Blk().at(0 * mm, 0 * mm, 0 * mm)
        self.t = Tall().at(0 * mm, 0 * mm, 10 * mm)


class NoOdd(Assembly):
    def build(self):
        self.subs = Sub().at_each([Pose(x * mm, 0 * mm, 0 * mm) for x in (0, 120)])
        self.blks = Blk().at_each([Pose(-100 * mm, y * mm, 0 * mm) for y in (-60, 60)])
        self.big = Blk().at(-100 * mm, 0 * mm, 0 * mm)


class Top(NoOdd):
    def build(self):
        super().build()
        self.odd = Printed().at(60 * mm, 80 * mm, 0 * mm)


@pytest.fixture(scope="module")
def top():
    r = build(Top(), checks=False)
    return r, bom_build(r, r.profile)


def _texts(sh) -> list:
    return [t.text for v in sh.views for t in v.prims if isinstance(t, Text)] + [
        t.text for t in sh.prims if isinstance(t, Text)]


def test_a_nodes_drawing_counts_its_rows_under_it_and_is_numbered_by_its_path(top):
    r, bom = top
    whole = {x.id: x.qty for x in bom.rows}
    assert whole["P01"] == 5
    sh, notes = da.assembly_drawing(r, r.profile, bom=bom, path="subs[1]")
    rows, _ = da._rows_under(bom, "top.subs[1]")
    assert {x.id: x.qty for x in rows} == {"P01": 1, "P02": 1}
    assert "top-ASM-subs[1]" in _texts(sh[0])
    assert any("each qty the count under it" in n for n in notes)
    other, _ = da.assembly_drawing(r, r.profile, bom=bom, path="subs[0]")
    assert "top-ASM-subs[0]" in _texts(other[0])  # two instances of one design: two numbers


def test_a_body_with_no_bom_row_is_drawn_but_not_ballooned(top):
    r, bom = top
    assert da.row_for(bom, "top.odd") is None
    sh, _ = da.assembly_drawing(r, r.profile, bom=bom)
    r2 = build(NoOdd(), checks=False)
    sh2, _ = da.assembly_drawing(r2, r2.profile, bom=bom_build(r2, r2.profile))
    lines = [p for p in sh[0].views[0].prims if not isinstance(p, Text)]
    lines2 = [p for p in sh2[0].views[0].prims if not isinstance(p, Text)]
    assert len(lines) > len(lines2)  # the odd block's outline is drawn

    def balloons(x):
        return sorted(t for t in _texts(x) if t[:1] in "PB" and t[1:].isdigit())

    assert balloons(sh[0]) == balloons(sh2[0])  # and it has no balloon


def test_a_rows_balloon_reserves_only_the_instance_it_points_at():
    groups = np.full((40, 80), -1, dtype=np.int64)
    groups[:, 0:20], groups[:, 40:60], groups[:, 60:80] = 1, 2, 3
    old = deepest_spots(groups, [1, 2, 3], 30)
    assert old[2] is None  # instance 2's unused spot kept 3 off
    new = deepest_spots(groups, [(1, 2), 3], 30)
    assert new[0] == old[0] and new[1] is not None and new[1][0] >= 60
    assert new == deepest_spots(groups, [1, 3], 30)


# --- the fab pack's retry --------------------------------------------------------------------------------------


class BadSection(Base):
    def build(self):
        super().build()
        self.h = Holes(hole.clearance(M4), at=[xyz(x=-30 * mm, y=-10 * mm)]).through(self.body.top)

    def drawing(self):
        yield Dim.distance(self.body.left, self.h, view="top")
        yield Section("A", "x", -30, "right")  # right is not drawn on a plate


def test_the_pack_retries_only_what_the_declarations_caused_and_says_what():
    r = build(BadSection(), checks=False)
    node = r.built
    sheet, notes, gap = _drawn_leniently(r, node, r.profile, {"bom": None})
    assert gap["what"].endswith("drawn without its sections and details")  # the Dim was fine: kept
    assert len(sheet.dims) == 1 and "A" not in [v.key for v in sheet.views] and notes[-1] == gap["what"]
    r = build(OneDim(), checks=False)
    sheet, notes, gap = _drawn_leniently(r, r.built, r.profile, {"views": ["nope"], "bom": None})
    assert sheet is None and "no sheet drawn" in gap["what"] and "drawn without" not in gap["what"]


# --- stacked limits ----------------------------------------------------------------------------------------------


@pytest.mark.parametrize("text, want", [
    ("40 +0.1/0", ("40", "+0.1", "0", False)),
    ("⌀8 H7 (+0.015/0)", ("⌀8 H7", "+0.015", "0", True)),
    ("⌀8 g6 (-0.005/-0.014)", ("⌀8 g6", "-0.005", "-0.014", True)),
    ("40 ±0.05", None),
    ("40", None),
    ("⌀8 H7", None),
    ("2× ⌀5.5 THRU", None),
])
def test_limits_are_read_from_the_text(text, want):
    assert split_limits(text) == want


@pytest.mark.parametrize("angle", [0.0, 90.0])
def test_limits_are_stacked_upper_over_lower(angle):
    got = dim_texts((10.0, 20.0), "40 +0.1/0", 3.5, "middle", angle)
    assert [t.text for t in got] == ["40", "+0.1", "0"]
    main, upper, lower = got
    a = np.radians(angle)
    r, up = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])

    def along(t):
        return float(np.dot(np.subtract(t.at, (10.0, 20.0)), r)), float(np.dot(np.subtract(t.at, (10.0, 20.0)), up))

    (x0, y0), (xu, yu), (xl, yl) = along(main), along(upper), along(lower)
    assert yl == pytest.approx(y0) and yu > yl + 1.0  # the lower on the baseline, the upper above it
    assert xu == pytest.approx(xl) and xu > x0  # left-aligned, after the nominal
    assert x0 == pytest.approx(-text_width("40 +0.1/0", 3.5) / 2)  # the block centred on its point
    assert upper.height < main.height and all(t.angle == angle for t in got)


def test_a_toleranced_linear_dimension_draws_its_limits_stacked():
    prims = dim_prims(DimMark("linear", "40 +0.1/0", (0.0, 0.0), (40.0, 0.0), (1.0, 0.0)), (0, 0, 40, 10),
                      (0.0, 0.0), 1.0)
    assert [t.text for t in prims if isinstance(t, Text)] == ["40", "+0.1", "0"]
    prims = dim_prims(DimMark("linear", "40 ±0.05", (0.0, 0.0), (40.0, 0.0), (1.0, 0.0)), (0, 0, 40, 10),
                      (0.0, 0.0), 1.0)
    assert [t.text for t in prims if isinstance(t, Text)] == ["40 ±0.05"]


# --- a hole that leans (#306) ------------------------------------------------------------------------------------


class Leaning(Base):
    """An 8mm hole through the 10mm plate from a datum 25mm above it, its drill running to -X and +Y."""

    normal = (0.2126, 0, 1)  # 12deg off upright

    def build(self):
        super().build()
        self.way = Datum.frame(at=(0 * mm, 0 * mm, 25 * mm), normal=self.normal)
        self.hole = Holes(8 * mm).through(self.way)


@pytest.mark.parametrize("normal, way", [((0.2126, 0, 1), "12° off square toward -X"),
                                         ((1, -1, 4), "19.47° off square toward 45° from -X to +Y"),
                                         ((0, 0, 1), None)])
def test_a_leaning_hole_says_how_far_and_which_way_on_the_sheet(normal, way):
    _, sheet, _ = _drawn(type("Leaning", (Leaning,), {"normal": normal}))
    [call] = [r for r in sheet.auto if r["kind"] == "callout"]
    assert call["text"] == ("⌀8 THRU" if way is None else f"⌀8 THRU, drilled {way}")


def test_a_leaning_hole_is_located_where_its_axis_meets_the_face():
    r, _, _ = _drawn(Leaning)
    node = r.built
    [row] = hole_rows(node, shop_frame(node, r.profile), r.profile, {})[0]
    assert (row.x, row.y, row.z) == pytest.approx((50 - 15 * 0.2126, 30, 10), abs=1e-3)
    assert row.depth == "thru, drilled 12° off square toward -X"


# --- #319: what a drawing leaves out is said on the sheet, which is all the shop gets -------------------------------


def _written(sheet) -> list:
    return [p.text for p in sheet.frame if isinstance(p, Text) and "missing sizes" in p.text]


def test_a_cut_no_size_describes_is_named_on_the_sheet():
    class Slanted(Part):
        process, material = "cnc", "aluminium_6061"

        def build(self):
            self.body = Box(80 * mm, 50 * mm, 25 * mm)
            self.way = Datum.frame(at=(0 * mm, 0 * mm, 40 * mm), normal=(0.2126, 0, 1))
            self.cut = Extrude(Sketch.circle(4 * mm).on(self.way), 60 * mm, cut=True)

    _, sheet, _ = _drawn(Slanted)
    assert _written(sheet) == ["1. missing sizes: slanted.cut: located and sized by its box; its shape is not dimensioned (view top)"]


def test_a_whole_drawing_says_nothing_is_missing():
    class Plate(Part):
        process, material = "cnc", "aluminium_6061"

        def build(self):
            self.body = Box(80 * mm, 50 * mm, 10 * mm)

    assert _written(_drawn(Plate)[1]) == []


def test_more_gaps_than_lines_share_the_last_and_notes_give_way():
    for size, portrait, lines in (("A3", False, 8), ("A4", True, 1)):
        w, h = sheets.size_of(size, portrait)
        empty = Sheet(size, w, h, "1:1", (), ())
        got = sheets.noted(empty, ["deburr"] * 20, ["p.a: not sized", "p.b: not located"])
        texts = [p.text for p in got.frame]
        last = min(got.frame, key=lambda p: p.at[1]).text
        assert len(texts) == lines and last == f"{lines}. missing sizes: p.a: not sized; p.b: not located"
        assert sum("no room left" in n for n in got.notes) == 21 - lines
        assert len({p.at for p in got.frame}) == lines
        x0, y0, x1, _ = sheets.drawing_area(size, portrait)
        assert all(x0 <= p.at[0] and p.at[1] + p.height < y0 and
                   p.at[0] + text_metrics.width(p.text, p.height) <= x1 for p in got.frame)


def test_a_gap_is_told_once_and_its_neighbours_name_does_not_hide_it():
    findings = [Diagnostic("info", "undimensioned-feature", "p", f"p.{n}: not sized") for n in ("cut", "cut2")]
    notes = ["right left out", Unsized("not placed: the cut p.cut2[0]: no tool of it was kept", "top")]
    dims = [{"expr": "p.a.d", "view": "front", "placed": "not placed"}, {"expr": "p.b.d", "view": "front", "placed": "drawn"}]
    assert gaps(findings, notes, dims) == ["the cut p.cut2[0]: no tool of it was kept (view top)", "p.a.d (view front)",
                                           "p.cut: not sized"]
