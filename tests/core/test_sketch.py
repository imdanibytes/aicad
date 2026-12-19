"""Sketches, `Extrude` and placement as recorded (M2a Task 3, spec §3.3,
§3.4): pure Python, no geometry. Evaluation is in
`tests/kernel/test_extrude.py` and `tests/kernel/test_placement.py`."""
import dataclasses
import math

import pytest

from aicad.core.datums import DatumRef
from aicad.core.features import Box, Cylinder, Extrude, Holes
from aicad.core.graph import ModelError, Ref, SideRef
from aicad.core.part import Part
from aicad.core.placement import Placement
from aicad.core.sketch import InvalidSketchError, Sketch
from aicad.core.units import UnitError, deg, mm
from aicad.errors import UnknownRoleError


def _sketch_error(make) -> InvalidSketchError:
    with pytest.raises(InvalidSketchError) as exc:
        make()
    assert exc.value.code == "invalid-sketch"
    assert exc.value.source is not None and exc.value.source.startswith(__file__)
    return exc.value


# --- invalid-sketch, one test per rule ------------------------------------------------------------


def test_a_zero_rect_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.rect(0 * mm, 5 * mm))
    assert str(err) == "rect du 0mm must be > 0"


def test_a_negative_rect_side_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.rect(5 * mm, -1 * mm))
    assert str(err) == "rect dv -1mm must be > 0"


def test_a_zero_circle_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.circle(0 * mm))
    assert str(err) == "circle r 0mm must be > 0"


def test_a_slot_not_longer_than_wide_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.slot(8 * mm, 10 * mm))
    assert str(err) == ("slot length 8mm must be longer than its width 10mm (Sketch.slot(length, width, "
                        "along=\"u\"): length end to end, then width)")
    _sketch_error(lambda: Sketch.slot(10 * mm, 10 * mm))


def test_a_zero_width_slot_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.slot(8 * mm, 0 * mm))
    assert str(err) == "slot width 0mm must be > 0"


def test_a_polygon_with_fewer_than_3_sides_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.polygon(2, across_flats=10 * mm))
    assert str(err) == "polygon needs at least 3 sides, got 2"


def test_a_zero_size_regular_polygon_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.polygon(6, across_corners=0 * mm))
    assert str(err) == "polygon across_corners 0mm must be > 0"


def test_polygon_points_fewer_than_3_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.polygon(points=[(0 * mm, 0 * mm), (5 * mm, 0 * mm)]))
    assert str(err) == "polygon needs at least 3 points, got 2"


def test_polygon_points_with_a_zero_length_edge_is_invalid_sketch():
    pts = [(0 * mm, 0 * mm), (5 * mm, 0 * mm), (5 * mm, 0 * mm), (0 * mm, 5 * mm)]
    err = _sketch_error(lambda: Sketch.polygon(points=pts))
    assert str(err) == "polygon points: edge 1 has zero length (points 1 and 2 coincide)"


def test_polygon_points_that_cross_are_invalid_sketch():
    # a bow tie: edge 1 (from (10, 0) to (0, 10)) meets edge 3 (from (10, 10) to (0, 0))
    pts = [(0 * mm, 0 * mm), (10 * mm, 0 * mm), (0 * mm, 10 * mm), (10 * mm, 10 * mm)]
    err = _sketch_error(lambda: Sketch.polygon(points=pts))
    assert str(err) == "polygon points cross: edge 1 meets edge 3"


def test_polygon_points_that_fold_back_are_invalid_sketch():
    # edge 1 runs back along edge 0
    pts = [(0 * mm, 0 * mm), (10 * mm, 0 * mm), (5 * mm, 0 * mm), (5 * mm, 5 * mm)]
    err = _sketch_error(lambda: Sketch.polygon(points=pts))
    assert str(err) == "polygon points cross: edge 0 meets edge 1"


def test_collinear_polygon_points_fold_back_and_are_invalid_sketch():
    # no area: the closing edge 2 runs back over edges 0 and 1 (a simple polygon never has zero area)
    pts = [(0 * mm, 0 * mm), (5 * mm, 0 * mm), (10 * mm, 0 * mm)]
    err = _sketch_error(lambda: Sketch.polygon(points=pts))
    assert str(err) == "polygon points cross: edge 0 meets edge 2"


