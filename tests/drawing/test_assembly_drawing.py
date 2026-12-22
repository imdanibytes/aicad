"""M9 Task 12 (spec §12): the assembly drawing. The f1_kit's sheet balloons every row with a visible part and its BOM
table equals `bom.csv`'s ids and quantities; the sheets are byte-stable; a BOM too tall for its sheet goes on to
another; the balloons' ring keeps its order and spacing and its leaders do not cross (Hypothesis). The router's
sheets are in `tests/examples/test_router_assembly_drawing.py`."""
import csv
import io
import math
from pathlib import Path

import pytest
from hypothesis import example, given
from hypothesis import strategies as st

from aicad import Assembly, Box, Part, build, mm
from aicad.drawing import sheet as sheets
from aicad.drawing.model import Arc, Seg, Symbol, Text
from aicad.drawing.pdf import write_pdf
from aicad.drawing.png import write_png
from aicad.drawing.svg import write_svg
from aicad.errors import AicadError
from aicad.fab.bom import bom_csv, none_in_model
from aicad.drawing.kernel import drawing_assembly as da
from aicad.drawing.kernel.drawing_export import write_assembly
from aicad.kernel.fab_bom import bom_build
from aicad.project import build_file

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"


@pytest.fixture(scope="module")
def kit():
    return build_file("parts/kit.py", root=KIT)


