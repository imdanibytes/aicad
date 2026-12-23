"""What no plain size says of a body, on the smallest part that has it: a sweep by its path's points and its section, a
draft by its angle and neutral plane, a face split by its plane; and pockets by what they are (shallow depths written
out, a round, slotted, rounded or three-cornered outline, many of them in a table)."""
import pytest

from aicad import Box, Cylinder, Datum, Draft, Extrude, Fillet, Part, Sketch, Split, Sweep, Thread, build, deg, mm, thread
from aicad.core.spine import Spine
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.lint import BODY_CODE, CODE
from aicad.drawing.model import Text


def drawn(cls):
    """`(the sheet, the texts on it)` of a build of `cls`, which must have no undimensioned body or feature."""
    r = build(cls(), checks=False)
    sheet, _ = part_drawing(r, r.built.part.path, r.profile)
    return sheet, [p.text for v in sheet.views for p in v.prims if isinstance(p, Text)]


def lost(sheet):
    return [f for f in sheet.findings if f.code in (BODY_CODE, CODE)]


class Made(Part):
    process = "cnc"
    material = "aluminium_6061"


class Runner(Made):
    """A bored pipe with one bend, off a flange."""

    def build(self):
        self.flange = Box(60 * mm, 60 * mm, 10 * mm)
        path = Spine.lines([(0 * mm, 0 * mm, 5 * mm), (0 * mm, 0 * mm, 60 * mm), (80 * mm, 0 * mm, 60 * mm)],
                           bend=20 * mm)
        self.pipe = Sweep(Sketch.circle(12 * mm), path)
        self.bore = Sweep(Sketch.circle(9 * mm), path, cut=True)


def test_a_sweep_is_drawn_by_its_path_and_its_section():
    sheet, texts = drawn(Runner)
    assert not lost(sheet)
    assert "⌀24 along path 1" in texts and "⌀18 cut along path 1" in texts
    assert texts.count("Path 1") == 1 and "Path 2" not in texts  # one path, one table
    assert {"R", "20", "Z"} <= set(texts)
    assert next(r for r in sheet.auto if r["kind"] == "path")["placed"] == "table"


class Polygonal(Made):
    def build(self):
        self.foot = Box(40 * mm, 40 * mm, 5 * mm)
        path = Spine.lines([(0 * mm, 0 * mm, 0 * mm), (0 * mm, 0 * mm, 60 * mm)])
        self.bar = Sweep(Sketch.polygon(points=[(-8 * mm, -7 * mm), (8 * mm, -7 * mm), (0 * mm, 9 * mm)]), path)


def test_a_section_the_drawing_cannot_size_stays_a_finding():
    sheet, texts = drawn(Polygonal)
    assert any("section as the model's" in t for t in texts)
    assert ["of bar are not dimensioned" in f.message for f in lost(sheet)] == [True]


class Tapered(Made):
    def build(self):
        self.block = Box(60 * mm, 40 * mm, 30 * mm)
        self.lean = Draft([self.block.left, self.block.right], 3 * deg, neutral=self.block.bottom)


def test_a_draft_is_called_out_with_its_neutral_plane():
    sheet, texts = drawn(Tapered)
    assert not lost(sheet) and "2× draft 3°, narrowing from Z 0" in texts


class Halved(Made):
    def build(self):
        self.block = Box(60 * mm, 40 * mm, 30 * mm)
        self.pocket = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.block.top), 12 * mm, cut=True)
        self.line = Split(self.block.front, at=self.pocket.end)


def test_a_split_is_located_by_its_plane():
    sheet, texts = drawn(Halved)
    assert not lost(sheet) and "18" in texts


def rounded(w, h, r):
    """A `w` × `h` outline with its corners rounded `r`."""
    a, b = w / 2, h / 2
    return (Sketch.path((-(a - r) * mm, -b * mm)).line_to(((a - r) * mm, -b * mm))
            .arc_to((a * mm, -(b - r) * mm), radius=r * mm).line_to((a * mm, (b - r) * mm))
            .arc_to(((a - r) * mm, b * mm), radius=r * mm).line_to((-(a - r) * mm, b * mm))
            .arc_to((-a * mm, (b - r) * mm), radius=r * mm).line_to((-a * mm, -(b - r) * mm))
            .arc_to((-(a - r) * mm, -b * mm), radius=r * mm).close())


class Inlaid(Part):
    process = "wood"
    material = "oak"

    def build(self):
        self.board = Box(300 * mm, 200 * mm, 20 * mm)
        top = self.board.top
        self.panel = Extrude(rounded(40, 30, 3).on(top).at_each([(-90 * mm, 40 * mm), (0 * mm, 40 * mm)]), 1.5 * mm,
                             cut=True)
        self.disc = Extrude(Sketch.circle(15 * mm).on(top, offset=(0 * mm, -30 * mm)), 2 * mm, cut=True)
        self.groove = Extrude(Sketch.slot(60 * mm, 10 * mm).on(top, offset=(-80 * mm, -30 * mm)), 0.6 * mm, cut=True)
        self.leaf = Extrude(Sketch.polygon(points=[(30 * mm, -40 * mm), (40 * mm, -10 * mm), (20 * mm, -10 * mm)])
                            .on(top, offset=(60 * mm, 0 * mm)), 2.5 * mm, cut=True)


