"""M9 Task 3 (spec §3) in the kernel: a section's half-space cut, its hatched cut faces (outer and inner loops), its
cut mark and slot, the alternating hatch angle, a detail, and the `bad-drawing-args` refusals."""
import math
from pathlib import Path

import pytest

from aicad import M5, Box, Holes, Part, build, hole, mm, xyz
from aicad.drawing import hatch
from aicad.drawing.decl import Detail, Section
from aicad.drawing.model import Arc, Hatch, Seg
from aicad.errors import AicadError
from aicad.drawing.kernel.drawing import part_drawing
from aicad.drawing.kernel.drawing_section import section, section_axes
from aicad.drawing.kernel.drawing_views import shop_body
from aicad.kernel.shop_frame import shop_frame
from aicad.project import build_file

KIT = Path(__file__).parents[1] / "fixtures" / "f1_kit"


class TwoHoles(Part):
    """120 x 80 x 10 (shop frame: the same, origin at a corner), two through holes of 10 at shop (30, 40), (90, 40)
    and a tapped M5 at (60, 20)."""

    process = "cnc"
    material = "aluminium_6061"

    def build(self):
        self.body = Box(120 * mm, 80 * mm, 10 * mm)
        self.holes = Holes(10 * mm, at=[xyz(x=-30 * mm, y=0 * mm), xyz(x=30 * mm, y=0 * mm)]).through(self.body.top)
        self.tap = Holes(hole.tapped(M5), 8 * mm, at=[xyz(x=0 * mm, y=-20 * mm)]).through(self.body.top)


@pytest.fixture(scope="module")
def plate():
    r = build(TwoHoles(), checks=False)
    node = r.built
    return r, shop_body(node, r.profile, shop_frame(node, r.profile))


def _hatches(view):
    return [p for p in view.prims if isinstance(p, Hatch)]


def test_a_section_across_the_holes_has_two_inner_loops(plate):
    _, shape = plate
    sv = section(shape, Section("A", "z", 5 * mm, "front"))
    assert sv.view.label == "A–A" and sv.seen == "above"
    (h,) = _hatches(sv.view)
    outer, *holes = h.loops
    assert len(holes) == 3 and h.angle == 45.0 and h.pitch == 3.0
    xs, ys = [q[0] for q in outer], [q[1] for q in outer]
    assert (min(xs), max(xs), min(ys), max(ys)) == pytest.approx((0, 120, 0, 80), abs=1e-6)
    lines = hatch.lines(h)
    assert lines
    for s in lines:
        mid = ((s.a[0] + s.b[0]) / 2, (s.a[1] + s.b[1]) / 2)
        assert hatch.inside(mid, (outer,)) and not any(hatch.inside(mid, (q,)) for q in holes)
    # no hidden lines in a section; the far side's holes are drawn
    assert not sv.view.of_kind("hidden")
    assert sum(isinstance(p, Arc) and p.kind == "visible" and abs(p.r - 5) < 1e-6 for p in sv.view.prims) == 2


def test_a_section_along_the_holes_cuts_them_open(plate):
    _, shape = plate
    sv = section(shape, Section("B", "y", 40 * mm, "top"))
    # the plane runs through both holes: the cut face is three pieces with no inner loops
    hs = _hatches(sv.view)
    assert len(hs) == 3 and all(len(h.loops) == 1 for h in hs)
    # seen from below the top view (looking +Y), first angle puts it above; the trace is y = 40 across top
    assert sv.seen == "below" and sv.up == (0.0, 0.0, 1.0)  # as the front view: +X right, +Z up
    assert sv.mark.point == (0.0, 40.0) and sv.mark.along in ((-1.0, 0.0), (1.0, 0.0)) and sv.mark.look == (0.0, 1.0)
    # only the far side is kept: y from 40 to 80 is in the view as depth, and its outline is the x-z rectangle
    xs = [c for p in sv.view.prims if isinstance(p, Seg) for c in (p.a[0], p.b[0])]
    assert min(xs) == pytest.approx(0) and max(xs) == pytest.approx(120)


def test_section_axes_turn_with_the_parent():
    d, up, seen, _, look, _ = section_axes("x", "front")
    assert d == (-1.0, 0.0, 0.0) and up == (0.0, 0.0, 1.0) and seen == "right" and look == (-1.0, 0.0)
    d, up, seen, *_ = section_axes("x", "top")
    assert seen == "right" and up == (0.0, 1.0, 0.0)  # beside top, turned with it
    with pytest.raises(AicadError) as e:
        section_axes("x", "right")
    assert e.value.code == "bad-drawing-args" and "face on" in str(e.value)


