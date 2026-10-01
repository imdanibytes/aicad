"""`Sketch.path` as recorded (M2b Task 2b, spec §3.4): outlines of lines,
arcs, tangent arcs and fillets, keyed segments, `mirror("v")`, and every
`invalid-sketch` rule naming the segment at fault. Pure Python, no
geometry; evaluation is in `tests/kernel/test_sketch_path.py`.

Expected geometry here (arc centres, fillet tangent points) is computed in
the test from vector arithmetic, never from `aicad.core.sketch` helpers."""
import math

import pytest

from aicad.core.features import Extrude
from aicad.core.graph import ModelError
from aicad.core.part import Part
from aicad.core.sketch import InvalidSketchError, Sketch
from aicad.core.units import UnitError, deg, mm
from aicad.errors import UnknownRoleError


def _sketch_error(make) -> InvalidSketchError:
    with pytest.raises(InvalidSketchError) as exc:
        make()
    assert exc.value.code == "invalid-sketch"
    assert exc.value.source is not None and exc.value.source.startswith(__file__)
    return exc.value


def P(u, v):
    return (u * mm, v * mm)


def segments(sketch):
    """{key: (kind, start, end)} of a path sketch, in outline order."""
    return {s[0]: (s[1], s[2][0], s[2][-1]) for s in sketch.dims["segments"]}


def seg(sketch, key):
    """The stored segment `(key, kind, points, [centre, radius, ccw])` keyed `key`."""
    return next(x for x in sketch.dims["segments"] if x[0] == key)


def approx_pt(p, q, tol=1e-9):
    assert p == pytest.approx(q, abs=tol), (p, q)


# --- building ------------------------------------------------------------------------------------


def test_the_brief_example_builds_with_keys_given_or_indexed():
    s = (Sketch.path(start=P(0, 0))
         .line_to(P(20, 0), key="foot")
         .line_to(P(20, 2))
         .arc_to(P(12, 8), radius=13 * mm, key="web_fillet")
         .line_to(P(0, 8))
         .close())
    assert s.kind == "path"
    assert s.keys == ("foot", 1, "web_fillet", 3, 4)
    kinds = [seg[1] for seg in s.dims["segments"]]
    assert kinds == ["line", "line", "arc", "line", "line"]
    # the closing line runs from the last point back to the start
    assert segments(s)[4][1:] == ((0.0, 8.0), (0.0, 0.0))


def test_positions_are_relative_to_the_sketch_origin_not_centred():
    s = Sketch.path(start=P(5, 5)).line_to(P(15, 5)).line_to(P(15, 10)).close()
    assert segments(s)[0][1:] == ((5.0, 5.0), (15.0, 5.0))


def test_close_adds_no_line_when_the_path_is_back_at_its_start():
    s = Sketch.path(start=P(0, 0)).line_to(P(10, 0)).line_to(P(10, 10)).line_to(P(0, 0)).close()
    assert s.keys == (0, 1, 2)


def test_close_fillet_rounds_the_start_corner_after_the_closing_line():
    s = Sketch.path().line_to(P(20, 0)).line_to(P(20, 10)).close(key="back", fillet=2 * mm)
    assert s.keys == (0, 1, "back", "fillet[0]")
    fillet = seg(s, "fillet[0]")
    assert fillet[4] == pytest.approx(2.0)
    # the start corner, between the closing line (from (20, 10) to (0, 0)) and segment 0, is rounded
    assert segments(s)[0][1][0] > 0.1


def test_close_fillet_on_a_path_already_back_at_its_start():
    s = Sketch.path().line_to(P(20, 0)).line_to(P(20, 10)).line_to(P(0, 0)).close(fillet=1 * mm)
    assert s.keys == (0, 1, 2, "fillet[0]")


def test_close_fillet_where_a_fillet_already_is_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(20, 0)).line_to(P(20, 10)).line_to(P(0, 0))
                        .fillet(1 * mm).close(fillet=2 * mm))
    assert str(err) == "path fillet[1]: the corner at the start already has fillet[0]"