def test_clockwise_polygon_points_are_invalid_sketch():
    pts = [(0 * mm, 0 * mm), (0 * mm, 10 * mm), (10 * mm, 0 * mm)]
    err = _sketch_error(lambda: Sketch.polygon(points=pts))
    assert str(err) == (
        "polygon points run clockwise; list them counterclockwise (edges are numbered counterclockwise); "
        "reversed: points=[(10*mm, 0*mm), (0*mm, 10*mm), (0*mm, 0*mm)]"
    )


def test_a_d_shape_flat_outside_the_circle_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.d_shape(10 * mm, 12 * mm))
    assert str(err) == "d_shape across_flat 12mm must be between 0 and d 10mm"
    _sketch_error(lambda: Sketch.d_shape(10 * mm, 10 * mm))
    _sketch_error(lambda: Sketch.d_shape(10 * mm, 0 * mm))


def test_a_zero_d_shape_is_invalid_sketch():
    err = _sketch_error(lambda: Sketch.d_shape(0 * mm, 0 * mm))
    assert str(err) == "d_shape d 0mm must be > 0"


# --- other argument errors -------------------------------------------------------------------------


def test_a_regular_polygon_needs_exactly_one_size():
    for make in (lambda: Sketch.polygon(6), lambda: Sketch.polygon(6, across_flats=10 * mm, across_corners=12 * mm)):
        with pytest.raises(ModelError) as exc:
            make()
        assert exc.value.code == "bad-feature-args"
        assert "exactly one of across_flats= or across_corners=" in str(exc.value)


def test_polygon_needs_n_or_points_not_both():
    pts = [(0 * mm, 0 * mm), (5 * mm, 0 * mm), (0 * mm, 5 * mm)]
    for make in (lambda: Sketch.polygon(), lambda: Sketch.polygon(3, across_flats=4 * mm, points=pts)):
        with pytest.raises(ModelError) as exc:
            make()
        assert exc.value.code == "bad-feature-args"


def test_a_non_length_size_is_unit_mismatch():
    for make in (lambda: Sketch.rect(5, 5 * mm), lambda: Sketch.circle(3 * deg), lambda: Sketch.slot(8 * mm, 2),
                 lambda: Sketch.polygon(6, across_flats=10), lambda: Sketch.d_shape(6 * mm, 4.5),
                 lambda: Sketch.polygon(points=[(0, 0), (5 * mm, 0 * mm), (0 * mm, 5 * mm)])):
        with pytest.raises(UnitError) as exc:
            make()
        assert exc.value.code == "unit-mismatch"


# --- values ---------------------------------------------------------------------------------------


def test_sketch_values_store_mm_floats_and_keys():
    r = Sketch.rect(30 * mm, 10 * mm)
    assert (r.kind, dict(r.dims), r.keys, r.placement) == ("rect", {"du": 30.0, "dv": 10.0}, ("+u", "-u", "+v", "-v"),
                                                           None)
    assert Sketch.circle(3 * mm).keys == ()
    assert Sketch.slot(20 * mm, 6 * mm).keys == ("+u", "-u", "+v", "-v")
    assert Sketch.d_shape(6 * mm, 4.5 * mm).keys == ("arc", "flat")
    assert dict(Sketch.d_shape(6 * mm, 4.5 * mm).dims) == {"d": 6.0, "across_flat": 4.5}


def test_a_hexagon_has_keys_0_to_5():
    assert Sketch.polygon(6, across_flats=10 * mm).keys == (0, 1, 2, 3, 4, 5)


def test_the_hexagons_edge_0_midpoint_lies_on_plus_u():
    points = Sketch.polygon(6, across_flats=10 * mm).dims["points"]
    (a, b) = points[0], points[1]
    mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
    assert mid == pytest.approx((5.0, 0.0), abs=1e-12)


def test_a_regular_polygon_by_across_corners_and_counterclockwise():
    points = Sketch.polygon(4, across_corners=10 * mm).dims["points"]
    assert all(math.hypot(*p) == pytest.approx(5.0) for p in points)
    area = sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(points, points[1:] + points[:1])) / 2
    assert area > 0


