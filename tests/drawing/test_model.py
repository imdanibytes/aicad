"""M9 Task 1 (spec §1, Principle 3): the drawing model's canonical forms, order, boxes and distances."""
import pytest

from aicad.drawing.model import (
    Arc,
    Poly,
    Seg,
    Text,
    View2D,
    box_of,
    canon,
    canonical,
    distance,
)


def test_canonical_forms():
    assert canon(Seg((5, 1), (1, 2))) == Seg((1.0, 2.0), (5.0, 1.0))
    assert canon(Poly(((3, 0), (2, 0), (1, 0)))) == Poly(((1.0, 0.0), (2.0, 0.0), (3.0, 0.0)))
    assert canon(Arc((0, 0), 1, -90, 90)) == Arc((0.0, 0.0), 1.0, 270.0, 450.0)
    assert canon(Arc((0, 0), 1, 720, 1080)) == Arc((0.0, 0.0), 1.0, 0.0, 360.0)
    assert canon(Arc((0, 0), 1, 90, 0)) == Arc((0.0, 0.0), 1.0, 90.0, 360.0)  # counter-clockwise from 90 to 0
    assert canon(Seg((-0.0, 1e-9), (1, 1))).a == (0.0, 0.0)


def test_canonical_sorts_and_drops_duplicates():
    a, b = Seg((0, 0), (1, 0), "hidden"), Seg((0, 0), (1, 0))
    got = canonical([a, Seg((1, 0), (0, 0)), b, Arc((0, 0), 2, 0, 360), Text((0, 0), "A")])
    assert got == (Seg((0.0, 0.0), (1.0, 0.0), "hidden"), Seg((0.0, 0.0), (1.0, 0.0)),
                   Arc((0.0, 0.0), 2.0, 0.0, 360.0), Text((0.0, 0.0), "A"))


def test_boxes_count_an_arcs_extremes():
    assert box_of([Arc((0, 0), 1, 45, 135)]) == pytest.approx((-0.7071068, 0.7071068, 0.7071068, 1.0))
    assert box_of([Arc((0, 0), 1, 270, 450)]) == pytest.approx((0.0, -1.0, 1.0, 1.0))
    assert box_of([Text((0, 0), "x")]) is None
    assert View2D.of("top", [Seg((0, 0), (2, 3))]).box == (0.0, 0.0, 2.0, 3.0)


def test_distances():
    assert distance((1, 1), Seg((0, 0), (2, 0))) == pytest.approx(1)
    assert distance((3, 0), Seg((0, 0), (2, 0))) == pytest.approx(1)
    assert distance((0, 3), Arc((0, 0), 2, 0, 360)) == pytest.approx(1)
    assert distance((0, -2), Arc((0, 0), 2, 0, 180)) == pytest.approx(8 ** 0.5)  # off the sweep: to its nearer end
    assert distance((1, 1), Poly(((0, 0), (2, 0), (2, 2)))) == pytest.approx(1)


def test_kinds_are_checked():
    with pytest.raises(ValueError):
        Seg((0, 0), (1, 1), "dotted")