def test_close_fillet_must_be_positive():
    err = _sketch_error(lambda: Sketch.path().line_to(P(20, 0)).line_to(P(20, 10)).close(fillet=0 * mm))
    assert str(err) == "path fillet[0]: radius 0mm must be > 0"


def test_close_can_key_its_line():
    s = Sketch.path().line_to(P(10, 0)).line_to(P(10, 10)).close(key="back")
    assert s.keys == (0, 1, "back")


def test_the_default_start_is_the_origin():
    s = Sketch.path().line_to(P(10, 0)).line_to(P(0, 10)).close()
    assert segments(s)[0][1] == (0.0, 0.0)


def test_the_builder_is_a_value_each_step_returning_a_new_one():
    base = Sketch.path().line_to(P(10, 0))
    a = base.line_to(P(10, 10)).close()
    b = base.line_to(P(0, 10)).close()
    assert a.keys == b.keys == (0, 1, 2)
    assert segments(a)[1][2] == (10.0, 10.0) and segments(b)[1][2] == (0.0, 10.0)


def test_arc_to_radius_ccw_is_the_minor_arc_with_its_centre_on_the_left():
    # chord (0,0)->(10,0), r 13: centre at (5, +12) for ccw (left of +u), (5, -12) for cw
    # chord (0,0)->(10,0) along +u, r 13: ccw puts the centre on the left, (5, 12)
    ccw = Sketch.path().arc_to(P(10, 0), radius=13 * mm).close()
    arc = seg(ccw, 0)  # (key, "arc", (a, mid, b), centre, radius, ccw)
    approx_pt(arc[3], (5.0, 12.0))
    assert arc[4] == pytest.approx(13.0) and arc[5] is True
    # a ccw minor arc bulges to the right of travel: its midpoint below the chord
    approx_pt(arc[2][1], (5.0, -1.0))
    # chord (10,0)->(0,0) along -u, cw: the centre on the right of travel, (5, 12) again, bulging down
    cw = Sketch.path(start=P(0, -20)).line_to(P(10, -20)).line_to(P(10, 0)).arc_to(
        P(0, 0), radius=13 * mm, ccw=False).close()
    arc = seg(cw, 2)
    approx_pt(arc[3], (5.0, 12.0))
    assert arc[5] is False
    approx_pt(arc[2][1], (5.0, -1.0))


def test_an_arc_of_exactly_half_its_chord_is_a_semicircle():
    s = Sketch.path().arc_to(P(10, 0), radius=5 * mm, ccw=False).close()
    approx_pt(seg(s, 0)[2][1], (5.0, 5.0))


def test_arc_to_through_a_point_is_a_three_point_arc():
    s = Sketch.path().arc_to(P(10, 0), through=P(5, -5)).close()
    arc = seg(s, 0)
    approx_pt(arc[3], (5.0, 0.0))
    assert arc[4] == pytest.approx(5.0)
    assert arc[5] is True  # (0,0) -> (5,-5) -> (10,0) turns counterclockwise


def test_tangent_arc_to_continues_the_previous_segments_direction():
    # after a line along +u to (10, 0), a tangent arc to (10, 10): centre (10, 5), r 5, ccw
    s = Sketch.path().line_to(P(10, 0)).tangent_arc_to(P(10, 10), key="end").close()
    arc = seg(s, "end")
    approx_pt(arc[3], (10.0, 5.0))
    assert arc[4] == pytest.approx(5.0) and arc[5] is True
    approx_pt(arc[2][1], (15.0, 5.0))


def test_a_tangent_arc_can_turn_clockwise():
    # after a line along +u to (10, 0), a tangent arc to (10, -10): centre (10, -5), cw
    s = Sketch.path(start=P(0, 5)).line_to(P(0, 0)).line_to(P(10, 0)).tangent_arc_to(P(10, -10)).line_to(
        P(-5, -10)).close()
    arc = seg(s, 2)
    approx_pt(arc[3], (10.0, -5.0))
    approx_pt(arc[2][1], (15.0, -5.0))  # a half turn clockwise from (10, 0)