def test_polygon_points_are_kept_in_the_order_given():
    pts = [(0 * mm, 0 * mm), (10 * mm, 0 * mm), (0 * mm, 5 * mm)]
    s = Sketch.polygon(points=pts)
    assert s.dims["points"] == ((0.0, 0.0), (10.0, 0.0), (0.0, 5.0))
    assert s.keys == (0, 1, 2)


def test_sketch_is_frozen():
    s = Sketch.rect(1 * mm, 2 * mm)
    with pytest.raises(dataclasses.FrozenInstanceError):
        s.kind = "circle"


# --- placement --------------------------------------------------------------------------------------


class Base(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 10 * mm)


def test_on_returns_a_new_sketch_and_leaves_the_original_unplaced():
    base = Base().record().base
    s = Sketch.rect(4 * mm, 2 * mm)
    placed = s.on(base.top, offset=(1 * mm, 2 * mm), lift=3 * mm, turn=30 * deg)
    assert placed is not s
    assert s.placement is None
    p = placed.placement
    assert isinstance(p, Placement)
    assert (p.ref.tag, p.offset, p.lift, p.turn) == (base.top.tag, (1.0, 2.0), 3.0, 30.0)
    assert p.source is not None and p.source.startswith(__file__)


def test_at_is_on_the_owners_origin():
    s = Sketch.circle(2 * mm).at(10 * mm, 5 * mm, 3 * mm, turn=90 * deg)
    p = s.placement
    assert (p.ref, p.offset, p.lift, p.turn) == (None, (10.0, 5.0), 3.0, 90.0)


def test_turn_must_be_an_angle():
    base = Base().record().base
    with pytest.raises(UnitError) as exc:
        Sketch.rect(4 * mm, 2 * mm).on(base.top, turn=30)
    assert exc.value.code == "unit-mismatch"
    with pytest.raises(UnitError):
        Sketch.rect(4 * mm, 2 * mm).at(0 * mm, 0 * mm, turn=1 * mm)
    with pytest.raises(UnitError):
        Sketch.rect(4 * mm, 2 * mm).on(base.top, lift=2)


def test_a_box_takes_on_with_lift_and_turn_and_at():
    class Stack(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.base.top, offset=(1 * mm, 0 * mm), lift=1 * mm,
                                                       turn=45 * deg)
            self.peg = Cylinder(1 * mm, 5 * mm).at(3 * mm, 4 * mm)

    p = Stack().record()
    assert (p.cap.placement.offset, p.cap.placement.lift, p.cap.placement.turn) == ((1.0, 0.0), 1.0, 45.0)
    assert p.cap.on_ref.tag == p.base.top.tag
    assert p.peg.placement.ref is None and p.peg.on_ref is None


def test_a_box_placed_on_a_datum_and_origin_lists_them_as_inputs():
    from aicad.core.datums import Datum

    class OnDatum(Part):
        def build(self):
            self.level = Datum.offset(self.origin, 10 * mm)
            self.a = Box(2 * mm, 2 * mm, 2 * mm).on(self.level)
            self.b = Box(2 * mm, 2 * mm, 2 * mm).on(self.origin)

    p = OnDatum().record()
    assert p.a.inputs() == [DatumRef(p.level, None)]
    assert p.b.inputs() == [DatumRef(p.origin, None)]


# --- Extrude ----------------------------------------------------------------------------------------


def _bad_args(make) -> ModelError:
    with pytest.raises(ModelError) as exc:
        make()
    assert exc.value.code == "bad-feature-args"
    return exc.value


def test_an_add_extrude_needs_a_depth():
    err = _bad_args(lambda: Extrude(Sketch.rect(4 * mm, 2 * mm)))
    assert "an add Extrude needs a depth" in str(err)


def test_extrude_taper_is_an_angle_in_degrees():
    assert Extrude(Sketch.rect(4 * mm, 2 * mm), 3 * mm, taper=2 * deg).taper == 2.0
    assert Extrude(Sketch.rect(4 * mm, 2 * mm), 3 * mm, taper=-15 * deg, cut=True).taper == -15.0
    assert Extrude(Sketch.rect(4 * mm, 2 * mm), 3 * mm).taper == 0.0


def test_extrude_taper_must_be_an_angle():
    with pytest.raises(UnitError) as exc:
        Extrude(Sketch.rect(4 * mm, 2 * mm), 3 * mm, taper=2 * mm)
    assert exc.value.code == "unit-mismatch"


