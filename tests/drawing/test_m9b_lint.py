"""M9b Task 10 (spec §10): the `undimensioned-feature` lint. A plate with every kind of manufacturing feature (holes
from three faces, a pocket, a fillet, a chamfer, a clip's mount) has none; `Auto(False)` leaves every feature
neither located nor sized, a declared `Dim` covers the half it names; a record `not placed` counts for nothing, nor
does a hole with one edge's ordinate. The findings reach the drawing's reply, its CLI text and the fab pack's
`GAPS.md`, and a build never raises them. Also the Task 10 fixes: a section given to `part_drawing` reads the part's
own axes, and a section of one pattern instance leaves its twin's body as it was."""
import json
import shutil
from pathlib import Path

import pytest
from OCP.BRep import BRep_Tool
from OCP.BRepGProp import BRepGProp
from OCP.GProp import GProp_GProps
from OCP.TopAbs import TopAbs_EDGE, TopAbs_FACE
from OCP.TopExp import TopExp_Explorer
from OCP.TopoDS import TopoDS

from aicad import Assembly, Auto, Box, Dim, Holes, Part, Pose, Section, build, hole, mm, xyz
from aicad import M4
from aicad.cli import main
from aicad.drawing.lint import CODE, LintFeature, undimensioned
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_export import write_drawings
from aicad.replies import drawing_text

from .test_auto_dims import Plate, Turned

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"


@pytest.fixture(scope="module")
def turned():
    return build(Turned(), checks=False)


def test_every_feature_kind_is_located_and_sized(turned):
    sheet, _ = part_drawing(turned, "turned.plate", turned.profile)
    assert sheet.findings == ()
    assert CODE not in {d.code for d in turned.diagnostics}  # never a build lint


class Walled(Part):
    """W4: a window cut its wall's depth from a datum frame on the wall's face (the mains case's inlet cut-out)."""
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        from aicad import Datum, Extrude, Sketch

        self.body = Box(60 * mm, 40 * mm, 6 * mm)
        self.face = Datum.frame(at=(0 * mm, 0 * mm, 3 * mm), normal="+z")
        self.window = Extrude(Sketch.rect(20 * mm, 10 * mm).on(self.face, offset=xyz(x=10 * mm, y=5 * mm)), 6 * mm,
                              cut=True)


def test_a_cut_its_walls_depth_from_a_datum_is_a_cut_out_located_and_sized():
    r = build(Walled(), checks=False)
    sheet, notes = part_drawing(r, "walled", r.profile)
    assert sheet.findings == (), [d.message for d in sheet.findings]
    assert not [n for n in notes if "window" in n], notes


class Bare(Plate):
    def drawing(self):
        yield Auto(False)


class Declared(Plate):
    def drawing(self):
        yield Auto(False)
        yield Dim.distance(self.body.left, self.cb, view="top")  # locates cb along x
        yield Dim.distance(self.body.front, self.cb, view="top")  # and along y
        yield Dim.diameter("cl", view="top")  # sizes each hole of cl


def test_auto_false_leaves_every_feature_undimensioned_and_a_dim_covers_its_half():
    r = build(Bare(), checks=False)
    sheet, _ = part_drawing(r, r.built.part.path, r.profile)
    p = r.built.part.path
    got = {d.message for d in sheet.findings}
    names = ("cl", "cb", "under", "side", "pocket", "round", "edge")
    assert got == {f"{p}.{n}: neither located nor sized on its drawing" for n in names}
    assert all(d.level == "info" and d.code == CODE and d.path == p and d.source for d in sheet.findings)
    r = build(Declared(), checks=False)
    sheet, _ = part_drawing(r, r.built.part.path, r.profile)
    p = r.built.part.path
    got = {d.message for d in sheet.findings}
    assert f"{p}.cb: not sized" in got and f"{p}.cl: not located" in got
    assert {x for x in got if x.startswith((f"{p}.cb:", f"{p}.cl:"))} == {f"{p}.cb: not sized", f"{p}.cl: not located"}
    assert sheet.dims[0]["located"] == (f"{p}.body", f"{p}.cb") and sheet.dims[2]["sized"] == (f"{p}.cl",)
    assert sheet.dims[0]["covers"] == ("located B1 x",) and sheet.dims[1]["covers"] == ("located B1 y",)


def _ordinate(axis, hole_id, placed="drawn"):
    return {"kind": "ordinate", "covers": (f"located {hole_id} {axis}",), "placed": placed}


CALL = {"kind": "callout", "covers": ("sized A1",), "placed": "drawn"}
H = LintFeature("p.h", ("A1",), "f.py:3", (((("located A1 x"),),), ((("located A1 y"),),)), (((("sized A1"),),),))