def test_a_fillet_between_two_lines_trims_both_and_is_keyed_fillet_0():
    s = Sketch.path().line_to(P(20, 0)).fillet(3 * mm).line_to(P(20, 10)).line_to(P(0, 10)).close()
    assert s.keys == (0, "fillet[0]", 1, 2, 3)
    segs = segments(s)
    assert segs[0][1:] == ((0.0, 0.0), (17.0, 0.0))
    approx_pt(segs["fillet[0]"][1], (17.0, 0.0))
    approx_pt(segs["fillet[0]"][2], (20.0, 3.0))
    approx_pt(segs[1][1], (20.0, 3.0))
    fillet = seg(s, "fillet[0]")
    approx_pt(fillet[3], (17.0, 3.0))
    assert fillet[4] == pytest.approx(3.0) and fillet[5] is True


def test_a_fillet_at_an_acute_corner_uses_the_half_angle():
    # corner at (20, 0) between +u and the direction to (0, 10): the tangent distance is r / tan(half the inside angle)
    s = Sketch.path().line_to(P(20, 0)).fillet(2 * mm).line_to(P(0, 10)).close()
    inside = math.atan2(10, 20)  # the angle at (20, 0) between the two lines
    d = 2 / math.tan(inside / 2)
    approx_pt(segments(s)[0][2], (20 - d, 0.0))


def test_a_fillet_can_carry_its_own_key():
    s = Sketch.path().line_to(P(20, 0)).fillet(3 * mm, key="round").line_to(P(20, 10)).close()
    assert "round" in s.keys and "fillet[0]" not in s.keys


def test_fillets_are_numbered_in_the_order_given():
    s = (Sketch.path().line_to(P(20, 0)).fillet(1 * mm).line_to(P(20, 10)).fillet(2 * mm)
         .line_to(P(0, 10)).close())
    assert s.keys == (0, "fillet[0]", 1, "fillet[1]", 2, 3)


def test_a_fillet_before_close_rounds_the_corner_to_the_closing_line():
    s = Sketch.path().line_to(P(20, 0)).line_to(P(20, 10)).fillet(2 * mm).close()
    assert s.keys == (0, 1, "fillet[0]", 2)


def test_a_fillet_before_close_on_a_closed_path_rounds_the_start_corner():
    s = Sketch.path().line_to(P(20, 0)).line_to(P(20, 10)).line_to(P(0, 0)).fillet(1 * mm).close()
    assert s.keys == (0, 1, 2, "fillet[0]")
    # the start corner is rounded: segment 0 no longer starts at the origin
    assert segments(s)[0][1][0] > 0.1


def test_a_line_arc_fillet_centre_is_r_from_both():
    # a line along +u to (20, 0), then a cw arc of radius 20 up to (30, 20): a left turn of about 97deg
    s = (Sketch.path().line_to(P(20, 0)).fillet(2 * mm)
         .arc_to(P(30, 20), radius=20 * mm, ccw=False)
         .line_to(P(0, 20)).close())
    fillet, arc = seg(s, "fillet[0]"), seg(s, 1)
    f, r = fillet[3], fillet[4]
    assert r == pytest.approx(2.0)
    assert f[1] == pytest.approx(2.0)  # 2mm above the line v = 0
    c, big = arc[3], arc[4]
    # the fillet sits outside the arc's circle, tangent to it: centres big + r apart, or big - r inside
    dist = math.dist(f, c)
    assert dist == pytest.approx(big + r) or dist == pytest.approx(big - r)
    # both segments are trimmed to the fillet's ends
    approx_pt(fillet[2][0], (f[0], 0.0))
    approx_pt(arc[2][0], fillet[2][-1])