@pytest.mark.parametrize("taper", [90, -90, 120])
def test_extrude_taper_is_strictly_between_minus_and_plus_90deg(taper):
    err = _bad_args(lambda: Extrude(Sketch.rect(4 * mm, 2 * mm), 3 * mm, taper=taper * deg))
    assert err.message == f"Extrude taper must be between -90deg and 90deg, got {taper}deg"


def test_sketch_inradius_is_the_half_width_a_taper_closes_at():
    assert Sketch.rect(40 * mm, 60 * mm).inradius() == 20
    assert Sketch.circle(5 * mm).inradius() == 5
    assert Sketch.slot(20 * mm, 6 * mm).inradius() == 3
    assert Sketch.polygon(6, across_flats=10 * mm).inradius() == pytest.approx(5, abs=1e-12)
    # across corners 10: the apothem is the circumradius 5 times cos(180deg/6)
    assert Sketch.polygon(6, across_corners=10 * mm).inradius() == pytest.approx(5 * math.sqrt(3) / 2, abs=1e-12)
    assert Sketch.d_shape(10 * mm, 8 * mm).inradius() == 4
    assert Sketch.polygon(points=[(0 * mm, 0 * mm), (4 * mm, 0 * mm), (0 * mm, 3 * mm)]).inradius() is None


def test_extrude_needs_a_sketch():
    err = _bad_args(lambda: Extrude(Box(1 * mm, 1 * mm, 1 * mm), 3 * mm))
    assert "Sketch" in str(err)


def test_extrude_depth_is_positive():
    with pytest.raises(UnitError) as exc:
        Extrude(Sketch.rect(4 * mm, 2 * mm), 0 * mm)
    assert exc.value.code == "invalid-size"
    with pytest.raises(UnitError) as exc:
        Extrude(Sketch.rect(4 * mm, 2 * mm), -1 * mm, cut=True)
    assert exc.value.code == "invalid-size"


def test_a_cut_extrude_needs_no_depth():
    e = Extrude(Sketch.rect(4 * mm, 2 * mm), cut=True)
    assert e.depth is None and e.cut is True


class Pocketed(Part):
    def build(self):
        self.base = Box(20 * mm, 20 * mm, 10 * mm)
        self.pocket = Extrude(Sketch.rect(4 * mm, 2 * mm).on(self.base.top), 3 * mm, cut=True)
        self.bore = Extrude(Sketch.circle(1 * mm).on(self.base.top, offset=(5 * mm, 5 * mm)), cut=True)
        self.hex = Extrude(Sketch.polygon(6, across_flats=3 * mm).on(self.base.top, offset=(-5 * mm, 0 * mm)),
                           2 * mm, cut=True)
        self.d = Extrude(Sketch.d_shape(3 * mm, 2 * mm).on(self.base.top, offset=(0 * mm, -5 * mm)), 2 * mm,
                         cut=True)


def test_extrude_roles_are_refs_and_side_is_a_side_ref():
    p = Pocketed().record()
    assert isinstance(p.pocket.start, Ref) and p.pocket.start.tag.role == "start"
    assert isinstance(p.pocket.end, Ref)
    assert isinstance(p.pocket.side, SideRef)
    keyed = p.pocket.side["+u"]
    assert type(keyed) is Ref
    assert (keyed.node, keyed.role, keyed.key, keyed.index) == (p.pocket, "side", "+u", None)
    assert str(keyed) == "pocketed.pocket.side[+u]"
    assert str(p.hex.side[3]) == "pocketed.hex.side[3]"
    assert str(p.d.side["flat"]) == "pocketed.d.side[flat]"


def test_an_unknown_side_key_is_unknown_role_with_the_keys():
    p = Pocketed().record()
    with pytest.raises(UnknownRoleError) as exc:
        p.pocket.side["+w"]
    assert "pocketed.pocket.side has no key '+w' (keys: +u, -u, +v, -v)" in str(exc.value)
    with pytest.raises(UnknownRoleError):
        p.hex.side[6]
    with pytest.raises(UnknownRoleError):
        p.hex.side["0"]
    with pytest.raises(UnknownRoleError):
        p.hex.side[True]


