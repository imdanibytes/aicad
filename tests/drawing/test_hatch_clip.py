"""M9 Task 3 (spec §3, ISO 128-50), the pure parts: the even-odd hatcher (`drawing.hatch`) and the detail clip
(`drawing.clip`): lines exact, arcs by angle, polylines in runs, hatches loop by loop."""
import math

from aicad.drawing import clip, hatch
from aicad.drawing.model import Arc, Hatch, Poly, Seg, Text, View2D


def _circle(c, r, n=64):
    return tuple((c[0] + r * math.cos(2 * math.pi * k / n), c[1] + r * math.sin(2 * math.pi * k / n))
                 for k in range(n + 1))


SQUARE = ((0.0, 0.0), (30.0, 0.0), (30.0, 30.0), (0.0, 30.0), (0.0, 0.0))


def test_a_square_at_45_degrees():
    lines = hatch.lines(Hatch((SQUARE,), 45.0, 3.0))
    assert lines and all(s.kind == "thin" for s in lines)
    # the lines are 3mm apart along the normal (-sin45, cos45), at whole multiples of the pitch
    n = (-math.sqrt(0.5), math.sqrt(0.5))
    offsets = sorted({round(s.a[0] * n[0] + s.a[1] * n[1], 6) for s in lines})
    assert all(abs(o / 3.0 - round(o / 3.0)) < 1e-9 for o in offsets)
    assert len(offsets) == len(lines) == 15  # v in (-21.2, 21.2): k = -7..7


def test_no_line_runs_along_an_edge_parallel_to_it():
    # at 0 degrees, lines fall on y = 0 and y = 30, the square's own edges: neither is drawn
    lines = hatch.lines(Hatch((SQUARE,), 0.0, 3.0))
    assert sorted(round(s.a[1], 9) for s in lines) == [3.0 * k for k in range(1, 10)]
    # a notch whose floor lies on a line keeps that line's run across the solid
    notch = ((0.0, 0.0), (30.0, 0.0), (30.0, 30.0), (20.0, 30.0), (20.0, 15.0), (10.0, 15.0), (10.0, 30.0),
             (0.0, 30.0), (0.0, 0.0))
    at15 = [s for s in hatch.lines(Hatch((notch,), 0.0, 3.0)) if abs(s.a[1] - 15.0) < 1e-9]
    assert all(max(s.a[0], s.b[0]) <= 10 + 1e-9 or min(s.a[0], s.b[0]) >= 20 - 1e-9 for s in at15)


def test_a_hole_stays_clear_and_orientation_does_not_matter():
    hole = _circle((15.0, 15.0), 5.0)
    a = hatch.lines(Hatch((SQUARE, hole), 45.0, 1.0))
    b = hatch.lines(Hatch((SQUARE[::-1], hole[::-1]), 45.0, 1.0))
    def key(lines):
        return [tuple(round(c, 9) + 0.0 for c in (*s.a, *s.b)) for s in lines]

    assert key(a) == key(b)
    for s in a:
        mid = ((s.a[0] + s.b[0]) / 2, (s.a[1] + s.b[1]) / 2)
        assert math.dist(mid, (15.0, 15.0)) > 5.0 - 1e-6 or not hatch.inside(mid, (hole,))
    # a line through the hole's middle is split in two
    through = [s for s in a if abs(s.a[1] - s.a[0]) < 1e-9 or abs(s.b[1] - s.b[0]) < 1e-9]
    assert len(through) == 2


def test_clip_a_segment_exactly():
    got = clip.clip([Seg((-10.0, 0.0), (10.0, 0.0))], (0.0, 0.0), 5.0)
    assert got == [Seg((-5.0, 0.0), (5.0, 0.0))]
    assert clip.clip([Seg((-10.0, 6.0), (10.0, 6.0))], (0.0, 0.0), 5.0) == []


def test_clip_arcs_by_angle():
    # a circle of r 10 about (8, 0) clipped to r 5 about the origin: the window round 180deg
    (arc,) = clip.clip([Arc((8.0, 0.0), 10.0, 0.0, 360.0)], (0.0, 0.0), 5.0)
    assert all(math.hypot(*arc.point(a)) <= 5.0 + 1e-9 for a in (arc.a0, (arc.a0 + arc.a1) / 2, arc.a1))
    assert abs(math.hypot(*arc.point(arc.a0)) - 5.0) < 1e-9
    assert clip.clip([Arc((0.0, 0.0), 2.0, 10.0, 80.0)], (0.0, 0.0), 5.0) == [Arc((0.0, 0.0), 2.0, 10.0, 80.0)]
    assert clip.clip([Arc((0.0, 0.0), 6.0, 0.0, 360.0)], (0.0, 0.0), 5.0) == []
    # a partial arc keeps only its own sweep inside the window
    got = clip.clip([Arc((8.0, 0.0), 10.0, 0.0, 170.0)], (0.0, 0.0), 5.0)
    assert len(got) == 1 and got[0].a1 == 170.0


def test_clip_a_polyline_into_runs():
    p = Poly(((-10.0, 0.0), (0.0, 0.0), (0.0, 10.0), (3.0, 10.0), (3.0, -10.0)))
    got = clip.clip([p], (0.0, 0.0), 5.0)
    assert [g.points for g in got] == [((-5.0, 0.0), (0.0, 0.0), (0.0, 5.0)), ((3.0, 4.0), (3.0, -4.0))]


def test_detail_moves_and_labels():
    v = View2D.of("top", [Seg((0.0, 0.0), (100.0, 0.0)), Arc((50.0, 0.0), 3.0, 0.0, 360.0),
                          Hatch((SQUARE,), 45.0, 3.0), Text((50.0, 1.0), "x")])
    d = clip.detail(v, (50.0, 0.0), 8.0, "B", "5:1")
    assert d.name == "B" and d.label == "B (5:1)"
    assert Seg((-8.0, 0.0), (8.0, 0.0)) in d.prims and Arc((0.0, 0.0), 3.0, 0.0, 360.0) in d.prims
    assert not any(isinstance(p, Hatch) for p in d.prims)  # the square is far away
    assert any(isinstance(p, Text) for p in d.prims)