def test_mirror_v_makes_a_symmetric_outline_from_its_half():
    s = (Sketch.path(start=P(0, 0))
         .line_to(P(10, 0), key="foot")
         .line_to(P(10, 5))
         .line_to(P(0, 8), key="top")
         .mirror("v"))
    # the foot, square to the mirror line, is merged with its mirror image: one segment, one key
    assert s.keys == ("foot", 1, "top", "mirror[top]", "mirror[1]")
    segs = segments(s)
    assert segs["foot"][1:] == ((-10.0, 0.0), (10.0, 0.0))
    assert segs["mirror[top]"][1:] == ((0.0, 8.0), (-10.0, 5.0))
    assert segs["mirror[1]"][1:] == ((-10.0, 5.0), (-10.0, 0.0))


def test_mirror_u_reflects_v():
    s = Sketch.path(start=P(0, 0)).line_to(P(0, 10)).line_to(P(6, 0)).mirror("u")
    assert s.keys == (0, 1, "mirror[1]")
    ends = {k: frozenset(x[1:]) for k, x in segments(s).items()}
    assert ends == {0: {(0.0, -10.0), (0.0, 10.0)}, 1: {(0.0, 10.0), (6.0, 0.0)},
                    "mirror[1]": {(6.0, 0.0), (0.0, -10.0)}}


def test_mirror_keeps_arcs_turning_the_same_way():
    # the crown's centre (0, 5) is off the v axis, so it is copied, turning counterclockwise too
    s = (Sketch.path(start=P(0, 0)).line_to(P(10, 0)).line_to(P(10, 5))
         .arc_to(P(0, 10), through=P(5, 5 + 5 * math.sqrt(2) / 2 + 2.5), key="crown").mirror("v"))
    arc, twin = seg(s, "crown"), seg(s, "mirror[crown]")
    assert arc[5] is True and twin[5] is True
    approx_pt(twin[3], (-arc[3][0], arc[3][1]))
    approx_pt(twin[2][0], (0.0, 10.0))
    approx_pt(twin[2][-1], (-10.0, 5.0))


def test_an_arc_centred_on_the_mirror_line_is_merged_with_its_image():
    s = Sketch.path(start=P(0, 0)).line_to(P(10, 0)).arc_to(P(0, 10), radius=10 * mm, key="crown").mirror("v")
    assert s.keys == (0, "crown")
    crown = seg(s, "crown")
    approx_pt(crown[3], (0.0, 0.0))
    assert crown[4] == pytest.approx(10.0) and crown[5] is True
    approx_pt(crown[2][0], (10.0, 0.0))
    approx_pt(crown[2][1], (0.0, 10.0))  # its middle is on the mirror line: half a turn in all
    approx_pt(crown[2][-1], (-10.0, 0.0))
    assert segments(s)[0][1:] == ((-10.0, 0.0), (10.0, 0.0))


def test_a_line_just_off_square_is_not_merged():
    s = Sketch.path().line_to(P(10, 0.01)).line_to(P(0, 8)).mirror("v")
    assert s.keys == (0, 1, "mirror[1]", "mirror[0]")


def test_a_one_arc_half_centred_on_the_line_would_be_a_circle_and_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path(start=P(0, -5)).arc_to(P(0, 5), radius=5 * mm, key="rim").mirror("v"))
    assert str(err) == ('path segment rim and its mirror image make a whole circle: '
                        "use Sketch.circle")


def test_an_arc_centred_on_the_line_turning_past_it_is_invalid_sketch():
    # centred on the axis at (0, 0), from (0, -5) round through (5, 0) past (0, 5) to (-3, 4)
    err = _sketch_error(lambda: Sketch.path(start=P(0, -5)).arc_to(P(-3, 4), through=P(5, 0), key="rim")
                        .line_to(P(0, 8)).mirror("v"))
    assert str(err) == ('path segment rim turns half a circle or more about a centre on the mirror line u = 0, '
                        "so it meets its mirror image")


def test_a_fillet_at_a_merged_seam_is_invalid_sketch():
    # the last segment runs square into the mirror line, so there is no corner there once merged
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).line_to(P(10, 5)).line_to(P(0, 5), key="top")
                        .fillet(1 * mm).mirror("v"))
    assert str(err) == ("path fillet[0]: segment top meets its mirror image in a straight line across the mirror "
                        "line; there is no corner to round")


