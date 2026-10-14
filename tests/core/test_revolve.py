"""`Revolve` as recorded (M2b Task 3, spec §3.4): pure Python, no
geometry. The sketch lies on one side of its axis line (the sketch frame's
`u` or `v` through the origin, shifted `offset` across), roles, and
argument checks. Evaluation is in `tests/kernel/test_revolve.py`."""
import pytest

from aicad.core.features import Revolve
from aicad.core.graph import ModelError, Ref, SideRef
from aicad.core.part import Assembly, Part
from aicad.core.sketch import InvalidSketchError, Sketch
from aicad.core.units import UnitError, deg, mm
from aicad.errors import UnknownRoleError


def _knob(make):
    class Knob(Part):
        def build(self):
            self.body = make()

    return Knob()


def _crossing(make) -> InvalidSketchError:
    with pytest.raises(InvalidSketchError) as exc:
        _knob(make).record()
    err = exc.value
    assert err.code == "invalid-sketch"
    assert err.path == "knob.body"
    assert err.source is not None and err.source.startswith(__file__)  # the sketch's line
    return err


# --- one side of the axis, axis="v" ----------------------------------------------------------------


def test_a_rect_across_the_v_axis_is_invalid_sketch():
    err = _crossing(lambda: Revolve(Sketch.rect(10 * mm, 20 * mm)))
    assert str(err) == (
        "knob.body: the sketch crosses its revolve axis (the line along v at u = 0mm): it spans u from -5mm to "
        "5mm, 5mm on the -u side of the axis and 5mm on the +u side; a revolve sketch lies on one side of its "
        "axis, touching allowed (move the axis with offset=)")


def test_a_rect_touching_the_axis_records():
    p = _knob(lambda: Revolve(Sketch.rect(10 * mm, 20 * mm), offset=-5 * mm)).record()
    assert p.body.offset == -5.0 and p.body.axis == "v"


def test_a_rect_crossing_an_offset_axis_names_both_sides():
    err = _crossing(lambda: Revolve(Sketch.rect(10 * mm, 20 * mm), offset=-4 * mm))
    assert str(err) == (
        "knob.body: the sketch crosses its revolve axis (the line along v at u = -4mm): it spans u from -5mm to "
        "5mm, 1mm on the -u side of the axis and 9mm on the +u side; a revolve sketch lies on one side of its "
        "axis, touching allowed (move the axis with offset=)")


def test_a_rect_wholly_on_the_minus_u_side_records():
    _knob(lambda: Revolve(Sketch.rect(10 * mm, 20 * mm), offset=6 * mm)).record()


# --- one side of the axis, axis="u" ----------------------------------------------------------------


def test_a_rect_below_a_u_axis_records():
    p = _knob(lambda: Revolve(Sketch.rect(6 * mm, 10 * mm), axis="u", offset=12 * mm)).record()
    assert p.body.axis == "u" and p.body.offset == 12.0


def test_a_rect_across_a_u_axis_names_both_sides():
    err = _crossing(lambda: Revolve(Sketch.rect(6 * mm, 10 * mm), axis="u", offset=3 * mm))
    assert str(err) == (
        "knob.body: the sketch crosses its revolve axis (the line along u at v = 3mm): it spans v from -5mm to "
        "5mm, 8mm on the -v side of the axis and 2mm on the +v side; a revolve sketch lies on one side of its "
        "axis, touching allowed (move the axis with offset=)")


def test_a_points_polygon_touching_the_u_axis_records():
    points = [(0 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 20 * mm), (0 * mm, 20 * mm)]
    _knob(lambda: Revolve(Sketch.polygon(points=points), axis="u")).record()


