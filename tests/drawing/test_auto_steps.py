"""The M9 carry-over and the test objects' drawing gaps (2026-10-27): each solid's walls and steps dimensioned
automatically (ordinates of its faces, a cylinder's diameter and axis), so `undimensioned-body` fires only on what is
still not; an external thread's designation and class (the vise's Tr16x4 screw); a welded tube's drawing that gives
its stock and cut length and defers its copes to the 1:1 templates (the bike); and a sheet part's flat pattern with
its bend lines on its drawing (the PC case)."""
import re

import pytest

from aicad import Auto, Box, Cylinder, Extrude, Holes, Part, Sketch, Thread, build, mm, thread, xyz
from aicad.kits.sheet import Flange
from aicad.drawing.lint import BODY_CODE, CODE
from aicad.drawing.model import Seg, Text
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_auto import thread_designation
from aicad.kits.sheet.kernel.drawing_flat import KEY as FLAT
from aicad.profile import Profile
from aicad.thread.spec import ThreadSpec


class Stepped(Part):
    """A 100 x 60 x 10 floor, a 10mm rib across it standing 20mm, a Ø16 boss 15 high and one hole."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.floor = Box(100 * mm, 60 * mm, 10 * mm)
        self.rib = Box(10 * mm, 60 * mm, 20 * mm).at(40 * mm, 0 * mm, 10 * mm)
        self.boss = Cylinder(8 * mm, 15 * mm).at(-20 * mm, 5 * mm, 10 * mm)
        self.hole = Holes(5 * mm, at=[xyz(x=-35 * mm, y=15 * mm)]).through(self.floor.top)


class SteppedBare(Stepped):
    def drawing(self):
        yield Auto(False)


def _ords(sheet, view, edge):
    return sorted(r["value"] for r in sheet.auto if r["kind"] == "ordinate" and r["view"] == view and
                  r["edge"] == edge and r.get("placed") == "drawn")


@pytest.fixture(scope="module")
def stepped():
    r = build(Stepped(), checks=False)
    return r, part_drawing(r, "stepped", r.profile)[0]


def test_a_ribs_and_a_bosss_faces_are_ordinates_from_the_shop_origin(stepped):
    r, sheet = stepped
    # the shop origin is the blank's least corner in its shop frame: the rib's faces at 85 and 95 along shop x
    # (world x 35..45 on a floor from -50, the shop frame turned so x runs from +50), the boss's axis at 30, 35
    top_x = _ords(sheet, "top", "bottom")
    assert {85.0, 95.0} <= set(top_x)
    assert {10.0, 25.0} <= set(_ords(sheet, "front", "left"))  # the floor's top, the boss's top (10 + 15)
    (d,) = [x for x in sheet.auto if x.get("what") == "diameter"]
    assert d["text"] == "⌀16" and d["value"] == 16.0 and d["sized"] == ("stepped.boss",)
    assert d.get("placed") == "drawn"
    rib = [x for x in sheet.auto if x["kind"] == "ordinate" and "stepped.rib" in x["located"]]
    assert {x["value"] for x in rib if x["axis"] == "x"} == {85.0, 95.0}
    # a face on the blank's own is the overall size's: the floor's sides, the rib's ends along y
    y = next(x for x in sheet.auto if x["kind"] == "size" and x["axis"] == "y" and x["what"] == "size")
    assert {"corner stepped.rib y lo", "corner stepped.rib y hi", "corner stepped.floor y lo"} <= set(y["covers"])
    assert not [f for f in sheet.findings if f.code in (BODY_CODE, CODE)], sheet.findings


def test_every_step_ordinate_is_measures(stepped):
    """Each solid's face ordinate equals `measure`'s box of the solid in the shop frame."""
    from aicad.drawing.kernel.drawing_auto import solid_items
    from aicad.kernel.shop_frame import shop_frame

    r, sheet = stepped
    node = r.built
    items, notes = solid_items(r, node, shop_frame(node, r.profile))
    assert not notes
    by = {it["item"]: it for it in items}
    for rec in sheet.auto:
        if rec["kind"] != "ordinate" or rec.get("holes"):
            continue
        for key in rec["covers"]:
            if not key.startswith("corner ") or key.endswith("centre"):
                continue
            _, item, ax, end = key.split(" ")
            if item in by:
                got = by[item]["lo" if end == "lo" else "hi"]["xyz".index(ax)]
                assert abs(got - rec["value"]) < 1e-6, (key, rec["value"], got)


def test_with_no_automatic_dimensions_the_body_is_reported_naming_its_solids():
    r = build(SteppedBare(), checks=False)
    sheet, _ = part_drawing(r, "stepped_bare", r.profile)
    (f,) = [d for d in sheet.findings if d.code == BODY_CODE]
    assert "joins 3 solids (floor, rib, boss)" in f.message
    assert "walls and steps of floor, rib, boss are not dimensioned" in f.message


class Screw(Part):
    """A turned screw: a Ø20 head, a Ø8 journal and an M10 thread 30 long on it."""

    process = "turn"
    material = "steel"

    def build(self):
        self.head = Cylinder(10 * mm, 12 * mm).at(0 * mm, 0 * mm, -12 * mm)
        self.journal = Cylinder(4 * mm, 10 * mm)
        self.thread = Thread(thread.metric("M10"), 30 * mm).on(self.journal.top)


@pytest.fixture(scope="module")
def screw():
    r = build(Screw(), checks=False)
    return r, part_drawing(r, "screw", r.profile)[0]


def test_an_external_thread_has_its_designation_and_class_and_its_length(screw):
    r, sheet = screw
    (c,) = [x for x in sheet.auto if x["kind"] == "callout" and x["feature"] == "screw.thread"]
    assert c["text"] == "M10×1.5-6g" and c["class"] == "6g" and c.get("placed") == "drawn"
    (n,) = [x for x in sheet.auto if x.get("what") == "thread length"]
    assert n["value"] == 30.0 and n["axis"] == "x"  # a turned part's shop x is its axis
    texts = {p.text for v in sheet.views for p in v.prims if isinstance(p, Text)}
    assert "M10×1.5-6g" in texts
    assert not [f for f in sheet.findings if f.code in (BODY_CODE, CODE)], sheet.findings


def test_a_turned_parts_overall_size_reads_as_its_diameter_and_its_steps_by_diameter(screw):
    _, sheet = screw
    dia = sorted(x["text"] for x in sheet.auto if x.get("what") == "diameter")
    assert dia == ["⌀20", "⌀8"]  # the head is the blank's own (its overall size), the journal its own
    # on the turned axis: no ordinates locate the journal across it, its centre line does
    assert not [x for x in sheet.auto if x["kind"] == "ordinate" and "screw.journal" in x["located"] and
                x["axis"] != "x"]


def test_thread_designations():
    tr = ThreadSpec("Tr16x4", "trapezoidal", 16 * mm, 4 * mm)
    assert thread_designation(tr, "7e") == "Tr16×4-7e"
    lh = ThreadSpec("Tr16x4", "trapezoidal", 16 * mm, 4 * mm, hand="left")
    assert thread_designation(lh, "7e") == "Tr16×4LH-7e"
    assert thread_designation(ThreadSpec("M10x1.5", "metric", 10 * mm, 1.5 * mm), None) == "M10×1.5"


SHEET = Profile(process="sheet", material="steel")


class Tray(Part):
    """A 100 x 60mm base, its long sides bent up 20mm, a hole in the base."""

    def build(self):
        self.base = Extrude(Sketch.rect(100 * mm, 60 * mm), 1 * mm)
        self.right = Flange(self.base.side["+u"], height=20 * mm, toward=self.base.end)
        self.left = Flange(self.base.side["-u"], height=20 * mm, toward=self.base.end)
        self.hole = Holes(5 * mm, at=[(0 * mm, 20 * mm)]).through(self.base.end)


def test_a_sheet_parts_drawing_has_its_flat_pattern_with_bend_lines_and_their_ordinates():
    from aicad.kits.sheet.kernel.sheet_lints import flat_of

    r = build(Tray(), SHEET, checks=False)
    sheet, _ = part_drawing(r, "tray", r.profile)
    flat = flat_of(r.built, r.profile)
    view = sheet.view(FLAT)
    assert view.label == "Flat pattern, 1mm"
    sizes = sorted(x["value"] for x in sheet.auto if x["view"] == FLAT and x["kind"] == "size")
    assert sizes == pytest.approx(sorted(flat.size), abs=1e-6)
    bends = sorted(min(b.line[0][0], b.line[1][0]) for b in flat.bends)
    assert len(bends) == 2 and all(abs(b.line[0][0] - b.line[1][0]) < 1e-9 for b in flat.bends)
    ords = sorted(x["value"] for x in sheet.auto if x["view"] == FLAT and x["kind"] == "ordinate" and
                  not x["origin"] and x["what"] == "bend line")
    x0 = min(p for prim in flat.edges if isinstance(prim, Seg) for p in (prim.a[0], prim.b[0]))
    assert ords == pytest.approx([b - x0 for b in bends], abs=1e-6)
    # drawings, round two: the hole is located on the flat too, along both edges
    assert sorted(x["edge"] for x in sheet.auto if x["view"] == FLAT and x.get("what") == "hole") == ["bottom", "left"]
    assert all(x.get("placed") == "drawn" for x in sheet.auto if x["view"] == FLAT)
    from aicad.kits.sheet.kernel.fab_sheet import bend_note

    texts = [p.text for p in view.prims if isinstance(p, Text)]
    assert sorted(t for t in texts if t.startswith(("UP", "DOWN"))) == sorted(bend_note(b) for b in flat.bends)
    assert len([p for p in view.prims if isinstance(p, Seg) and p.kind == "centre"]) >= 2


def test_a_welded_tubes_drawing_defers_its_copes_to_the_templates():
    from aicad import Assembly
    from aicad.kits import weld

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=38.1 * mm,
                                 wall=1.65 * mm)
            self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 200 * mm), od=25.4 * mm,
                                    wall=0.889 * mm)
            self.j = weld.cope(self.branch, onto=self.run)

    r = build(Tee(), Profile(process="none", material="steel_4130"), checks=False)
    sheet, notes = part_drawing(r, "branch", r.profile)
    text = " ".join(p.text for p in sheet.frame if isinstance(p, Text))
    assert "TUBE: Ø25.4 x 0.889mm" in text and "cut " in text
    assert re.search(r"START: coped onto run \(welds/P\d+-branch-start\.svg, [\d.]+mm deep\)", text), text
    assert "END: " in text
    assert "COPES: print each template at 100%" in text
    assert not [f for f in sheet.findings if f.code == CODE], sheet.findings  # the cope and the bore: the templates'
    assert not [n for n in notes if "bore" in n]
    assert "⌀25.4" in [x["text"] for x in sheet.auto if x.get("what") == "diameter"]  # its outside: a round


def test_a_tube_of_another_process_keeps_its_notes():
    """A tube's notes are the `tube` trait's, whatever its process (O2 fix batch: every process's drawing hook is asked
    of every part, each keeping its own guard): a `weld.Tube` subclass made `process = "cnc"` keeps its TUBE, START and
    END notes and its copes deferred to the templates."""
    from aicad import Assembly
    from aicad.kits import weld

    class MilledTube(weld.Tube):
        process = "cnc"

    class Tee(Assembly):
        def build(self):
            self.run = weld.tube((-150 * mm, 0 * mm, 0 * mm), (150 * mm, 0 * mm, 0 * mm), od=38.1 * mm,
                                 wall=1.65 * mm)
            self.branch = weld.tube((0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 200 * mm), od=25.4 * mm,
                                    wall=0.889 * mm, cls=MilledTube)
            self.j = weld.cope(self.branch, onto=self.run)

    r = build(Tee(), Profile(process="none", material="steel_4130"), checks=False)
    sheet, notes = part_drawing(r, "branch", r.profile)
    text = " ".join(p.text for p in sheet.frame if isinstance(p, Text))
    assert "TUBE: Ø25.4 x 0.889mm" in text and "cut " in text
    assert re.search(r"START: coped onto run \(welds/P\d+-branch-start\.svg, [\d.]+mm deep\)", text), text
    assert "END: " in text
    assert not [n for n in notes if "bore" in n]  # its bore still the stock's, never a pocket