def test_mirror_copies_fillets_as_mirror_fillet_i():
    s = (Sketch.path(start=P(0, 0)).line_to(P(10, 0)).fillet(1 * mm).line_to(P(10, 5)).line_to(P(0, 5))
         .mirror("v"))
    # both ends merged across the line; the fillet's copy sits between mirror[1] and the merged foot
    assert s.keys == (0, "fillet[0]", 1, 2, "mirror[1]", "mirror[fillet[0]]")
    approx_pt(seg(s, "mirror[fillet[0]]")[3], (-9.0, 1.0))
    assert segments(s)[2][1:] == ((10.0, 5.0), (-10.0, 5.0))


def test_a_fillet_at_the_mirror_line_rounds_across_it():
    s = (Sketch.path(start=P(0, 0)).line_to(P(10, 0)).line_to(P(0, 10)).fillet(1 * mm).mirror("v"))
    assert s.keys.count("fillet[0]") == 1 and "mirror[fillet[0]]" not in s.keys
    fillet = seg(s, "fillet[0]")
    assert fillet[3][0] == pytest.approx(0.0, abs=1e-12)


def test_a_clockwise_path_is_kept_and_reversed_for_the_kernel_with_its_keys():
    s = Sketch.path().line_to(P(0, 10), key="left").line_to(P(10, 10)).line_to(P(10, 0)).close(key="bottom")
    assert set(s.keys) == {"left", 1, 2, "bottom"}
    pts = [seg[2][0] for seg in s.dims["segments"]]
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1]))
    assert area > 0  # stored counterclockwise
    left = seg(s, "left")
    assert (left[2][0], left[2][-1]) == ((0.0, 10.0), (0.0, 0.0))  # reversed, still the same edge


def test_the_extrude_side_keys_of_a_path():
    s = Sketch.path().line_to(P(10, 0), key="foot").line_to(P(0, 10)).close()
    e = Extrude(s, 2 * mm)
    assert e.role_names() == ["start", "end", "side[foot]", "side[1]", "side[2]"]


def test_a_path_sketch_on_an_extrude_names_mirror_and_fillet_sides():
    class Rail(Part):
        def build(self):
            self.rail = Extrude(
                Sketch.path().line_to(P(10, 0), key="foot").fillet(1 * mm).line_to(P(0, 8)).mirror("v"), 20 * mm)

    r = Rail().record()
    assert str(r.rail.side["mirror[1]"]) == "rail.rail.side[mirror[1]]"
    with pytest.raises(UnknownRoleError):
        r.rail.side["mirror[foot]"]  # merged into foot, square to the mirror line
    assert str(r.rail.side["fillet[0]"]) == "rail.rail.side[fillet[0]]"
    assert str(r.rail.side[1]) == "rail.rail.side[1]"
    with pytest.raises(UnknownRoleError):
        r.rail.side["web"]


def test_a_path_has_no_closed_form_inradius():
    s = Sketch.path().line_to(P(10, 0)).line_to(P(0, 10)).close()
    assert s.inradius() is None


def test_a_path_is_placed_like_any_sketch():
    s = Sketch.path().line_to(P(10, 0)).line_to(P(0, 10)).close().at(5 * mm, 0 * mm, turn=30 * deg)
    assert s.placement.turn == 30 and s.kind == "path"


# --- arguments: bad-feature-args and unit-mismatch -------------------------------------------------


def test_path_points_are_lengths():
    with pytest.raises(UnitError) as exc:
        Sketch.path().line_to((10, 0))
    assert exc.value.code == "unit-mismatch"
    with pytest.raises(UnitError):
        Sketch.path(start=(0 * deg, 0 * mm))
    with pytest.raises(UnitError):
        Sketch.path().arc_to(P(10, 0), radius=5)


def test_a_point_is_a_pair():
    with pytest.raises(ModelError) as exc:
        Sketch.path().line_to(10 * mm)
    assert exc.value.code == "bad-feature-args"
    assert "path segment 0: line_to needs a point (u, v)" in str(exc.value)


