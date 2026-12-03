"""M9 Task 4 (spec §2, §4), the pure parts: ISO 5455 scales, the sheet and scale choice, first- and third-angle
positions with the views aligned, the free space for the iso, the marks, the frame and the title block."""
import pytest

from aicad.drawing import sheet
from aicad.drawing.model import Seg, Symbol, Text, View2D
from aicad.drawing.sheet import CutMark, DetailMark, Item
from aicad.errors import AicadError


def box_view(name, w, h):
    return View2D.of(name, [Seg((0.0, 0.0), (w, 0.0)), Seg((w, 0.0), (w, h)), Seg((w, h), (0.0, h)),
                            Seg((0.0, h), (0.0, 0.0))])


def block(projection="first", x=120.0, y=80.0, z=16.0):
    """A block's front (x by z), top (x by y), right (y by z) and an iso, in their slots."""
    s = sheet.slots(projection)
    return [Item("front", box_view("front", x, z), s["front"]), Item("top", box_view("top", x, y), s["top"]),
            Item("right", box_view("right", y, z), s["right"]), Item("iso", box_view("iso", 90.0, 70.0), None,
                                                                      label="Iso")]


def test_parse_scale():
    assert sheet.parse_scale("1:2") == (1, 2) and sheet.parse_scale(5) == (5, 1) and sheet.parse_scale(0.2) == (1, 5)
    with pytest.raises(AicadError) as e:
        sheet.parse_scale("1:3")
    assert e.value.code == "bad-drawing-args" and "1:5" in str(e.value)


def test_choose_cases():
    def linear(w, h):
        return lambda s: (w * s, h * s)

    assert sheet.choose(linear(100, 60)) == ("A4", False, (1, 1))  # full size first: no enlargement at 50mm and over
    assert sheet.choose(linear(100, 60), largest=100) == ("A4", False, (1, 1))
    assert sheet.choose(linear(30, 20), largest=30) == ("A4", False, (5, 1))  # a small part: 5:1 on A4
    assert sheet.choose(linear(60, 40), largest=40) == ("A4", False, (2, 1))  # 5:1 does not fit A4: 2:1
    assert sheet.choose(linear(30, 20), largest=50) == ("A4", False, (1, 1))  # 50mm is not under 50
    assert sheet.choose(linear(300, 100)) == ("A3", False, (1, 1))  # 1:1 on A3 before 1:2 on A4
    assert sheet.choose(linear(600, 300)) == ("A3", False, (1, 2))  # A4 holds only 1:5: 1:2 on A3
    assert sheet.choose(linear(1000, 500)) == ("A4", False, (1, 5))  # A2 would hold 1:2, but 1:5 on A4 comes first
    assert sheet.choose(linear(1500, 800)) == ("A3", False, (1, 5))  # A4 holds only 1:10
    assert sheet.choose(linear(5000, 3000)) == ("A2", False, (1, 10))
    assert sheet.choose(linear(100, 300)) == ("A4", True, (1, 2))  # tall: A4 portrait (170 x 231)
    assert sheet.choose(linear(100, 60), sheet="A3") == ("A3", False, (1, 1))
    assert sheet.choose(linear(100, 60), sheet="A2") == ("A2", False, (1, 1))  # sheet= keeps the steps on it
    assert sheet.choose(linear(30, 20), sheet="A3", largest=30) == ("A3", False, (5, 1))
    assert sheet.choose(linear(5000, 3000), sheet="A4") == ("A4", False, (1, 50))  # its fallback: what fits it
    assert sheet.choose(linear(100, 60), scale="1:1") == ("A4", False, (1, 1))
    assert sheet.choose(linear(300, 100), scale="1:1") == ("A3", False, (1, 1))  # the first sheet that holds it
    with pytest.raises(AicadError) as e:
        sheet.choose(linear(300, 100), sheet="A4", scale="1:1")
    assert "A3 holds it" in str(e.value) and "A4 holds 1:2" in str(e.value)
    with pytest.raises(AicadError):
        sheet.choose(linear(100, 60), sheet="A5")
    assert sheet.choose(linear(100, 60), sheet="A0") == ("A0", False, (1, 1))  # #67: named, A1 and A0 are taken
    assert sheet.choose(linear(30000, 20000)) == ("A1", False, (1, 50))  # and only so else, past what A2 holds


