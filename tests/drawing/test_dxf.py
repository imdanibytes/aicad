"""M9 Task 13 (spec §13): the DXF writer. The f1_kit plate's drawing reads back in ezdxf with no audit errors, its
entities' extents are the views' boxes at 1:1, the top view's (0, 0) is the shop origin, the holes' circles keep
their radii exactly, and the bytes are the same twice; a synthetic sheet covers the entities, the text codes, the
layers and the frame."""
from pathlib import Path

import ezdxf
import pytest
from ezdxf import bbox

from aicad.drawing.dxf import dxf_text, num, placements, write_dxf
from aicad.drawing.model import (
    Arc,
    Hatch,
    PlacedView,
    Poly,
    Seg,
    Sheet,
    Symbol,
    Text,
    View2D,
)
from aicad.drawing.kernel.drawing import part_drawing
from aicad.project import build_file

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"
LINES = "LINE ARC CIRCLE POLYLINE"


@pytest.fixture(scope="module")
def plate():
    kit = build_file("parts/kit.py", root=KIT)
    sh, _ = part_drawing(kit, "kit.plate", kit.profile)
    return sh


def _read(tmp_path, text, name="a.dxf"):
    p = tmp_path / name
    p.write_text(text, encoding="ascii")
    doc = ezdxf.readfile(p)
    audit = doc.audit()
    assert not audit.has_errors, [e.message for e in audit.errors]
    return doc


def _box(entities):
    e = bbox.extents(entities)
    return (e.extmin.x, e.extmin.y, e.extmax.x, e.extmax.y)


def _close(a, b, tol=1e-6):
    assert all(abs(x - y) <= tol for x, y in zip(a, b, strict=True)), (a, b)


def test_the_kit_plate_reads_back_with_its_layers(plate, tmp_path):
    text = write_dxf(plate)
    doc = _read(tmp_path, text)
    assert doc.dxfversion == "AC1009" or doc.header["$ACADVER"] in ("AC1009", doc.dxfversion)
    assert doc.header["$MEASUREMENT"] == 1 and doc.header["$INSUNITS"] == 4
    assert doc.layers.get("HIDDEN").dxf.linetype == "DASHED"
    assert doc.layers.get("CENTER").dxf.linetype == "CENTER"
    assert doc.layers.get("VISIBLE").dxf.linetype == "CONTINUOUS"
    msp = doc.modelspace()
    used = {e.dxf.layer for e in msp}
    assert {"VISIBLE", "HIDDEN", "CENTER", "THREAD", "TEXT"} <= used and "FRAME" not in used
    assert text.isascii() and text == write_dxf(plate)  # byte-stable


def test_the_extents_are_the_views_boxes_at_one_to_one(plate, tmp_path):
    place = {key: (origin, k, off) for key, origin, k, off in placements(plate)}
    union = None
    for v in plate.views:
        origin, k, off = place[v.key]
        want = tuple((v.box[i] - origin[i % 2]) / k + off[i % 2] for i in range(4))
        doc = _read(tmp_path, write_dxf(plate, views=[v.key]), f"{v.key}.dxf")
        got = _box(e for e in doc.modelspace().query(LINES) if e.dxf.layer != "TEXT")
        _close(got, want, 1e-5)
        union = want if union is None else (min(union[0], want[0]), min(union[1], want[1]),
                                            max(union[2], want[2]), max(union[3], want[3]))
    doc = _read(tmp_path, write_dxf(plate))
    _close(_box(e for e in doc.modelspace().query(LINES) if e.dxf.layer != "TEXT"), union, 1e-5)
    lo, hi = doc.header["$EXTMIN"], doc.header["$EXTMAX"]
    assert lo[0] <= union[0] + 1e-9 and lo[1] <= union[1] + 1e-9
    assert hi[0] >= union[2] - 1e-9 and hi[1] >= union[3] - 1e-9


def test_the_top_view_sits_on_the_shop_origin_and_the_holes_keep_their_radii(plate, tmp_path):
    assert [p[3] for p in placements(plate) if p[0] == "top"] == [(0.0, 0.0)]
    doc = _read(tmp_path, write_dxf(plate, views=["top"]))
    msp = doc.modelspace()
    _close(_box(msp.query("LINE ARC CIRCLE POLYLINE[layer=='VISIBLE']")), (0.0, 0.0, 120.0, 80.0), 1e-9)
    circles = sorted((round(e.dxf.center.x, 9), round(e.dxf.center.y, 9), e.dxf.radius)
                     for e in msp.query("CIRCLE[layer=='VISIBLE']"))
    assert circles == [(30.0, 40.0, 2.1), (60.0, 70.0, 1.25), (90.0, 40.0, 2.1)]  # M5 and M3 tap drills
    threads = sorted((round(e.dxf.center.x, 9), round(e.dxf.center.y, 9), e.dxf.radius)
                     for e in msp.query("ARC[layer=='THREAD']"))
    assert threads == [(30.0, 40.0, 2.5), (60.0, 70.0, 1.5), (90.0, 40.0, 2.5)]  # the majors' 3/4 circles


