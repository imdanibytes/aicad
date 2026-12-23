"""Drawings, round two (2026-10-28): what a maker cuts is dimensioned on the owning part's drawing. An assembly's
`Cut` of a part (a mortise, a peg hole, a notch) is read from the region its tool removes from the blank
(`kernel.drawing_regions`); a part placed turned off the world's axes has its solids' ordinates inside its blank; a
part's precision follows its process; a turned part's bores, steps and O-ring grooves are dimensioned, the grooves
with ISO 3601-2's limits; an external thread is drawn cosmetic and called out when its start face merged; an
L-profile's inner corner is an ordinate; a sheet part's flat view locates its holes; a turned bore is no
`unlisted-hole`."""
import math

import numpy as np
import pytest

from aicad import (
    Assembly,
    Box,
    Cut,
    Cylinder,
    Datum,
    Extrude,
    Part,
    Revolve,
    Sketch,
    Thread,
    Tool,
    build,
    mm,
    thread,
)
from aicad.core import iso286 as tolerance
from aicad.drawing.lint import BODY_CODE, CODE
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_auto import cut_items
from aicad.kernel.shop_frame import shop_frame
from aicad.kits import fluid


def _ords(sheet, view, edge=None):
    return sorted(r["value"] for r in sheet.auto if r["kind"] == "ordinate" and r["view"] == view and
                  (edge is None or r["edge"] == edge) and r.get("placed") == "drawn")


def _clean(sheet):
    return not [f for f in sheet.findings if f.code in (BODY_CODE, CODE)]


# --- an assembly's cuts --------------------------------------------------------------------------------------------


class Beam(Part):
    """A 300 x 40 x 30 beam."""

    process = "wood"
    material = "white_oak"

    def build(self):
        self.stock = Box(300 * mm, 40 * mm, 30 * mm)


class Chisel(Tool):
    """A 60 x 10 x 20 mortise's envelope, its top 5mm above the beam."""

    def build(self):
        self.body = Box(60 * mm, 10 * mm, 25 * mm)


class Peg(Tool):
    def build(self):
        self.body = Cylinder(5 * mm, 50 * mm)


class Wedge(Tool):
    """A triangular prism through the beam's 40mm, along y: a notch in its underside."""

    def build(self):
        self.plane = Datum.frame(at=(0 * mm, 30 * mm, 0 * mm), normal="-y")
        self.body = Extrude(Sketch.polygon(points=[(0 * mm, 0 * mm), (30 * mm, 0 * mm), (10 * mm, 12 * mm)])
                            .on(self.plane), 60 * mm)


class Jointed(Assembly):
    def build(self):
        self.beam = Beam()
        self.chisel = Chisel().at(-100 * mm, 0 * mm, 10 * mm)  # z 10..35 against the beam's 0..30: 20 deep
        self.mortise = Cut(self.beam, by=self.chisel)
        self.peg = Peg().at(80 * mm, 0 * mm, -10 * mm)
        self.pegged = Cut(self.beam, by=self.peg)
        self.wedge = Wedge().at(20 * mm, 0 * mm, 0 * mm)
        self.notch = Cut(self.beam, by=self.wedge)


@pytest.fixture(scope="module")
def jointed():
    r = build(Jointed(), checks=False)
    return r, part_drawing(r, "jointed.beam", r.profile)[0]


def test_an_assembly_cut_is_read_from_the_region_it_removes(jointed):
    r, _ = jointed
    node = r.built.children["beam"]
    items, notes = cut_items(r, node, shop_frame(node, r.profile), r.built)
    assert not notes
    by = {c["feature"]: c for c in items}
    m = by["jointed.mortise"]
    assert m["shape"] == "box" and m["depth"] == pytest.approx(20.0)
    assert sorted(m["hi"] - m["lo"]) == pytest.approx([10.0, 20.0, 60.0])
    p = by["jointed.pegged"]
    assert p["shape"] == "round" and p["depth"] is None and p["round"][1] == pytest.approx(10.0)
    w = by["jointed.notch"]
    assert w["shape"] == "prism" and len(w["verts"]) == 3


def test_the_beams_drawing_dimensions_its_mortise_peg_hole_and_notch(jointed):
    _, sheet = jointed
    texts = {r["text"] for r in sheet.auto if r.get("placed") == "drawn"}
    assert "⌀10 THRU" in texts
    depth = [r for r in sheet.auto if r.get("what") == "depth" and "jointed.mortise" in r["sized"]]
    assert depth and depth[0]["text"] == "20"
    assert _clean(sheet), sheet.findings
    assert not any(f.code == CODE and "not checked (assembly cut)" in f.message for f in sheet.findings)


def test_a_wood_part_prints_whole_millimetres(jointed):
    _, sheet = jointed
    for r in sheet.auto:
        if r["kind"] in ("ordinate", "size") and r.get("what") != "groove width":
            assert "." not in r["text"], r