def test_shallow_pockets_keep_their_depth_and_their_outline():
    """Wood is written to 1mm, but not a 1.5mm depth: `2` would be another inlay."""
    sheet, texts = drawn(Inlaid)
    assert not lost(sheet)
    assert {"1.5", "2.5", "⌀30 ↧2", "8× R3"} <= set(texts)
    assert any(t.startswith("slot 10 × ") and t.endswith("↧0.6") for t in texts)


class Blended(Made):
    """A pocket with its uprights and its floor filleted: its floor is 34 x 24, it is 40 x 30."""

    def build(self):
        self.block = Box(100 * mm, 60 * mm, 30 * mm)
        self.pocket = Extrude(Sketch.rect(40 * mm, 30 * mm).on(self.block.top), 12 * mm, cut=True)
        self.floor = Fillet(3 * mm, edges_of=self.pocket.end)


def test_a_pocket_is_sized_by_its_walls_not_its_blended_floor():
    sheet, _ = drawn(Blended)
    assert not lost(sheet)
    at = {(r["edge"], r["value"]) for r in sheet.auto if r["kind"] == "ordinate" and "blended.pocket" in r["sized"]}
    assert {round(v, 3) for e, v in at if e == "bottom"} == {30.0, 70.0}
    assert {round(v, 3) for e, v in at if e == "left"} == {15.0, 45.0}


class Lapped(Made):
    """An end lapped by a tool far larger than the part, from inside it outward and from above it down."""

    outward = True

    def build(self):
        self.block = Box(100 * mm, 60 * mm, 10 * mm)
        if self.outward:
            self.lap = Extrude(Sketch.rect(900 * mm, 900 * mm).at(484 * mm, 0 * mm, 5 * mm), 900 * mm, cut=True)
        else:
            self.above = Datum.offset(self.block.top, 390 * mm)
            self.lap = Extrude(Sketch.rect(900 * mm, 900 * mm).on(self.above, offset=(484 * mm, 0 * mm)), 395 * mm, cut=True)


@pytest.mark.parametrize("outward", [True, False])
def test_a_cut_is_as_deep_as_the_blank_not_as_its_tool(outward):
    sheet, _ = drawn(type("Lapped", (Lapped,), {"outward": outward}))
    assert not lost(sheet) and sheet.scale == "1:1"
    assert max(r["value"] for r in sheet.auto) == pytest.approx(100.0)
    assert [r["value"] for r in sheet.auto if r.get("what") == "depth"] == [pytest.approx(5.0)]


class Leaning(Made):
    def build(self):
        self.block = Box(60 * mm, 60 * mm, 30 * mm)
        self.pocket = Extrude(Sketch.circle(10 * mm).on(self.block.top), 20 * mm, cut=True, taper=2 * deg)


def test_a_drafted_pockets_note_says_its_walls_lean():
    sheet, _ = drawn(Leaning)
    assert [n for n in sheet.notes if "walls lean 2°" in n]


class Lattice(Made):
    def build(self):
        self.plate = Box(240 * mm, 100 * mm, 6 * mm)
        self.cells = Extrude(Sketch.rect(12 * mm, 10 * mm).on(self.plate.top).at_each(
            [((-105 + 21 * i + 3 * (j % 2)) * mm, (-36 + 18 * j) * mm) for i in range(10) for j in range(5)]), None,
            cut=True)


def test_a_lattice_of_cut_outs_goes_in_a_table():
    sheet, texts = drawn(Lattice)
    assert not lost(sheet)
    assert {"Cut-out", "A1", "A50", "A1-A50", "12 × 10 THRU"} <= set(texts)


class Stud(Made):
    trim = "none"

    def build(self):
        self.stem = Cylinder(10 * mm, 30 * mm)
        self.thread = Thread(thread.metric("M10"), 20 * mm).on(self.stem.top)
        if self.trim == "end":
            self.cut = Extrude(Sketch.rect(20 * mm, 20 * mm).on(self.thread.end), 8 * mm, cut=True)
        elif self.trim == "slot":
            self.cut = Extrude(Sketch.rect(3 * mm, 30 * mm).on(self.thread.end), 4 * mm, cut=True)


@pytest.mark.parametrize("trim, length", [("none", 20.0), ("end", 12.0), ("slot", 20.0)])
def test_a_thread_is_as_long_as_what_is_left_of_it(trim, length):
    r = build(type("Stud", (Stud,), {"trim": trim})(), checks=False)
    sheet, _ = part_drawing(r, r.built.part.path, r.profile)
    assert [x["value"] for x in sheet.auto if x.get("what") == "thread length"] == [pytest.approx(length)]
