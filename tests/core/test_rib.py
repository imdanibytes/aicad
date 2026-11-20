"""Ribs (mould tooling, plan item 8): `Sketch.stroke`, the outline round an open polyline drawn a width wide (square
ends, mitred corners), and `Rib`, an add `Extrude` of one that records its thickness. Answers by hand: a stroke from
(0, 0) to (10, 0) to (10, 10), 2mm wide, has its right side at y = -1 and x = 11 (mitred at (11, -1)), its left at
y = 1 and x = 9 (mitred at (9, 1)), and an area of its centre line's 20mm times 2mm."""
import math

import pytest

from aicad import Datum, Extrude, Part, Shell, Sketch, build, deg, mm
from aicad.kits.mould import Rib
from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import volume


def area(points) -> float:
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2


def test_a_straight_stroke_is_a_rectangle_round_its_line():
    s = Sketch.stroke([(0 * mm, 0 * mm), (40 * mm, 0 * mm)], 1.5 * mm)
    assert s.kind == "stroke"
    assert [c for p in s.dims["points"] for c in p] == pytest.approx([0, -0.75, 40, -0.75, 40, 0.75, 0, 0.75])
    assert s.keys == ("right0", "cap1", "left0", "cap0")
    assert area(list(s.dims["points"])) == pytest.approx(40 * 1.5)
    assert s.inradius() == pytest.approx(0.75)
    assert s.span("u") == pytest.approx((-0.75, 0.75))


def test_an_l_stroke_is_mitred_at_its_corner():
    s = Sketch.stroke([(0 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 10 * mm)], 2 * mm)
    pts = s.dims["points"]
    assert [tuple(round(c, 9) + 0.0 for c in p) for p in pts] == [(0, -1), (11, -1), (11, 10), (9, 10), (9, 1), (0, 1)]
    assert s.keys == ("right0", "right1", "cap1", "left1", "left0", "cap0")
    assert area(list(pts)) == pytest.approx(20 * 2)


@pytest.mark.parametrize("points, width, error", [
    ([(0 * mm, 0 * mm)], 1 * mm, ModelError),  # one point
    ([(0 * mm, 0 * mm), (10 * mm, 0 * mm)], 0 * mm, ModelError),  # no width
    ([(0 * mm, 0 * mm), (0 * mm, 0 * mm), (5 * mm, 0 * mm)], 1 * mm, InvalidSketchError),  # repeated point
    ([(0 * mm, 0 * mm), (10 * mm, 0 * mm), (0 * mm, 1 * mm)], 1 * mm, InvalidSketchError),  # turns ~174deg
    ([(0 * mm, 0 * mm), (20 * mm, 0 * mm), (20 * mm, 10 * mm), (10 * mm, 10 * mm), (10 * mm, -10 * mm)], 2 * mm,
     InvalidSketchError),  # crosses itself
])
def test_a_bad_stroke_is_refused(points, width, error):
    with pytest.raises(error):
        Sketch.stroke(points, width)


def test_a_rib_needs_a_stroke():
    with pytest.raises(ModelError, match="Sketch.stroke"):
        Rib(Sketch.rect(10 * mm, 2 * mm), 5 * mm)


class Plate(Part):
    """A 60 x 40 x 2 plate (z 0 to 2) with a rib along x on its top, 10mm tall."""

    taper = 0.0

    def build(self):
        self.plate = Extrude(Sketch.rect(60 * mm, 40 * mm), 2 * mm)
        self.rib = Rib(Sketch.stroke([(-20 * mm, 0 * mm), (20 * mm, 0 * mm)], 1.5 * mm).on(self.plate.end), 10 * mm,
                       taper=self.taper * deg)


def test_a_rib_to_a_depth():
    part = Plate()
    result = evaluate(part)
    assert part.rib.thickness == pytest.approx(1.5)
    assert volume(result.body.shape) == pytest.approx(60 * 40 * 2 + 40 * 1.5 * 10, rel=1e-9)
    assert build(part).ok


def test_a_tapered_rib_narrows_toward_its_top():
    part = type("Tapered", (Plate,), {"taper": 2.0})()
    result = evaluate(part)
    t = 10 * math.tan(math.radians(2.0))  # each side leans in this much over 10mm
    # a prismatoid from a 40 x 1.5 rectangle to (40 - 2t) x (1.5 - 2t) over 10mm: h/6 (A0 + 4 Amid + A1)
    a0, mid, a1 = 40 * 1.5, (40 - t) * (1.5 - t), (40 - 2 * t) * (1.5 - 2 * t)
    rib = 10 / 6 * (a0 + 4 * mid + a1)
    assert volume(result.body.shape) == pytest.approx(60 * 40 * 2 + rib, rel=1e-6)


class Cover(Part):
    """A 60 x 40 x 20 box shelled 2mm open at its bottom (its lid z 18 to 20), with an L rib grown from the bottom
    plane until the lid's inside: 18mm tall."""

    def build(self):
        self.body = Extrude(Sketch.rect(60 * mm, 40 * mm), 20 * mm)
        self.hollow = Shell(self.body.start, 2 * mm)
        self.floor = Datum.offset(self.origin, 0 * mm)
        self.rib = Rib(Sketch.stroke([(-20 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 10 * mm)], 2 * mm)
                       .on(self.floor), until=self.hollow.inner(self.body.end))


def test_a_rib_until_a_wall():
    part = Cover()
    result = evaluate(part)
    shell = 60 * 40 * 20 - 56 * 36 * 18
    assert volume(result.body.shape) == pytest.approx(shell + (30 + 10) * 2 * 18, rel=1e-9)
    assert part.rib.side["cap1"] is not None
    assert build(part).ok