def test_num_keeps_a_whole_numbers_zeros_and_rounds_halves_up():
    assert tolerance.num(710, 0) == "710"
    assert tolerance.num(900.0, 0) == "900"
    assert tolerance.num(8.5, 0) == "9"
    assert tolerance.num(-8.5, 0) == "-9"
    assert tolerance.num(2.675, 2) == "2.68"
    assert tolerance.num(40.00000000000006, 0) == "40"
    assert tolerance.num(-0.0001, 3) == "0"
    assert tolerance.num(0.015, 4) == "0.015"
    assert tolerance.num(1e25, 3) == "1" + "0" * 25  # past the default context's 28 digits


# --- a round cut kept only as its box (review fix: its region is what the body leaves empty) ----------------------

class Puck(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 12 * mm)
        self.bore = Extrude(Sketch.circle(5 * mm).on(self.body.top, offset=(10 * mm, 5 * mm)), 5 * mm, cut=True)
        self.slot = Extrude(Sketch.slot(8 * mm, 2.2 * mm).on(self.body.top, offset=(-5 * mm, 10 * mm)), 3 * mm,
                            cut=True)
        self.axis = Datum.axial("+z", at=(-15 * mm, -8 * mm, 0 * mm))
        self.turned = Revolve(Sketch.polygon(points=[(0 * mm, -1 * mm), (4 * mm, -1 * mm), (4 * mm, 6 * mm),
                                                     (0 * mm, 6 * mm)]).on(self.axis), cut=True)


def test_a_round_tool_kept_as_its_box_is_read_round():
    from aicad.drawing.kernel.drawing_regions import regions

    r = build(Puck(), checks=False)
    node = r.built
    f = node.part.bore
    assert all(b.solid is None for b in node.tools[(f, None)])  # the evaluation dropped its solid
    got = regions(node, shop_frame(node, r.profile), f)
    assert [g["shape"] for g in got] == ["round"]
    assert got[0]["round"][1] == pytest.approx(10, abs=1e-6) and got[0]["depth"] == pytest.approx(5, abs=1e-6)
    [slot] = regions(node, shop_frame(node, r.profile), node.part.slot)
    assert slot["shape"] == "slot" and slot["slot"][2] == pytest.approx(2.2, abs=1e-6)
    assert np.linalg.norm(slot["slot"][1] - slot["slot"][0]) + 2.2 == pytest.approx(8, abs=1e-6)


def test_a_revolve_off_the_blanks_axis_is_located():
    r = build(Puck(), checks=False)
    sheet = part_drawing(r, "puck", r.profile)[0]
    covered = {k for rec in sheet.auto if rec.get("placed") in ("drawn", "table") for k in rec["covers"]}
    assert {"located puck.turned x", "located puck.turned y"} <= covered
    assert not [f for f in sheet.findings if f.code == CODE and "turned" in f.message]


# --- a part placed turned off the world's axes ---------------------------------------------------------------------