@pytest.mark.parametrize("make, axis, span", [
    (lambda: Sketch.circle(3 * mm), "v", (-3.0, 3.0)),
    (lambda: Sketch.circle(3 * mm), "u", (-3.0, 3.0)),
    (lambda: Sketch.slot(10 * mm, 4 * mm), "v", (-5.0, 5.0)),
    (lambda: Sketch.slot(10 * mm, 4 * mm), "u", (-2.0, 2.0)),
    (lambda: Sketch.rect(6 * mm, 10 * mm), "v", (-3.0, 3.0)),
    (lambda: Sketch.rect(6 * mm, 10 * mm), "u", (-5.0, 5.0)),
    # a D of diameter 10 whose flat is 3mm above the -v edge (v = -2): u spans the chord there
    (lambda: Sketch.d_shape(10 * mm, 3 * mm), "v", (-(25 - 4) ** 0.5, (25 - 4) ** 0.5)),
    (lambda: Sketch.d_shape(10 * mm, 3 * mm), "u", (-5.0, -2.0)),
    (lambda: Sketch.d_shape(10 * mm, 8 * mm), "v", (-5.0, 5.0)),  # the flat above the centre: the full width
    (lambda: Sketch.polygon(points=[(1 * mm, 2 * mm), (4 * mm, 3 * mm), (2 * mm, 7 * mm)]), "v", (1.0, 4.0)),
    (lambda: Sketch.polygon(points=[(1 * mm, 2 * mm), (4 * mm, 3 * mm), (2 * mm, 7 * mm)]), "u", (2.0, 7.0)),
])
def test_span_across_each_axis(make, axis, span):
    assert make().span(axis) == pytest.approx(span, abs=1e-12)


def test_a_paths_span_includes_its_arcs_bulge():
    """A half disc of radius 5 above the u axis: its arc from (5, 0) to
    (-5, 0) reaches v = 5 at its top, beyond both of its ends."""
    half = Sketch.path(start=(5 * mm, 0 * mm)).arc_to((-5 * mm, 0 * mm), through=(0 * mm, 5 * mm)).close()
    assert half.span("u") == pytest.approx((0.0, 5.0))
    assert half.span("v") == pytest.approx((-5.0, 5.0))


def test_a_path_whose_arc_bulges_across_the_axis_is_refused():
    """The ends are all at u >= 0, but the arc bulges to u = -1."""
    bulge = (Sketch.path(start=(0 * mm, 0 * mm)).line_to((4 * mm, 0 * mm)).line_to((4 * mm, 10 * mm))
             .line_to((0 * mm, 10 * mm)).arc_to((0 * mm, 0 * mm), through=(-1 * mm, 5 * mm)).close())
    err = _crossing(lambda: Revolve(bulge))
    assert "it spans u from -1mm to 4mm, 1mm on the -u side of the axis and 4mm on the +u side" in str(err)


def test_an_unclosed_path_is_refused_as_extrude_refuses_it():
    open_path = Sketch.path().line_to((10 * mm, 0 * mm)).line_to((10 * mm, 5 * mm))
    with pytest.raises(InvalidSketchError) as exc:
        Revolve(open_path)
    assert exc.value.code == "invalid-sketch"
    assert str(exc.value) == open_path.not_closed(None).message
    assert exc.value.source.startswith(__file__)


# --- argument checks -------------------------------------------------------------------------------


def _bad_args(make) -> ModelError:
    with pytest.raises(ModelError) as exc:
        make()
    assert exc.value.code == "bad-feature-args"
    return exc.value


def test_an_offset_must_be_a_length():
    with pytest.raises(UnitError) as exc:
        Revolve(Sketch.rect(4 * mm, 2 * mm), offset=2 * deg)
    assert exc.value.code == "unit-mismatch"


def test_the_axis_is_u_or_v():
    err = _bad_args(lambda: Revolve(Sketch.rect(4 * mm, 2 * mm), axis="z"))
    assert err.message == ('Revolve axis must be "u" or "v" (a direction of the sketch frame; move the line with '
                           "offset=), got 'z'")


@pytest.mark.parametrize("angle", [0, -30])
def test_an_angle_of_zero_or_less_is_invalid_size(angle):
    with pytest.raises(UnitError) as exc:
        Revolve(Sketch.rect(4 * mm, 2 * mm), angle=angle * deg, offset=-2 * mm)
    assert exc.value.code == "invalid-size"