def test_the_drawing_places_sections_and_alternates_the_hatch():
    r = build(TwoHoles(), checks=False)
    sh, notes = part_drawing(r, r.built.part.path, r.profile,
                             sections=[Section("A", "x", -30, "top"), Section("B", "x", 30, "top")],  # own axes
                             details=[Detail("C", (60, 20), 8, 5, "top")])
    a, b = sh.view("A"), sh.view("B")
    assert [h.angle for h in a.prims if isinstance(h, Hatch)] == [45.0, 45.0]  # the hole at x = 30 splits it
    assert {h.angle for h in b.prims if isinstance(h, Hatch)} == {135.0}
    assert {h.pitch for v in sh.views for h in v.prims if isinstance(h, Hatch)} == {3.0}  # sheet mm at any scale
    top = sh.view("top")
    # A sits in projection beside top (seen from its right: on its left in first angle), level with it; B cannot
    assert a.box[2] < top.box[0] and a.origin[1] == top.origin[1]
    assert any("B-B is out of projection" in n for n in notes)
    # the cut lines and the detail's circle are on top, with their letters
    assert len([p for p in top.prims if getattr(p, "kind", None) == "cut"]) == 2
    # the marks' letters (M9b's automatic dimensions, on the dims layer, are not marks)
    assert sorted(p.text for p in top.prims if hasattr(p, "text") and p.layer != "dims") == ["A", "A", "B", "B", "C"]
    c = sh.view("C")
    assert c.label == "C (5:1)" and c.scale == 5.0
    assert sh.view("A").label == "A–A"


@pytest.fixture(scope="module")
def kit():
    return build_file("parts/kit.py", root=KIT)


@pytest.mark.parametrize("kw, words", [
    ({"sections": [Section("A", "x", 500, "front")]},
     "misses the body, which spans part x -60 to 60mm (shop x 0 to 120mm)"),
    ({"sections": [Section("A", "x", 30, "right")]}, "face on"),
    ({"sections": [Section("A", "x", 30, "bottom")]}, "not drawn"),
    ({"sections": [Section("A", "x", 30, "front")], "details": [Detail("A", (30, 40), 5, 2, "top")]}, "used twice"),
    ({"details": [Detail("B", (500, 40), 5, 2, "top")]}, "outside view top"),
    ({"details": [Detail("B", (30, 40), 5, 3, "top")]}, "ISO 5455"),
    ({"views": ["front", "side"]}, "no view side"),
    ({"scale": "1:1", "sheet": "A4", "views": ["front", "top", "right", "left", "back"]}, "does not fit A4"),
])
def test_refusals(kit, kw, words):
    with pytest.raises(AicadError) as e:
        part_drawing(kit, "kit.plate", kit.profile, **kw)
    assert e.value.code == "bad-drawing-args" and words in str(e.value), str(e.value)


def test_detail_clipping_in_the_drawing(kit):
    sh, _ = part_drawing(kit, "kit.plate", kit.profile, details=[Detail("B", (30, 40), 10, 5, "top")])
    b = sh.view("B")
    for p in b.prims:
        if isinstance(p, Seg):
            for q in (p.a, p.b):
                assert math.dist(q, b.origin) <= 10 * 5 + 1e-6


def test_a_section_draws_only_the_holes_it_cuts(plate):
    from aicad.drawing.kernel.drawing_section import section_annotations
    from aicad.drawing.kernel.drawing_views import hole_sites, view_axes

    r, _ = plate
    node = r.built
    sites = hole_sites(node, shop_frame(node, r.profile), r.profile)
    sec = Section("A", "y", 20 * mm, "top")  # through the tapped hole only
    d = (0.0, 1.0, 0.0)
    got = section_annotations(sites, view_axes(d, (0.0, 0.0, 1.0)), sec.plane, 20.0, d)
    centre = [p for p in got if p.kind == "centre"]
    assert len(centre) == 1 and centre[0].a[0] == pytest.approx(60) and centre[0].b[0] == pytest.approx(60)
    assert {p.kind for p in got} == {"centre", "thread", "visible"}  # thin major lines, a wide end line


def _annotations(plate, plane, at, look):
    from aicad.drawing.kernel.drawing_section import LOOK, section_annotations
    from aicad.drawing.kernel.drawing_views import hole_sites, view_axes

    r, _ = plate
    node = r.built
    sites = hole_sites(node, shop_frame(node, r.profile), r.profile)
    d = LOOK[plane]
    return section_annotations(sites, view_axes(d, look), plane, at, d)


def test_a_section_across_holes_draws_their_crosses_and_open_threads(plate):
    got = _annotations(plate, "z", 5.0, (0.0, 1.0, 0.0))  # mid-plate: all three holes cut across
    assert sum(p.kind == "centre" for p in got) == 6
    (thread,) = [p for p in got if isinstance(p, Arc)]
    assert thread.kind == "thread" and thread.r == pytest.approx(2.5) and thread.c == pytest.approx((60, 20))
    # past the tap's 8mm depth (from the top, z = 10) only the through holes are cut
    got = _annotations(plate, "z", 1.0, (0.0, 1.0, 0.0))
    assert sum(p.kind == "centre" for p in got) == 4 and not [p for p in got if isinstance(p, Arc)]


def test_a_section_off_a_holes_axis_draws_the_thread_at_the_chord(plate):
    got = _annotations(plate, "y", 21.5, (0.0, 0.0, 1.0))  # 1.5mm off the M5 tap's axis
    assert not [p for p in got if p.kind == "centre"]
    half = math.sqrt(2.5 ** 2 - 1.5 ** 2)
    thin = [p for p in got if p.kind == "thread"]
    assert len(thin) == 2 and sorted(p.a[0] for p in thin) == pytest.approx([60 - half, 60 + half])
    assert _annotations(plate, "y", 23.0, (0.0, 0.0, 1.0)) == []  # past the major diameter: nothing
