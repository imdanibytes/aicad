"""`arc_to(p, center=c)` as recorded (M2c Task 1, friction 10): the arc
about a stated centre, its end projected onto the circle when it is within
0.01mm of it. Pure Python; the swept geometry is in
`tests/kernel/test_arc_center.py`. Expected values are computed here by
vector arithmetic, never from `aicad.core.sketch_path` helpers."""
import math

import pytest

from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError, Sketch
from aicad.core.units import mm


def P(u, v):
    return (u * mm, v * mm)


def _invalid(make) -> InvalidSketchError:
    with pytest.raises(InvalidSketchError) as exc:
        make()
    assert exc.value.code == "invalid-sketch"
    assert exc.value.source is not None and exc.value.source.startswith(__file__)
    return exc.value


def _bad_args(make) -> ModelError:
    with pytest.raises(ModelError) as exc:
        make()
    assert exc.value.code == "bad-feature-args"
    return exc.value


def _arc(sketch, key):
    return next(s for s in sketch.dims["segments"] if s[0] == key)


# --- exactly one of radius=, through=, center= -----------------------------------------------------


@pytest.mark.parametrize("kwargs", [
    {"radius": 10 * mm, "center": P(0, 0)},
    {"through": P(0, 10), "center": P(0, 0)},
    {"center": P(0, 0), "centre": P(0, 0)},
    {},
])
def test_arc_to_takes_exactly_one_of_radius_through_or_center(kwargs):
    err = _bad_args(lambda: Sketch.path(start=P(10, 0)).arc_to(P(0, 10), **kwargs))
    assert "path segment 0: arc_to takes radius=, through= or center=, exactly one" in str(err)


def test_a_zero_radius_is_invalid():
    err = _invalid(lambda: Sketch.path(start=P(5, 0)).arc_to(P(0, 5), center=P(5, 0)))
    assert "path segment 0" in str(err)
    assert "zero radius" in str(err)


def test_an_end_off_the_circle_by_more_than_a_hundredth_of_a_mm_is_invalid():
    # the arc starts 10mm from (5, 0); (12, 3) is sqrt(58) = 7.61577mm from it
    err = _invalid(lambda: Sketch.path(start=P(15, 0)).arc_to(P(12, 3), center=P(5, 0)))
    message = str(err)
    assert "arc_to end (12, 3)mm is 7.61577mm from the center (5, 0)mm; radius 10mm; did you mean (" in message
    assert "an arc about a center keeps one radius" in message


def test_a_half_percent_miss_is_refused_naming_the_point_meant():
    err = _invalid(lambda: Sketch.path(start=P(50, 0)).arc_to(P(0, 50.45), center=P(0, 0)))
    assert "end (0, 50.45)mm is 50.45mm from the center (0, 0)mm; radius 50mm; did you mean (0, 50)mm?" in str(err)


def test_an_end_on_the_start_is_a_full_circle():
    err = _invalid(lambda: Sketch.path(start=P(15, 0)).arc_to(P(15, 0), center=P(5, 0)))
    assert "is a full circle: use Sketch.circle" in str(err)
    # projected onto the start, too: (15.005, 0) is 5um off and lands on the start
    err = _invalid(lambda: Sketch.path(start=P(15, 0)).arc_to(P(15.005, 0), center=P(5, 0)))
    assert "is a full circle: use Sketch.circle" in str(err)


def test_an_end_a_few_microns_off_is_projected_onto_the_circle():
    c, r = (5.0, 0.0), 10.0
    angle = math.radians(70)
    off = 1.0005  # 5um beyond the circle
    p = (c[0] + off * r * math.cos(angle), c[1] + off * r * math.sin(angle))
    sketch = (Sketch.path(start=P(15, 0)).arc_to(P(*p), center=P(*c), key="crown")
              .line_to(P(5, 0)).close())
    key, kind, (a, mid, b), centre, radius, ccw = _arc(sketch, "crown")
    assert kind == "arc" and centre == c and radius == r and ccw
    assert abs(math.dist(b, c) - r) <= 1e-12
    want = (c[0] + r * math.cos(angle), c[1] + r * math.sin(angle))
    assert math.dist(b, want) <= 1e-12
    assert abs(math.dist(mid, c) - r) <= 1e-12


def test_centre_is_the_same_as_center():
    def make(**kw):
        return (Sketch.path(start=P(15, 0)).arc_to(P(5, 10.003), key="a", **kw)
                .line_to(P(5, 0)).close())

    american, british = make(center=P(5, 0)), make(centre=P(5, 0))
    assert american.dims["segments"] == british.dims["segments"]


def test_center_turns_counterclockwise_by_default_and_can_take_a_major_arc():
    # from (10, 0) about the origin to (0, -10): counterclockwise is three quarters of a turn
    sketch = Sketch.path(start=P(0, 0)).line_to(P(10, 0)).arc_to(P(0, -10), center=P(0, 0), key="rim").close()
    key, kind, (a, mid, b), centre, radius, ccw = _arc(sketch, "rim")
    assert ccw and radius == 10.0
    want_mid = (10 * math.cos(math.radians(135)), 10 * math.sin(math.radians(135)))
    assert math.dist(mid, want_mid) <= 1e-9


def test_ccw_false_turns_clockwise():
    sketch = (Sketch.path(start=P(0, 0)).line_to(P(10, 0)).arc_to(P(0, 10), center=P(0, 0), ccw=False, key="rim")
              .close())
    key, kind, (a, mid, b), centre, radius, ccw = _arc(sketch, "rim")
    # stored counterclockwise for the kernel (the outline is clockwise, so reversed): the mid is on the far side
    want_mid = (10 * math.cos(math.radians(-135)), 10 * math.sin(math.radians(-135)))
    assert math.dist(mid, want_mid) <= 1e-9


@pytest.mark.parametrize("kwargs, label", [
    ({"center": (5, 0 * mm)}, "Sketch.path segment 0 center u"),
    ({"centre": (5 * mm, 0)}, "Sketch.path segment 0 centre v"),
    ({"through": (5 * mm, 3)}, "Sketch.path segment 0 through v"),
])
def test_a_unit_mismatch_in_center_or_through_names_it(kwargs, label):
    from aicad.core.units import UnitError

    with pytest.raises(UnitError) as exc:
        Sketch.path(start=P(0, 0)).arc_to(P(10, 0), **kwargs)
    assert exc.value.code == "unit-mismatch"
    assert str(exc.value).startswith(f"{label}: expected a length")