@pytest.mark.parametrize("auto, dims, what", [
    ([_ordinate("x", "A1"), _ordinate("y", "A1"), CALL], [], None),
    ([_ordinate("x", "A1", "table"), _ordinate("y", "A1", "table"), {**CALL, "placed": "table"}], [], None),
    ([_ordinate("x", "A1"), CALL], [], "not located"),  # one edge only
    ([_ordinate("x", "A1"), _ordinate("y", "A1"), {**CALL, "placed": "not placed"}], [], "not sized"),
    ([_ordinate("x", "A1"), _ordinate("y", "A1"), {**CALL, "covers": ("sized A2",)}], [], "not sized"),
    ([CALL], [{"covers": ("located A1 x", "located A1 y"), "placed": "drawn"}], None),
    ([CALL], [{"covers": ("located A1 x",), "placed": "drawn"}], "not located"),  # its own direction only
    ([CALL], [{"covers": ("located A1 x", "located A1 y"), "placed": "not placed"}], "not located"),
    ([], [], "neither located nor sized on its drawing"),
])
def test_coverage(auto, dims, what):
    got = undimensioned("p", [H], auto, dims)
    assert [d.message for d in got] == ([] if what is None else [f"p.h: {what}"])


def test_the_reply_and_the_cli_text_carry_the_findings(tmp_path):
    r = build(Bare(), checks=False)
    (row,) = write_drawings(r, r.profile, tmp_path, formats=["svg"])
    assert len(row["diagnostics"]) == 7 and row["diagnostics"][0]["code"] == CODE
    lines = drawing_text({"drawings": [row]})
    assert f"  info: {CODE}: {r.built.part.path}.cl: neither located nor sized on its drawing" in lines


def test_the_fab_pack_lists_them_in_gaps(tmp_path, monkeypatch, capsys):
    root = Path(shutil.copytree(KIT, tmp_path / "kit"))
    src = root / "parts" / "kit.py"
    text = src.read_text().replace("from aicad import (", "from aicad import (Auto, ")
    text = text.replace("__main_part__ = Kit", "\n\nclass _Bare(Cap):\n    def drawing(self):\n"
                        "        yield Auto(False)\n\n\n__main_part__ = Kit")
    src.write_text(text.replace("self.cap = Cap()", "self.cap = _Bare()"))
    monkeypatch.chdir(root)
    assert main(["export", "parts/kit.py", "--format", "fab", "--json"]) == 0
    reply = json.loads(capsys.readouterr().out)
    gaps = [g for g in reply["gaps"] if CODE in g["what"]]
    assert [(g["where"], g["what"]) for g in gaps] == [
        ("cap", f"P03 drawing: {CODE}: kit.cap.holes: neither located nor sized on its drawing")]
    assert "kit.cap.holes: neither located nor sized" in (root / "out" / "fab" / "GAPS.md").read_text()


# --- the Task 10 fixes --------------------------------------------------------------------------------------------


class Tab(Part):
    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(60 * mm, 40 * mm, 8 * mm)
        self.taps = Holes(hole.tapped(M4), at=[xyz(x=-15 * mm, y=0 * mm), xyz(x=15 * mm, y=0 * mm)]
                          ).through(self.body.top)


class Pair(Assembly):
    def build(self):
        self.tabs = Tab().at_each([Pose(0 * mm, y * mm, 0 * mm) for y in (0, 100)])


def _faces_volume_tolerance(shape):
    n, ex, tol = 0, TopExp_Explorer(shape, TopAbs_FACE), 0.0
    while ex.More():
        n += 1
        ex.Next()
    ex = TopExp_Explorer(shape, TopAbs_EDGE)
    while ex.More():
        tol = max(tol, BRep_Tool.Tolerance_s(TopoDS.Edge(ex.Current())))
        ex.Next()
    props = GProp_GProps()
    BRepGProp.VolumeProperties_s(shape, props)
    return n, round(props.Mass(), 6), tol


def test_a_section_of_one_instance_leaves_its_twin_as_it_was():
    r = build(Pair(), checks=False)
    twin = r.built.children["tabs[1]"]
    before = _faces_volume_tolerance(twin.local_body.shape)
    sheet, _ = part_drawing(r, "pair.tabs[0]", r.profile, sections=[Section("A", "x", -15, "top")])
    assert sheet.view("A").prims
    assert _faces_volume_tolerance(twin.local_body.shape) == before
    assert _faces_volume_tolerance(r.built.children["tabs[0]"].local_body.shape) == before