def test_arc_to_takes_exactly_one_of_radius_or_through():
    for make in (lambda: Sketch.path().arc_to(P(10, 0)),
                 lambda: Sketch.path().arc_to(P(10, 0), radius=6 * mm, through=P(5, 5))):
        with pytest.raises(ModelError) as exc:
            make()
        assert exc.value.code == "bad-feature-args"
        assert "path segment 0: arc_to takes radius=, through= or center=, exactly one" in str(exc.value)


def test_through_fixes_the_side_so_ccw_is_not_taken():
    with pytest.raises(ModelError) as exc:
        Sketch.path().arc_to(P(10, 0), through=P(5, 5), ccw=False)
    assert exc.value.code == "bad-feature-args"
    assert "ccw=" in str(exc.value)


def test_ccw_is_a_bool():
    with pytest.raises(ModelError) as exc:
        Sketch.path().arc_to(P(10, 0), radius=6 * mm, ccw="yes")
    assert exc.value.code == "bad-feature-args"


def test_a_key_is_a_name():
    for key in (3, "", "a b", "x]", "12"):
        with pytest.raises(ModelError) as exc:
            Sketch.path().line_to(P(10, 0), key=key)
        assert exc.value.code == "bad-feature-args", key
        assert "path segment 0: key" in str(exc.value)


def test_close_key_needs_a_closing_line():
    with pytest.raises(ModelError) as exc:
        Sketch.path().line_to(P(10, 0)).line_to(P(0, 10)).line_to(P(0, 0)).close(key="back")
    assert exc.value.code == "bad-feature-args"
    assert "already ends at its start" in str(exc.value)


def test_mirror_axis_is_u_or_v():
    with pytest.raises(ModelError) as exc:
        Sketch.path().line_to(P(0, 10)).mirror("x")
    assert exc.value.code == "bad-feature-args"
    assert 'mirror axis must be "u" or "v"' in str(exc.value)


# --- invalid-sketch, one test per rule, each naming its segment --------------------------------------


def test_an_unclosed_path_on_an_extrude_is_invalid_sketch():
    err = _sketch_error(lambda: Extrude(Sketch.path().line_to(P(10, 0)).line_to(P(10, 5)), 2 * mm))
    assert str(err) == ("path is not closed: segment 1 ends at (10mm, 5mm), not at its start (0mm, 0mm); "
                        "end it with .close() or .mirror(\"u\" | \"v\")")


def test_placing_an_unclosed_path_is_invalid_sketch():
    for place in (lambda b: b.at(1 * mm, 0 * mm), lambda b: b.on(None), lambda b: b.at_each([])):
        err = _sketch_error(lambda: place(Sketch.path().line_to(P(10, 0)).line_to(P(10, 5))))
        assert str(err).startswith("path is not closed: segment 1 ends at (10mm, 5mm)")


def test_a_mirror_whose_ends_are_off_the_axis_is_not_closed():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).line_to(P(3, 5), key="top").mirror("v"))
    assert str(err) == ('path is not closed by mirror("v"): segment top ends at (3mm, 5mm), '
                        "off the mirror line u = 0")
    err = _sketch_error(lambda: Sketch.path(start=P(2, 0)).line_to(P(10, 0)).line_to(P(0, 5)).mirror("v"))
    assert str(err) == 'path is not closed by mirror("v"): it starts at (2mm, 0mm), off the mirror line u = 0'


def test_an_empty_path_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().close())
    assert str(err) == "path has no segments: draw them with line_to, arc_to or tangent_arc_to before close()"


def test_a_zero_length_segment_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).line_to(P(10, 0), key="dup"))
    assert str(err) == "path segment dup has zero length: it ends where it starts, at (10mm, 0mm)"
    err = _sketch_error(lambda: Sketch.path().arc_to(P(0, 0), radius=3 * mm))
    assert str(err) == "path segment 0 has zero length: it ends where it starts, at (0mm, 0mm)"