class Rafter(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(20 * mm, 30 * mm, 400 * mm)
        self.web = Box(20 * mm, 10 * mm, 100 * mm).at(0 * mm, 20 * mm, 100 * mm)


class Pitched(Assembly):
    def build(self):
        self.rafter = Rafter().at(0 * mm, 0 * mm, 0 * mm, axis=(math.cos(math.radians(25)), 0.0,
                                                                  math.sin(math.radians(25))))


def test_a_pitched_parts_ordinates_lie_inside_its_blank():
    """The pitched rafter's (shed finding): its solids' boxes were the world box's corners turned into the shop
    frame, out past the blank (669.533, -551.673)."""
    r = build(Pitched(), checks=False)
    sheet = part_drawing(r, "pitched.rafter", r.profile)[0]
    size = shop_frame(r.built.children["rafter"], r.profile).size
    for rec in sheet.auto:
        if rec["kind"] == "ordinate":
            k = "xyz".index(rec["axis"])
            assert -1e-6 <= rec["value"] <= size[k] + 1e-6, rec


# --- a turned part -------------------------------------------------------------------------------------------------

GLAND = fluid.Gland(fluid.oring(20 * mm, 2 * mm), "piston", 24 * mm)


class Spool(Part):
    """A turned spool: Ø30 x 40, a stepped bore (Ø12 to 10, Ø16 from 30), an O-ring groove at 20 on a Ø23.9 land,
    and an M30x1.5 thread on a Ø30 shank above."""

    process = "turn"
    material = "brass"

    def build(self):
        self.axial = Datum.axial("+z")
        land = GLAND.part_d.value / 2
        self.blank = Revolve(Sketch.polygon(points=[(0 * mm, 0 * mm), (15 * mm, 0 * mm), (15 * mm, 12 * mm),
                                                    (land * mm, 12 * mm), (land * mm, 40 * mm), (0 * mm, 40 * mm)])
                             .on(self.axial))
        self.bore = Revolve(Sketch.polygon(points=[(0 * mm, -1 * mm), (6 * mm, -1 * mm), (6 * mm, 30 * mm),
                                                   (8 * mm, 30 * mm), (8 * mm, 41 * mm), (0 * mm, 41 * mm)])
                            .on(self.axial), cut=True)
        self.groove = Revolve(GLAND.section(25 * mm).on(self.axial), cut=True)
        self.thread = Thread(thread.metric("M30x1.5"), 10 * mm).on(self.blank.side[0])


@pytest.fixture(scope="module")
def spool():
    r = build(Spool(), checks=False)
    return r, part_drawing(r, "spool", r.profile)[0]


def test_a_turned_parts_bore_steps_and_shoulders_are_dimensioned(spool):
    _, sheet = spool
    texts = {r["text"] for r in sheet.auto if r.get("placed") == "drawn"}
    assert {"⌀12", "⌀16"} <= texts, texts
    axial = {r["value"] for r in sheet.auto if r["kind"] == "ordinate" and "spool.bore" in r["located"]}
    assert {round(v, 3) for v in axial} == {40.0}, axial  # the bore's step at 30, the thread's 10 below the blank
    assert _clean(sheet), sheet.findings


def test_an_oring_groove_carries_iso_3601_limits(spool):
    _, sheet = spool
    d = [r for r in sheet.auto if r.get("what") == "diameter" and "spool.groove" in r["sized"]]
    assert d and " h9 " in d[0]["text"], d
    assert d[0]["text"].startswith(f"⌀{tolerance.num(GLAND.groove_d.value, 3)} h9")
    w = [r for r in sheet.auto if r.get("what") == "groove width"]
    assert w and w[0]["text"] == f"{tolerance.num(GLAND.width.value, 3)} +0.25/0"


def test_an_external_thread_is_called_out_and_drawn_cosmetic(spool):
    _, sheet = spool
    calls = [r for r in sheet.auto if r["kind"] == "callout" and r["feature"] == "spool.thread"]
    assert calls and calls[0]["text"].startswith("M30")
    length = [r for r in sheet.auto if r.get("what") == "thread length"]
    assert length and length[0]["value"] == pytest.approx(10.0)
    thin = [p for v in sheet.views for p in v.prims if getattr(p, "kind", None) == "thread"]
    assert thin  # the minor diameter's thin lines (ISO 6410-1)


def test_the_cosmetic_body_draws_no_helix():
    from aicad.drawing.kernel.drawing_views import cosmetic_body, project_views, shop_body, thread_sites

    r = build(Spool(), checks=False)
    node = r.built
    frame = shop_frame(node, r.profile)
    sites = thread_sites(node, frame)
    assert len(sites) == 1 and sites[0].major == pytest.approx(15.0) and sites[0].length == pytest.approx(10.0)
    plain = project_views(cosmetic_body(shop_body(node, r.profile, frame), sites), ["front"])["front"]
    helix = project_views(shop_body(node, r.profile, frame), ["front"])["front"]
    assert len(plain.prims) < len(helix.prims) / 3


def test_a_turned_bore_is_no_unlisted_hole(spool):
    from aicad.hole.kernel.fab_holes import hole_rows

    r, _ = spool
    node = r.built
    _, found = hole_rows(node, shop_frame(node, r.profile), r.profile, {})
    assert not [d for d in found if d.code == "unlisted-hole"], found


# --- steps inside one sketch, and a flat pattern's holes -----------------------------------------------------------


class Ell(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.ell = Extrude(Sketch.polygon(points=[(0 * mm, 0 * mm), (60 * mm, 0 * mm), (60 * mm, 10 * mm),
                                                  (15 * mm, 10 * mm), (15 * mm, 40 * mm), (0 * mm, 40 * mm)]),
                           30 * mm)


def test_an_l_profiles_inner_corner_is_an_ordinate():
    r = build(Ell(), checks=False)
    sheet = part_drawing(r, "ell", r.profile)[0]
    inner = [x for x in sheet.auto if x["kind"] == "ordinate" and "ell.ell" in x["located"]]
    assert {(x["axis"], x["value"]) for x in inner} >= {("x", 15.0), ("y", 10.0)}


def test_a_flat_patterns_holes_are_located():
    from types import SimpleNamespace

    from shapely.geometry import Point, box

    from aicad.drawing.model import Seg, View2D
    from aicad.kits.sheet.kernel.drawing_flat import flat_dims
    from aicad.kits.sheet.kernel.unfold import FlatHole

    view = View2D.of("flat", [Seg((0, 0), (100, 0)), Seg((100, 0), (100, 50)), Seg((100, 50), (0, 50)),
                              Seg((0, 50), (0, 0))])
    holes = [FlatHole(Point(30, 20).buffer(4, 256), (), None, 8.0), FlatHole(box(60, 10, 80, 15), (), None, 5.0)]
    flat = SimpleNamespace(bends=[], holes=holes)
    recs, marks, notes = flat_dims(view, flat, 0, places=1)
    bottom = sorted(r["value"] for r in recs if r["kind"] == "ordinate" and r["edge"] == "bottom")
    left = sorted(r["value"] for r in recs if r["kind"] == "ordinate" and r["edge"] == "left")
    assert bottom == pytest.approx([0, 30, 60, 80]) and left == pytest.approx([0, 10, 15, 20])
    assert len(marks) == len(recs) and not notes