def table_rows(sheet) -> list[tuple]:
    """The BOM table's rows on `sheet` as `(item, designation, qty, material, note)`, in table order (from the heading
    up), read from its texts."""
    _, fy0, fx1, _ = sheets.frame_box(sheet.size)
    x0, bottom = fx1 - sheets.TITLE_W, fy0 + sheets.TITLE_H
    edges = [x0]
    for _, w in da.COLUMNS:
        edges.append(edges[-1] + w)
    rows: dict = {}
    for t in sheet.frame:
        if isinstance(t, Text) and x0 <= t.at[0] <= fx1 and t.at[1] > bottom + da.HEAD_H and t.text != da.CONTINUED:
            i = int((t.at[1] - bottom - da.HEAD_H) // da.ROW_H)
            col = max(j for j, e in enumerate(edges[:-1]) if t.at[0] >= e)
            rows.setdefault(i, [""] * len(da.COLUMNS))[col] = t.text
    return [tuple(rows[i]) for i in sorted(rows)]


def balloon_ids(sheet) -> set:
    view = sheet.view("iso")
    circles = [p for p in view.prims if isinstance(p, Arc) and p.kind == "thin" and p.r == da.BALLOON / 2]
    texts = {t.text for t in view.prims if isinstance(t, Text)
             if any(math.dist(t.at, c.c) < da.BALLOON / 2 for c in circles)}
    return texts


def test_the_kit_sheet_balloons_every_visible_row(kit):
    bom = bom_build(kit, kit.profile)
    got, notes = da.assembly_drawing(kit, kit.profile, bom=bom)
    none = [r.designation.split(":")[0] for r in bom.rows if none_in_model(r)]
    assert none and len(got) == 1 and notes == [f"None in the model: {', '.join(none)}."]  # what no balloon shows, said
    assert any(isinstance(t, Text) and "None in the model: " in t.text for t in got[0].frame)
    sh = got[0]
    with_bodies = {da.row_for(bom, n.part.path).id for n, _ in da.view_bodies(kit.built)}
    assert with_bodies == {"P01", "P02", "P03", "B01", "C01"}  # the fasteners and the Loctite have no body
    assert balloon_ids(sh) == with_bodies
    dots = [p for p in sh.view("iso").prims if isinstance(p, Symbol) and p.name == "dot"]
    assert len(dots) == len(with_bodies)
    assert sh.view("iso").label == "Iso (approximate: polygonal HLR) (1:1)"
    texts = {t.text for t in sh.frame if isinstance(t, Text)}
    assert {"kit assembly", "kit-ASM", "1/1", sh.scale, sh.size} <= texts


def test_each_anchor_lies_on_its_own_part(kit):
    """An anchor's dot is inside its row's body as seen: the z-buffer at the dot shows that body."""
    bom = bom_build(kit, kit.profile)
    bodies = [(da.row_for(bom, n.part.path), b) for n, b in da.view_bodies(kit.built)]
    shapes = da._meshed(bodies)
    view = da.iso_view(shapes)
    groups, x0, y1, pixel = da.zbuffer(shapes, view.box, 1.0)
    points, hidden = da.anchors(bom.rows, bodies, groups, x0, y1, pixel, 4)
    assert hidden == [] and set(points) == {"P01", "P02", "P03", "B01", "C01"}
    for rid, (x, y) in points.items():
        i = groups[int((y1 - y) / pixel), int((x - x0) / pixel)]
        assert bodies[i][0].id == rid


def test_the_bom_table_equals_bom_csv(kit):
    bom = bom_build(kit, kit.profile)
    (sh,), _ = da.assembly_drawing(kit, kit.profile, bom=bom)
    want = list(csv.DictReader(io.StringIO(bom_csv([r for r in bom.rows if not none_in_model(r)]))))
    got = table_rows(sh)
    assert [r[0] for r in got] == [r["id"] for r in want]
    assert [r[2] for r in got] == [r["qty"] + ("" if r["unit"] == "each" else f" {r['unit']}") for r in want]
    assert ("B02", "Loctite 243", "10 ml", "", "the bracket's screws") in got
    assert ("F01", "ISO 4762 M3x12", "1", "ISO 4762", "") in got
    assert got[0] == ("P01", "plate", "1", "6061", "")


def test_determinism(kit, tmp_path):
    runs = []
    for _ in range(2):
        got, _ = da.assembly_drawing(kit, kit.profile)
        runs.append((got, write_svg(got[0]), write_pdf(got), write_png(got[0])))
    assert runs[0] == runs[1]


class Block(Part):
    process = "cnc"
    material = "aluminium_6061"
    n = 0

    def build(self):
        self.body = Box((20 + self.n) * mm, 20 * mm, 10 * mm)


class Many(Assembly):
    def build(self):
        for i in range(40):
            setattr(self, f"b{i}", type(f"Block{i}", (Block,), {"n": i})().at((i % 8) * 60 * mm,
                                                                             (i // 8) * 30 * mm, 0 * mm))


@pytest.fixture(scope="module")
def many():
    return build(Many(), checks=False)


def test_a_tall_bom_continues_on_another_sheet(many):
    bom = bom_build(many, many.profile)
    got, notes = da.assembly_drawing(many, many.profile, sheet="A4", bom=bom)
    assert [(s.size, s.number, s.of) for s in got] == [("A4", 1, 2), ("A4", 2, 2)]
    assert [v.key for v in got[0].views] == ["iso"] and got[1].views == ()
    ids = [r[0] for s in got for r in table_rows(s)]
    # every row once, in the BOM's order, but a zero "none in the model" one (bom.md's line under its table)
    assert ids == [r.id for r in bom.rows if not none_in_model(r)]
    assert len(table_rows(got[0])) == da.capacity("A4")
    texts = [{t.text for t in s.frame if isinstance(t, Text)} for s in got]
    assert da.CONTINUED in texts[1] and da.CONTINUED not in texts[0]
    assert "1/2" in texts[0] and "2/2" in texts[1]
    assert write_pdf(got).count(b"/Type /Page /Parent") == 2  # a page a sheet
    # the balloons stay on the sheet, clear of each other, the table and the frame
    centres = [p.c for p in got[0].view("iso").prims if isinstance(p, Arc) and p.r == da.BALLOON / 2]
    assert len(centres) == 40 and [n for n in notes if not n.startswith("None in the model: ")] == []
    region = da.regions("A4", da.capacity("A4"))[0]
    for c in centres:
        assert region[0] <= c[0] - da.BALLOON / 2 and c[0] + da.BALLOON / 2 <= region[2]
        assert region[1] <= c[1] - da.BALLOON / 2 and c[1] + da.BALLOON / 2 <= region[3]
    assert min(math.dist(a, b) for i, a in enumerate(centres) for b in centres[i + 1:]) >= da.BALLOON


def test_an_assembly_path_and_refusals(kit):
    with pytest.raises(AicadError) as e:
        da.assembly_drawing(kit, kit.profile, path="kit.nothing")
    assert e.value.code == "bad-drawing-args"
    with pytest.raises(AicadError) as e:
        da.assembly_drawing(kit, kit.profile, sheet="A9")
    assert e.value.code == "bad-drawing-args"
    with pytest.raises(AicadError) as e:
        da.assembly_drawing(kit, kit.profile, sheet="A4", scale="2:1")
    assert "does not fit A4 at 2:1" in str(e.value)
    got, notes = da.assembly_drawing(kit, kit.profile, path="cap")
    assert [r[0] for r in table_rows(got[0])] == ["P03"] and balloon_ids(got[0]) == {"P03"}
    assert "fasteners and cables are in the root's" in notes[0]
    texts = {t.text for t in got[0].frame if isinstance(t, Text)}
    assert {"cap assembly", "kit-ASM-cap"} <= texts


def test_cells():
    from aicad.fab.bom import Row

    r = Row("C09", "stock", "CF10 cable", 2.242, "m", "none", "", "", "", "", "", "metres")
    assert da.cells(r) == ("C09", "CF10 cable", "2.242 m", "", "metres")
    assert da._standard("ISO 10642 M5x20") == "ISO 10642" and da._standard("M6 stud") == ""


# --- the balloons' ring (Hypothesis) -------------------------------------------------------------------------------

points = st.lists(st.tuples(st.floats(-50, 50), st.floats(-40, 40)), min_size=1, max_size=30)


@given(points)
def test_balloons_keep_their_pitch_and_their_leaders_do_not_cross(pts):
    box = (-50.0, -40.0, 50.0, 40.0)
    room = (-150.0, -150.0, 150.0, 150.0)
    anchors = {f"P{i + 1:02d}": p for i, p in enumerate(pts)}
    prims, centres = da.balloons(anchors, box, room)
    cs = list(centres.values())
    for i, a in enumerate(cs):
        assert room[0] - 1e-6 <= a[0] <= room[2] + 1e-6 and room[1] - 1e-6 <= a[1] <= room[3] + 1e-6
        for b in cs[i + 1:]:
            assert math.dist(a, b) >= da.BALLOON - 1e-6
    leaders = [(anchors[k], centres[k]) for k in sorted(anchors)]
    for i, (a, b) in enumerate(leaders):
        for c, d in leaders[i + 1:]:
            assert not da._cross(a, b, c, d)
    assert sum(isinstance(p, Symbol) for p in prims) == len(pts)
    assert sum(isinstance(p, Seg) for p in prims) == len(pts)


@example([3.0, 78.0, 53.0, 27.0, 22.0, 28.0], 16.0)  # the last lands on the first unless the loop's join is held too
@example([74.0, 25.0, 48.0, 45.0, 48.0, 99.0], 16.5)
@example([5.0, 5.0, 5.0, 5.0], 40.0)  # no room for the pitch: evenly round the loop
@given(st.lists(st.floats(0, 99.99), min_size=1, max_size=10), st.floats(1, 40))
def test_spread_keeps_the_cyclic_order_and_the_pitch(ts, pitch):
    got = da._spread(ts, 100.0, pitch)
    n = len(ts)
    assert all(0 <= t < 100.0 for t in got)
    if n > 1:
        srt = sorted(got)
        gaps = [(srt[(j + 1) % n] - srt[j]) % 100.0 for j in range(n)]
        assert min(gaps) >= min(pitch, 100.0 / n) - 1e-6
        assert sum(gaps) == pytest.approx(100.0)  # once round


class Block2(Part):
    def build(self):
        self.body = Box(20 * mm, 20 * mm, 10 * mm)


class Head(Assembly):
    def build(self):
        self.blk = Block2()


class Side(Assembly):
    def build(self):
        self.head = Head()


class Rig(Assembly):
    def build(self):
        self.left = Side()
        self.right = Side().at(40 * mm, 0 * mm, 0 * mm)


def test_two_nodes_of_one_name_are_two_drawings(tmp_path):
    r = build(Rig(), checks=False)
    got = [write_assembly(r, r.profile, tmp_path, path=p, formats=["svg"]) for p in ("left.head", "right.head")]
    assert [g["number"] for g in got] == ["rig-ASM-left.head", "rig-ASM-right.head"]
    assert sorted(f.name for f in tmp_path.iterdir()) == ["assembly_left.head.svg", "assembly_right.head.svg"]
    for g, path in zip(got, sorted(tmp_path.iterdir())):
        assert g["number"] in path.read_text(encoding="utf-8")  # the title block's number is the record's


@given(st.integers(0, 3), st.floats(0, 1))
def test_the_ring_is_continuous(seed, f):
    ring = da.Ring((0.0, 0.0, 40.0 + 10 * seed, 20.0), 5.0)
    assert ring.length == pytest.approx(2 * (40 + 10 * seed + 20) + 2 * math.pi * 5)
    t = f * ring.length
    a, b = ring.at(t), ring.at(t + 0.01)
    assert math.dist(a, b) <= 0.0100001
    x, y = a
    dx = max(0.0 - x, 0.0, x - (40.0 + 10 * seed))
    dy = max(0.0 - y, 0.0, y - 20.0)
    assert math.hypot(dx, dy) == pytest.approx(5.0)


def test_the_assembly_drawing_runs_the_checks_unless_told_not_to():
    """Final review: the BOM's cable rows need `cables_ok`'s records, so the
    assembly sheet's row ids are the fab pack's (which runs the checks)."""
    from aicad.actions import runs_checks

    assert runs_checks("drawing", {"assembly": True}) and runs_checks("drawing", {"assembly": "router.gantry"})
    assert not runs_checks("drawing", {"assembly": True, "checks": False})
    assert not runs_checks("drawing", {}) and not runs_checks("drawing", {"assembly": False})
