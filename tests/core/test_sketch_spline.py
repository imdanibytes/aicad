"""`Sketch.path(...).spline_through(...)` as recorded (G1 Task 1, spec §1): the
stored segment, its key, tangents, mirror, a clockwise outline, and every
refusal (`invalid-sketch` naming the segment and the point). Pure Python;
evaluation is in `tests/kernel/test_sketch_spline.py`."""
import pytest

from aicad.core.graph import ModelError
from aicad.core.sketch import InvalidSketchError, Sketch
from aicad.core.units import mm


def P(u, v):
    return (u * mm, v * mm)


def seg(sketch, key):
    return next(e for e in sketch.dims["segments"] if e[0] == key)


def _sketch_error(make) -> InvalidSketchError:
    with pytest.raises(InvalidSketchError) as exc:
        make()
    assert exc.value.code == "invalid-sketch"
    assert exc.value.source is not None and exc.value.source.startswith(__file__)
    return exc.value


def base():
    return Sketch.path(start=P(0, 0)).line_to(P(30, 0), key="base").line_to(P(30, 5))


def test_a_spline_runs_from_the_current_point_through_its_points():
    s = base().spline_through([P(20, 12), P(10, 12), P(0, 5)], start_tangent=(-0.6, 0.8),
                              end_tangent=(-0.6, -0.8), key="crest").close(key="back")
    assert s.keys == ("base", 1, "crest", "back")
    entry = seg(s, "crest")
    assert entry[1] == "spline"
    assert entry[2] == ((30.0, 5.0), (20.0, 12.0), (10.0, 12.0), (0.0, 5.0))
    assert entry[3] == pytest.approx((-0.6, 0.8)) and entry[4] == pytest.approx((-0.6, -0.8))


def test_tangents_are_normalised_and_optional():
    entry = seg(base().spline_through([P(15, 12), P(0, 5)], start_tangent=(-3, 4), key="crest").close(), "crest")
    assert entry[3] == pytest.approx((-0.6, 0.8)) and entry[4] is None


def test_the_span_counts_the_spline_points():
    s = base().spline_through([P(20, 12), P(10, 12), P(0, 5)], key="crest").close()
    assert s.span("u") == pytest.approx((0.0, 12.0))


def test_a_clockwise_outline_keeps_its_spline_reversed():
    s = (Sketch.path(start=P(0, 0)).line_to(P(0, 5))
         .spline_through([P(10, 12), P(20, 12), P(30, 5)], start_tangent=(1, 1), key="crest")
         .line_to(P(30, 0)).close())
    entry = seg(s, "crest")
    assert entry[2][0] == (30.0, 5.0) and entry[2][-1] == (0.0, 5.0)
    assert entry[3] is None and entry[4] == pytest.approx((-0.7071067811865476, -0.7071067811865476))


def test_mirror_mirrors_a_splines_points_and_tangents():
    s = (Sketch.path(start=P(0, 0)).line_to(P(20, 0), key="foot").line_to(P(20, 4))
         .spline_through([P(12, 9), P(0, 10)], end_tangent=(-1, 0), key="crown").mirror("v"))
    m = seg(s, "mirror[crown]")
    assert m[1] == "spline"
    assert m[2] == ((0.0, 10.0), (-12.0, 9.0), (-20.0, 4.0))
    assert m[3] == pytest.approx((-1.0, 0.0)) and m[4] is None  # its image leaves the axis heading on in -u


@pytest.mark.parametrize("points, words", [
    ([P(10, 10)], "at least 2 points"),
    ([P(30, 5), P(10, 12)], "repeats the current point"),
    ([P(20, 12), P(20, 12), P(0, 5)], "point 1 (20mm, 12mm) repeats point 0"),
    ([P(20, 12), (float("nan") * mm, 3 * mm)], "point 1 is not a finite number"),
])
def test_bad_points_are_invalid_sketch_naming_the_point(points, words):
    err = _sketch_error(lambda: base().spline_through(points, key="crest"))
    assert "segment crest" in err.message and words in err.message, err.message


