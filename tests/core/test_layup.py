"""`Layup` (the tire example): layers stacked along a curved line, each a band to revolve or extrude; and `pitched`, the
uneven pattern of a tread's pitch sequence."""
import math

import pytest

from aicad import Datum, Layup, Part, Revolve, mm, deg, pitched
from aicad.core.graph import ModelError
from aicad.errors import AicadError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import is_valid, volume

# a quarter circle of radius 50 about (0, 0), counterclockwise from (50, 0) to (0, 50): its left is the centre
ARC = [(50 * math.cos(math.radians(a)) * mm, 50 * math.sin(math.radians(a)) * mm) for a in range(0, 91, 10)]


def _area(sketch_points):
    return 0.5 * abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(sketch_points, [*sketch_points[1:],
                                                                                    sketch_points[0]])))


def test_layers_stack_from_start_toward_the_line_s_left():
    stack = Layup(ARC, [("a", 1 * mm), ("b", 2 * mm, 5 * mm)], start=-1 * mm, gap=0.5 * mm)
    a, b = stack.layer("a"), stack.layer("b")
    assert (a.lo, a.hi, b.lo, b.hi, b.trim) == (-1.0, 0.0, 0.5, 2.5, 5.0)
    # the left is toward the centre: offset 2mm left lies on a 48mm circle
    for u, v in stack.offset(2.0):
        assert math.hypot(u, v) == pytest.approx(48.0, abs=0.05)
    assert stack.length == pytest.approx(50 * math.pi / 2, rel=1e-3)


def test_an_edge_and_a_trim():
    stack = Layup(ARC, [("a", 1 * mm, 10 * mm)])
    left = stack.edge("a", "left")
    assert all(math.hypot(u.value, v.value) == pytest.approx(49.0, abs=0.05) for u, v in left)
    # trimmed 10mm of arc length off each end: from 10/50 rad round to pi/2 - 10/50
    first = math.atan2(left[0][1].value, left[0][0].value)
    last = math.atan2(left[-1][1].value, left[-1][0].value)
    assert first == pytest.approx(0.2, abs=2e-3) and last == pytest.approx(math.pi / 2 - 0.2, abs=2e-3)


def test_along_is_the_arc_length_at_a_line_point():
    stack = Layup(ARC, [("a", 1 * mm)])
    assert stack.along(0) == 0
    assert stack.along(3) == pytest.approx(50 * math.radians(30), rel=1e-3)
    assert stack.along(-1) == pytest.approx(stack.length)
    with pytest.raises(ModelError):
        stack.along(10)


@pytest.mark.parametrize("lines", [False, True])
def test_a_band_revolves_to_its_ring(lines):
    """A 2mm layer 1 to 3mm inside a 50mm quarter circle centred on the axis plane, revolved: the ring's volume is the
    band's area times its centroid's circumference (Pappus), the band's area 2mm x its mid-line's length."""

    class Ring(Part):
        def build(self):
            self.axial = Datum.axial("+z")
            stack = Layup([(u + 100 * mm, v) for u, v in ARC], [("a", 2 * mm)], start=1 * mm, lines=lines)
            self.body = Revolve(stack.band("a").on(self.axial))

    shape = evaluate(Ring()).body.shape
    assert is_valid(shape)
    # the band's mid-line is the 48mm arc about (100, 0); its centroid sits at r = 100 + 2·48/(pi/2)·sin(pi/4)... read
    # by Pappus on the 48mm arc: area 2·48·pi/2, centroid r 100 + 48·(2/pi)
    expected = (2 * 48 * math.pi / 2) * 2 * math.pi * (100 + 48 * 2 / math.pi)
    assert volume(shape) == pytest.approx(expected, rel=2e-3)


def test_a_band_s_keys():
    spline = Layup(ARC, [("a", 1 * mm)]).band("a")
    lines = Layup(ARC, [("a", 1 * mm)], lines=True).band("a")
    assert {"left", "right", "start", "end"} <= set(spline.keys)
    assert {"left_0", "right_0", "start", "end"} <= set(lines.keys)


@pytest.mark.parametrize("kw, words", [
    (dict(line=ARC[:2], layers=[("a", 1 * mm)]), "at least 3"),
    (dict(line=ARC, layers=[]), "at least one layer"),
    (dict(line=ARC, layers=[("a", 1 * mm), ("a", 1 * mm)]), "used twice"),
    (dict(line=ARC, layers=[("a", 0 * mm)]), "must be > 0"),
    (dict(line=ARC, layers=[("a", 1 * mm, 40 * mm)]), "leaves nothing"),
    (dict(line=ARC, layers=[("a", 1 * mm)], gap=-1 * mm), "gap"),
    (dict(line=ARC, layers=[("a", 1 * mm)], steps=0), "steps"),
    (dict(line=ARC, layers=[("a", 1 * mm)], lines="yes"), "lines"),
    (dict(line=ARC, layers=[("a", 60 * mm)]), "folds"),
    (dict(line=[ARC[0], ARC[0], ARC[1]], layers=[("a", 1 * mm)]), "coincide"),
])
def test_refusals(kw, words):
    with pytest.raises(ModelError) as err:
        Layup(kw.pop("line"), kw.pop("layers"), **kw)
    assert words in str(err.value)


def test_pitched_spreads_one_turn_in_proportion():
    poses = pitched("SML", {"S": 2, "M": 3, "L": 5})
    assert [p.turn.value for p in poses] == pytest.approx([0.0, 72.0, 180.0])
    poses = pitched(["S", "S"], {"S": 30 * mm}, radius=10 * mm, start=90 * deg)
    assert [p.turn.value for p in poses] == pytest.approx([90.0, 270.0])
    assert (poses[0].u.value, poses[0].v.value) == pytest.approx((0.0, 10.0), abs=1e-12)


@pytest.mark.parametrize("args, words", [
    (("", {"S": 1}), "non-empty"),
    (("S", {}), "dict"),
    (("SX", {"S": 1}), "not a key"),
    (("S", {"S": 0}), "more than 0"),
    (("SM", {"S": 1, "M": 2 * mm}), "not both"),
])
def test_pitched_refusals(args, words):
    with pytest.raises(ModelError) as err:
        pitched(*args)
    assert words in str(err.value)


@pytest.mark.parametrize("middle", [3, 9])
def test_uneven_stations_along_a_line_keep_its_normal(middle):
    """#89: three points in a line whose parabola stops at an end still have the line's own normal."""
    layup = Layup([(x * mm, 0 * mm) for x in (0, middle, 12)], [("ply", 1 * mm)], steps=1)
    assert all(n == pytest.approx((0, 1)) for n in layup.normals)


def test_a_line_folded_back_on_itself_is_refused():
    with pytest.raises(AicadError):
        Layup([(0 * mm, 0 * mm), (10 * mm, 0 * mm), (0 * mm, 0 * mm)], [("ply", 1 * mm)], steps=1)