def test_an_arc_radius_too_small_for_its_chord_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(20, 2)).arc_to(P(12, 8), radius=4 * mm, key="web_fillet"))
    assert str(err) == "path segment web_fillet: arc radius 4mm is too small for its 10mm chord (at least 5mm)"


def test_a_through_point_on_the_chord_line_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().arc_to(P(10, 0), through=P(5, 0)))
    assert str(err) == "path segment 0: its through point (5mm, 0mm) is in line with its ends; use line_to"


def test_a_tangent_arc_with_nothing_before_it_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().tangent_arc_to(P(10, 0)))
    assert str(err) == "path segment 0: tangent_arc_to needs a segment before it to be tangent to"


def test_a_tangent_arc_straight_ahead_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).tangent_arc_to(P(20, 0), key="nose"))
    assert str(err) == ("path segment nose: (20mm, 0mm) lies straight ahead along segment 0, "
                        "so no arc is tangent there; use line_to")


def test_a_self_intersecting_path_is_invalid_sketch():
    # a bow tie: segment 0 (0,0)->(10,10) crosses segment 2 (10,0)->(0,10)
    err = _sketch_error(
        lambda: Sketch.path().line_to(P(10, 10)).line_to(P(10, 0)).line_to(P(0, 10), key="back").close())
    assert str(err) == "path segment back meets segment 0"


def test_an_arc_crossing_a_line_is_invalid_sketch():
    # a cw semicircle from (10,0) to (0,0) bulging down through v = -5 crosses the line v = -2
    err = _sketch_error(lambda: Sketch.path(start=P(0, -2)).line_to(P(10, -2)).line_to(P(10, 0))
                        .arc_to(P(0, 0), radius=5 * mm, ccw=False, key="bowl").close())
    assert str(err) == "path segment bowl meets segment 0"


def test_two_arcs_crossing_is_invalid_sketch():
    # two semicircles on overlapping chords, both bulging up
    err = _sketch_error(lambda: Sketch.path().arc_to(P(10, 0), radius=5 * mm, ccw=False, key="a")
                        .line_to(P(14, 0)).arc_to(P(4, 0), radius=5 * mm, ccw=True, key="b").close())
    assert str(err) == "path segment b meets segment a"


def test_a_segment_folding_back_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).line_to(P(5, 0), key="back").line_to(P(0, 5)).close())
    assert str(err) == "path segment back folds back along segment 0"


def test_a_single_line_closed_folds_back():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).close())
    assert str(err) == "path segment 1 folds back along segment 0"


def test_a_segment_touching_another_is_invalid_sketch():
    # segment 2 ends on the middle of segment 0
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).line_to(P(10, 10)).line_to(P(5, 0))
                        .line_to(P(0, 10)).close())
    assert str(err) == "path segment 2 meets segment 0"


def test_a_fillet_too_large_for_its_segment_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(20, 0)).line_to(P(20, 2), key="edge").fillet(5 * mm)
                        .line_to(P(0, 2)).close())
    assert str(err) == ("path fillet[0]: radius 5mm is too large for segment edge: "
                        "it needs 5mm of it, which is 2mm long")


def test_two_fillets_overlapping_on_one_segment_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(20, 0)).fillet(3 * mm).line_to(P(20, 5), key="edge")
                        .fillet(3 * mm).line_to(P(0, 5)).close())
    assert str(err) == ("path fillet[0] and fillet[1] overlap on segment edge: "
                        "they need 3mm and 3mm of it, which is 5mm long")


def test_a_fillet_that_does_not_fit_an_arc_is_invalid_sketch():
    # a short arc after the corner leaves no room for a fillet of 30mm
    err = _sketch_error(lambda: Sketch.path().line_to(P(20, 0)).fillet(30 * mm)
                        .arc_to(P(21, 3), radius=3 * mm, ccw=False, key="bump").line_to(P(0, 3)).close())
    assert str(err).startswith("path fillet[0]: radius 30mm")