def test_a_spline_meeting_another_segment_is_invalid_sketch():
    err = _sketch_error(lambda: base().spline_through([P(15, -5), P(0, 5)], key="dip").close())
    assert "segment dip meets segment base" in err.message


def test_a_spline_crossing_itself_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path(start=P(0, 0)).line_to(P(30, 0)).line_to(P(30, 10))
                        .spline_through([P(10, 20), P(20, 20), P(5, 12), P(0, 10)], key="loop"))
    assert "segment loop crosses itself" in err.message


def test_a_zero_tangent_is_invalid_sketch():
    err = _sketch_error(lambda: base().spline_through([P(15, 12), P(0, 5)], start_tangent=(0, 0), key="crest"))
    assert "start_tangent" in err.message


def test_a_tangent_that_is_not_two_numbers_is_bad_feature_args():
    with pytest.raises(ModelError) as exc:
        base().spline_through([P(15, 12), P(0, 5)], end_tangent=(1 * mm, 0 * mm))
    assert exc.value.code == "bad-feature-args"


def test_a_fillet_next_to_a_spline_is_invalid_sketch():
    err = _sketch_error(lambda: base().spline_through([P(15, 12), P(0, 5)], key="crest").fillet(1 * mm).close())
    assert "fillet[0]" in err.message and "crest is a spline" in err.message


def test_a_tangent_arc_after_a_spline_needs_its_end_tangent():
    err = _sketch_error(lambda: base().spline_through([P(15, 12), P(5, 10)], key="crest").tangent_arc_to(P(0, 5)))
    assert "end_tangent" in err.message


def test_a_tangent_arc_follows_a_splines_end_tangent():
    s = (base().spline_through([P(15, 12), P(5, 10)], end_tangent=(-1, 0), key="crest")
         .tangent_arc_to(P(0, 5), key="nose").close())
    nose = seg(s, "nose")
    # tangent to -u at (5, 10), ending at (0, 5): centre straight below, (5, 5), radius 5
    assert nose[3] == pytest.approx((5.0, 5.0)) and nose[4] == pytest.approx(5.0)


# --- the refusals added in Task 1 beyond the brief, and its minors round ---------------------------------


def test_a_polyline_hairpin_is_a_spline_crossing_itself():
    # (30, 10) then back down to (30, 5): the polyline folds straight back on itself
    err = _sketch_error(lambda: Sketch.path(start=P(0, 0)).line_to(P(30, 0))
                        .spline_through([P(30, 10), P(30, 5)], key="pin"))
    assert "segment pin crosses itself between the current point and point 1" in err.message, err.message


def test_an_end_chord_running_back_along_the_segment_before_is_invalid_sketch():
    # the start tangent leaves square to the base, but the first chord runs back along it to (20, 0)
    err = _sketch_error(lambda: Sketch.path(start=P(0, 0)).line_to(P(30, 0), key="base")
                        .spline_through([P(20, 0), P(10, 10)], start_tangent=(0, 1), key="s").close())
    assert "segment s meets segment base" in err.message, err.message


def test_a_spline_that_closes_on_itself_is_refused_by_name():
    err = _sketch_error(lambda: Sketch.path(start=P(0, 0))
                        .spline_through([P(20, 0), P(20, 20), P(0, 0)], key="blob").close())
    assert "segment blob ends on its own start (0mm, 0mm)" in err.message, err.message
    assert "a spline that closes on itself is not supported: end it short and close() with a line, or split it " \
           "in two" in err.message


def test_points_nearer_than_the_kernels_tolerance_are_a_repeat():
    err = _sketch_error(lambda: base().spline_through([P(20, 12), P(20, 12 + 5e-8), P(0, 5)], key="crest"))
    assert "segment crest" in err.message and "repeats point 0 (closer than 1e-06mm)" in err.message, err.message