def test_a_circles_side_has_no_keys():
    p = Pocketed().record()
    with pytest.raises(UnknownRoleError) as exc:
        p.bore.side["+u"]
    assert "a circle has one side: use side" in str(exc.value)


def test_role_names_for_each_sketch_kind():
    p = Pocketed().record()
    assert p.pocket.role_names() == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]
    assert p.bore.role_names() == ["start", "end", "side"]
    assert p.hex.role_names() == ["start", "end"] + [f"side[{i}]" for i in range(6)]
    assert p.d.role_names() == ["start", "end", "side[arc]", "side[flat]"]
    slot = Extrude(Sketch.slot(8 * mm, 2 * mm), 2 * mm)
    assert slot.role_names() == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]


def test_other_features_role_names_and_aliases():
    p = Pocketed().record()
    assert p.base.role_names() == ["start", "end", "side[+u]", "side[-u]", "side[+v]", "side[-v]"]  # M2a Task 4
    assert p.base.aliases()["top"] == "end" and p.pocket.aliases() == {}


def test_extrude_inputs_are_its_sketchs_face_refs():
    p = Pocketed().record()
    assert [r.tag for r in p.pocket.inputs()] == [p.base.top.tag]
    assert Extrude(Sketch.rect(1 * mm, 1 * mm), 1 * mm).inputs() == []


def test_an_extrude_on_a_later_face_is_timeline_order():
    class LateOn(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            self.pocket = Extrude(Sketch.rect(4 * mm, 2 * mm), 3 * mm)
            self.cap = Box(2 * mm, 2 * mm, 2 * mm)
            self.pocket.sketch = self.pocket.sketch.on(self.cap.top)

    with pytest.raises(ModelError) as exc:
        LateOn().record()
    assert exc.value.code == "timeline-order"


def test_holes_have_a_start_role():
    assert "start" in Holes.ROLES


def test_a_second_placement_of_a_feature_is_bad_feature_args():
    class Twice(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.base.top).at(1 * mm, 1 * mm)

    with pytest.raises(ModelError) as exc:
        Twice().record()
    assert exc.value.code == "bad-feature-args"
    assert "already placed" in str(exc.value)


def test_a_second_placement_of_a_sketch_is_bad_feature_args():
    """`.at(x, y).on(face)` used to keep only the `.on()`, dropping the offset without a word."""
    class Twice(Part):
        def __init__(self, first_at: bool):
            super().__init__()
            self.first_at = first_at

        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            sketch = Sketch.rect(4 * mm, 4 * mm)
            placed = sketch.at(5 * mm, 3 * mm).on(self.base.top) if self.first_at else \
                sketch.on(self.base.top).at(5 * mm, 3 * mm)
            self.boss = Extrude(placed, 2 * mm)

    for first_at in (True, False):
        with pytest.raises(ModelError) as exc:
            Twice(first_at).record()
        assert exc.value.code == "bad-feature-args"
        assert "already placed" in str(exc.value) and "offset=(x, y)" in str(exc.value)
    unplaced = Sketch.rect(4 * mm, 4 * mm)
    assert unplaced.at(1 * mm, 1 * mm).placement.offset == (1.0, 1.0)  # a sketch is a value: each placement a copy
    assert unplaced.at(2 * mm, 2 * mm).placement.offset == (2.0, 2.0)


def test_placing_an_extrude_says_to_place_its_sketch():
    for place in (lambda e: e.at(1 * mm, 1 * mm), lambda e: e.on(None)):
        with pytest.raises(ModelError) as exc:
            place(Extrude(Sketch.rect(4 * mm, 2 * mm), 3 * mm))
        assert exc.value.code == "bad-feature-args"
        assert "place its sketch" in str(exc.value)
        assert "Extrude(Sketch.rect(...).at(x, y), depth)" in str(exc.value)


def test_a_feature_where_a_frame_is_needed_is_named_by_its_type():
    class OnFeature(Part):
        def build(self):
            self.base = Box(20 * mm, 20 * mm, 10 * mm)
            self.cap = Box(2 * mm, 2 * mm, 2 * mm).on(self.base)

    with pytest.raises(ModelError) as exc:
        OnFeature().record()
    assert exc.value.code == "bad-feature-args"
    assert str(exc.value).endswith("got a Box")
    assert "object at 0x" not in str(exc.value)