def test_a_fillet_at_a_smooth_corner_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).fillet(1 * mm).tangent_arc_to(P(10, 10))
                        .close())
    assert str(err) == "path fillet[0]: segments 0 and 1 meet smoothly (tangent); there is no corner to round"


def test_a_fillet_with_no_segment_before_it_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().fillet(1 * mm))
    assert str(err) == "path fillet[0]: a fillet rounds the corner after a segment; the path has none yet"


def test_two_fillets_on_one_corner_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).fillet(1 * mm).fillet(2 * mm))
    assert str(err) == "path fillet[1]: the corner after segment 0 already has fillet[0]"


def test_a_zero_fillet_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).fillet(0 * mm))
    assert str(err) == "path fillet[0]: radius 0mm must be > 0"


def test_a_non_positive_arc_radius_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().arc_to(P(10, 0), radius=-5 * mm))
    assert str(err) == "path segment 0: arc radius -5mm must be > 0"


def test_a_duplicated_key_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0), key="foot").line_to(P(0, 10), key="foot").close())
    assert str(err) == "path segment 1: key foot is already segment 0's"
    err = _sketch_error(lambda: Sketch.path().line_to(P(10, 0)).fillet(1 * mm, key="r")
                        .line_to(P(10, 5)).fillet(1 * mm, key="r").line_to(P(0, 5)).close())
    assert str(err) == "path fillet[1]: key r is already fillet[0]'s"


def test_a_segment_on_the_mirror_line_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.path().line_to(P(0, 5), key="axis").line_to(P(6, 8)).line_to(P(0, 10))
                        .mirror("v"))
    assert str(err) == ('path segment axis lies on the mirror line u = 0, '
                        'where mirror("v") would fold it back onto itself')


def test_path_keys_round_trip_through_dotted_paths():
    from aicad.paths import resolve

    class Rail(Part):
        def build(self):
            self.rail = Extrude(
                Sketch.path().line_to(P(10, 0), key="foot").fillet(1 * mm).line_to(P(0, 8)).mirror("v"), 20 * mm)

    r = Rail().record()
    for key in r.rail.sketch.keys:
        ref = r.rail.side[key]
        got = resolve(r, str(ref))
        assert got.tag == ref.tag and type(got.key) is type(key), key


def test_a_long_path_is_checked_quickly():
    """Every pair of segments is tested for meeting: 120 segments (a comb
    of 40 teeth) and 40 fillets stay well under a second."""
    import time

    start = time.perf_counter()
    path = Sketch.path()
    for i in range(40):
        path = path.line_to(P(3 * i + 1, 0)).line_to(P(3 * i + 1, 10)).fillet(0.2 * mm).line_to(P(3 * i + 3, 10))
    s = path.line_to(P(120, -5)).line_to(P(0, -5)).close()
    assert len(s.keys) == 40 * 3 + 40 + 3
    assert time.perf_counter() - start < 2.0


def test_float_noisy_ends_still_merge_across_the_mirror_line():
    """0.1 + 0.2 is 0.30000000000000004: an end within about 1e-9 of its
    length of square to the mirror line (or of centred on it) still merges
    with its image."""
    noisy = 0.1 + 0.2
    assert noisy != 0.3
    s = (Sketch.path(start=P(0, 0.3)).line_to(P(10, noisy), key="foot").line_to(P(10, 5)).line_to(P(4, 5))
         .arc_to(P(0, 5 + 4 * noisy / 0.3), radius=4 * mm, key="crown").mirror("v"))
    assert s.keys == ("foot", 1, 2, "crown", "mirror[2]", "mirror[1]")
    approx_pt(segments(s)["foot"][1], (-10.0, 0.3))
    assert seg(s, "crown")[3][0] == pytest.approx(0.0, abs=1e-12)
    # well past the tolerance, they stay two segments each
    s = (Sketch.path(start=P(0, 0.3)).line_to(P(10, 0.3 + 1e-6), key="foot").line_to(P(10, 5)).line_to(P(0, 8))
         .mirror("v"))
    assert "mirror[foot]" in s.keys