def test_an_angle_above_360deg_is_bad_feature_args():
    err = _bad_args(lambda: Revolve(Sketch.rect(4 * mm, 2 * mm), angle=400 * deg, offset=-2 * mm))
    assert err.message == "Revolve angle must be at most 360deg, got 400deg"


def test_an_angle_must_be_an_angle():
    with pytest.raises(UnitError) as exc:
        Revolve(Sketch.rect(4 * mm, 2 * mm), angle=2 * mm)
    assert exc.value.code == "unit-mismatch"


def test_the_sketch_must_be_a_sketch():
    _bad_args(lambda: Revolve("rect"))


def test_cut_must_be_a_bool():
    _bad_args(lambda: Revolve(Sketch.rect(4 * mm, 2 * mm), cut=1))


def test_the_recorded_values():
    r = Revolve(Sketch.rect(4 * mm, 2 * mm), angle=90 * deg, offset=-2 * mm, cut=True)
    assert (r.angle, r.axis, r.offset, r.cut, r.full) == (90.0, "v", -2.0, True, False)
    assert Revolve(Sketch.rect(4 * mm, 2 * mm), offset=-2 * mm).full


# --- roles -----------------------------------------------------------------------------------------

SQUARE = [(0 * mm, 0 * mm), (10 * mm, 0 * mm), (10 * mm, 20 * mm), (0 * mm, 20 * mm)]


def test_a_full_revolves_roles_are_its_sides():
    assert Revolve(Sketch.polygon(points=SQUARE)).role_names() == ["side[0]", "side[1]", "side[2]", "side[3]"]


def test_a_partial_revolve_has_start_and_end():
    assert Revolve(Sketch.polygon(points=SQUARE), angle=90 * deg).role_names() == [
        "start", "end", "side[0]", "side[1]", "side[2]", "side[3]"]


def test_a_keyless_sketchs_side_is_plain_side():
    assert Revolve(Sketch.circle(2 * mm), offset=-5 * mm).role_names() == ["side"]
    assert Revolve(Sketch.circle(2 * mm), angle=30 * deg, offset=-5 * mm).role_names() == ["start", "end", "side"]


def test_a_full_revolve_has_no_start():
    p = _knob(lambda: Revolve(Sketch.polygon(points=SQUARE))).record()
    for name in ("start", "end"):
        with pytest.raises(UnknownRoleError) as exc:
            getattr(p.body, name)
        assert exc.value.code == "unknown-role"
        # probe FINDINGS quick fix 4: the fix, a keyed segment's side, in the first 200 characters
        assert str(exc.value) == (f"knob.body has no face '{name}': a full (360deg) Revolve has no start or end; name "
                                  "a segment with key= in the profile (.line_to((u, v), key=\"top\")) and use its "
                                  "side, knob.body.side[\"top\"]; faces: side, side[0..3]")


def test_a_partial_revolves_roles_are_refs():
    p = _knob(lambda: Revolve(Sketch.polygon(points=SQUARE), angle=90 * deg)).record()
    assert isinstance(p.body.start, Ref) and p.body.start.role == "start"
    assert isinstance(p.body.side, SideRef)
    assert p.body.side[2].tag == Ref(p.body, "side", key=2).tag
    with pytest.raises(UnknownRoleError, match=r"knob.body.side has no key 7 \(keys: 0, 1, 2, 3\)"):
        p.body.side[7]


def test_a_patterns_placement_and_count():
    from aicad.core.pattern import Pose

    r = Revolve(Sketch.polygon(points=SQUARE).at_each([Pose(-20 * mm, 0 * mm), Pose(20 * mm, 0 * mm)]))
    assert r.pattern_count == 2 and r.placement is r.sketch.placement


def test_an_assembly_recording_a_revolve_is_assembly_feature():
    class Wheelset(Assembly):
        def build(self):
            self.wheel = Revolve(Sketch.polygon(points=SQUARE))

    with pytest.raises(ModelError) as exc:
        Wheelset().record()
    assert exc.value.code == "assembly-feature"
    assert str(exc.value).startswith("wheelset.wheel: an Assembly has no body, so it cannot record the Revolve 'wheel'")