@pytest.mark.parametrize("projection", ["first", "third"])
def test_projection_positions_and_alignment(projection):
    items = block(projection)
    origins, box = sheet.layout(items, projection, 1.0)
    f, t, r = origins["front"], origins["top"], origins["right"]
    assert t[0] == f[0] and r[1] == f[1]  # aligned: top under or over front, right beside it
    if projection == "first":
        assert t[1] + 80 + sheet.GAP <= f[1] + 1e-9 and r[0] + 80 + sheet.GAP <= f[0] + 1e-9
    else:
        assert t[1] >= f[1] + 16 + sheet.GAP - 1e-9 and r[0] >= f[0] + 120 + sheet.GAP - 1e-9
    # the iso is in the upper-right free space: right of front and top, level with the layout's top, and clear of
    # the right view (beside it in first angle, over it in third)
    iso = origins["iso"]
    assert iso[0] >= f[0] + 120 + sheet.GAP - 1e-9
    if projection == "first":
        assert iso[0] >= r[0] + 80 + sheet.GAP - 1e-9
    else:
        assert iso[0] == r[0] and iso[1] >= r[1] + 16 + sheet.GAP - 1e-9
    assert abs(iso[1] + 70 + sheet.LABEL_GAP + sheet.TEXT - box[3]) < 1e-9


def test_views_never_overlap_and_bands_space_them():
    items = block()
    plain = sheet.layout(items, "first", 1.0)[0]
    banded = sheet.layout([Item(i.key, i.view, i.slot, band=12.0, label=i.label) for i in items], "first", 1.0)[0]
    gap = lambda o: o["front"][1] - (o["top"][1] + 80)
    assert abs(gap(banded) - gap(plain) - 24.0) < 1e-9


def test_marks_on_the_parent():
    v = box_view("front", 100.0, 20.0)
    cut = CutMark("A", (40.0, 0.0), (0.0, 1.0), (-1.0, 0.0))
    p = sheet.place(Item("front", v, (0, 0), marks=(cut, DetailMark("B", (10.0, 10.0), 5.0))), (100.0, 100.0), 0.5)
    (line,) = [q for q in p.prims if getattr(q, "kind", None) == "cut"]
    assert line.a == (120.0, 100.0 - sheet.CUT_PAST) and line.b == (120.0, 110.0 + sheet.CUT_PAST)
    assert sorted(q.text for q in p.prims if isinstance(q, Text)) == ["A", "A", "B"]
    arrows = [q for q in p.prims if isinstance(q, Seg) and q.kind == "thin" and q.a[1] == q.b[1]]
    assert len(arrows) == 2 and all(q.b[0] - q.a[0] == pytest.approx(sheet.ARROW) for q in arrows)


def test_title_block_and_frame():
    fields = {"title": "plate", "number": "kit-P01", "part": "kit.plate", "material": "6061", "process": "cnc",
              "mass": "414 g", "tolerance": "ISO 2768-m", "revision": "abc1234", "version": "aicad 0.0.1"}
    items = block()
    sh = sheet.compose(items, fields, projection="third")
    texts = {q.text for q in sh.frame if isinstance(q, Text)}
    assert {"plate", "kit-P01", "kit.plate", "6061", "cnc", "414 g", "ISO 2768-m", "abc1234", "aicad 0.0.1",
            "mm", "1/1", sh.scale, sh.size} <= texts
    assert (sh.size, sh.scale) == ("A3", "1:1")  # 1:1 on A3 before 1:2 on A4 (spec §4)
    assert [q.name for q in sh.frame if isinstance(q, Symbol)] == ["third-angle"]
    x0, y0, x1, y1 = sheet.drawing_area(sh.size)
    for v in sh.views:
        assert x0 - 1e-6 <= v.box[0] and v.box[2] <= x1 + 1e-6 and y0 - 1e-6 <= v.box[1] and v.box[3] <= y1 + 1e-6
    assert sheet.fit_text("a" * 200, 3.5, 50.0).endswith("…")


def test_a_wide_label_widens_the_layout():
    narrow = box_view("A", 10.0, 10.0)
    plain = sheet.layout([Item("A", narrow, None, label="A")], "first", 1.0)[1]
    long = "A–A (approximate: polygonal HLR)"
    wide = sheet.layout([Item("A", narrow, None, label=long)], "first", 1.0)[1]
    from aicad.drawing import text

    assert plain[2] - plain[0] == pytest.approx(10.0)
    origins, _ = sheet.layout([Item("A", narrow, None, label=long)], "first", 1.0)
    assert wide[2] - wide[0] == pytest.approx(text.width(long, sheet.TEXT)) and origins["A"][0] > 0


def test_a_slot_not_joined_to_front_goes_free():
    s = sheet.slots("first")
    assert sheet.in_projection({"front": s["front"], "back": s["back"]}) == {"front"}
    assert sheet.in_projection({"front": s["front"], "left": s["left"], "back": s["back"]}) == {"front", "left", "back"}
    assert sheet.in_projection({"top": s["top"], "back": s["back"]}) == {"top", "back"}  # no front: all kept
    items = [Item("front", box_view("front", 120.0, 16.0), s["front"]),
             Item("back", box_view("back", 120.0, 16.0), s["back"], label="Back")]
    origins, _ = sheet.layout(items, "first", 1.0)
    # free, not in the left view's place level with front: the free space puts it above or below, not beside
    assert origins["back"][1] != origins["front"][1] or origins["back"][0] < origins["front"][0]