def test_the_frame_is_off_by_default_and_on_its_own_layer(plate, tmp_path):
    assert "FRAME" not in {e.dxf.layer for e in _read(tmp_path, write_dxf(plate)).modelspace()}
    doc = _read(tmp_path, write_dxf(plate, frame=True), "f.dxf")
    texts = {e.dxf.text for e in doc.modelspace().query("TEXT[layer=='FRAME']")}
    assert {"plate", "kit-P01", "1:1", "6061"} <= texts  # A4 at 1:1: placed marks and a 1:2 iso (Task 9) fit it


def _sheet(scale="1:5", k=0.2):
    o = (100.0, 50.0)

    def at(x, y):
        return (o[0] + x * k, o[1] + y * k)
    prims = (Seg(at(0, 0), at(100, 0)), Arc(at(20, 20), 1.6 * k, 0.0, 360.0), Arc(at(50, 20), 4.0 * k, 0.0, 90.0,
             "thread"), Poly((at(0, 0), at(10, 0), at(10, 10), at(0, 0)), "hidden"), Seg(at(5, 5), at(95, 5), "centre"),
             Hatch(((at(60, 0), at(90, 0), at(90, 30), at(60, 30)),), 45.0, 3.0),
             Symbol("diameter", at(0, 40), 3.5), Text(at(50, 50), "⌀3.2 ±0.1 50% 30°", 3.5, "middle", 90.0),
             Text(at(0, 60), "⌴ M5", 2.5, "end", 0.0, "dims"))
    side = (Seg((10.0, 50.0), (10.0 + 40 * k, 50.0)),)
    views = (PlacedView("top", "", o, k, prims, None), PlacedView("front", "", (100.0, 80.0), k, side, None),
             PlacedView("left", "", (10.0, 50.0), k, side, None))
    return Sheet("A4", 297.0, 210.0, scale, views, (Seg((20.0, 10.0), (287.0, 10.0), "thin"),))


def test_the_entities_of_a_synthetic_sheet(tmp_path):
    sh = _sheet()
    doc = _read(tmp_path, write_dxf(sh, frame=True))
    msp = doc.modelspace()
    assert {(round(e.dxf.center.x, 9), round(e.dxf.center.y, 9), e.dxf.radius) for e in msp.query("CIRCLE[layer=='VISIBLE']")} \
        == {(20.0, 20.0, 1.6)}
    arc = msp.query("ARC[layer=='THREAD']").first
    assert (arc.dxf.radius, arc.dxf.start_angle, arc.dxf.end_angle) == (4.0, 0.0, 90.0)
    poly = msp.query("POLYLINE[layer=='HIDDEN']").first
    assert poly.is_closed and [tuple(v.dxf.location)[:2] for v in poly.vertices] == [(0, 0), (10, 0), (10, 10)]
    assert any(e.dxf.layer == "CENTER" for e in msp.query("LINE"))
    hatch = msp.query("LINE[layer=='HATCH']")
    assert len(hatch) == 3 and all(  # pitch 3 sheet mm is 15mm at 1:5: three lines in 30 x 30
                                  60 - 1e-9 <= min(e.dxf.start.x, e.dxf.end.x) and
                                  max(e.dxf.start.x, e.dxf.end.x) <= 90 + 1e-9 for e in hatch)
    texts = {e.dxf.text: e for e in msp.query("TEXT")}
    t = texts["%%c3.2 %%p0.1 50% 30%%d"]
    assert t.plain_text() == "Ø3.2 ±0.1 50% 30°"
    assert (t.dxf.halign, t.dxf.rotation, t.dxf.height) == (1, 90.0, 17.5) and tuple(t.dxf.align_point)[:2] == (50, 50)
    d = texts["\\U+2334 M5"]
    assert d.dxf.layer == "DIMS" and d.dxf.halign == 2  # AutoCAD reads \\U+; ezdxf leaves it
    assert msp.query("LINE POLYLINE CIRCLE[layer=='TEXT']")  # the diameter symbol as its paths
    # the views laid out as on the sheet, unscaled, whole mm apart: front 30 sheet mm above top is 150mm above
    assert {p[0]: p[3] for p in placements(sh)} == {"top": (0.0, 0.0), "front": (0.0, 150.0), "left": (-450.0, 0.0)}
    assert msp.query("LINE[layer=='FRAME']")


def test_view2ds_go_in_as_they_are():
    top = View2D.of("top", [Seg((0, 0), (120, 0)), Arc((30, 40), 2.1, 0, 360)])
    front = View2D.of("front", [Seg((-5, 0), (115, 0))])
    place = placements({"front": front, "top": top})
    assert place == [("front", (0.0, 0.0), 1.0, (145.0, 0.0)), ("top", (0.0, 0.0), 1.0, (0.0, 0.0))]
    text = write_dxf([front, top])
    assert "\n 40\n2.1\n" in text and text == write_dxf({"top": top, "front": front})


def test_num_and_text_codes():
    assert [num(x) for x in (-0.0, -1e-9, 1.5, 2.0, 1.6000000000000003, -3.25)] == ["0", "0", "1.5", "2", "1.6",
                                                                                      "-3.25"]
    assert dxf_text("a\nb%é") == "a b%\\U+00E9"
