"""Feature placement evaluated (M2a Task 3; spec §3.3): `.at()`, and
`.on(ref, offset, lift, turn)` on faces, datums, datum patterns and
origins, for sketches and the placed primitives."""
import math

import pytest

from aicad import Box, Cylinder, Datum, Extrude, Part, Sketch, deg, mm
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds, centroid, plane_normal
from aicad.kernel.tagged import KernelOpError


def face(built, ref):
    return built.faces(ref).one().face


def test_at_puts_a_boxs_bottom_centre_there():
    class At(Part):
        def build(self):
            self.block = Box(4 * mm, 6 * mm, 2 * mm).at(10 * mm, 5 * mm, 3 * mm)

    p = At()
    built = evaluate(p)
    assert centroid(face(built, p.block.bottom)) == pytest.approx((10, 5, 3))
    assert built.frame_of(p.block.bottom).origin == pytest.approx((10, 5, 3))


def test_at_puts_an_extrudes_start_centre_there():
    class At(Part):
        def build(self):
            self.post = Extrude(Sketch.circle(2 * mm).at(10 * mm, 5 * mm, 3 * mm), 4 * mm)

    p = At()
    built = evaluate(p)
    assert built.frame_of(p.post.start).origin == pytest.approx((10, 5, 3))
    assert built.frame_of(p.post.end).origin == pytest.approx((10, 5, 7))


def test_at_with_a_turn_turns_a_rect():
    class Turned(Part):
        def build(self):
            self.bar = Extrude(Sketch.rect(30 * mm, 10 * mm).at(0 * mm, 0 * mm, turn=90 * deg), 5 * mm)

    p = Turned()
    built = evaluate(p)
    assert plane_normal(face(built, p.bar.side["+u"])) == pytest.approx((0, 1, 0), abs=1e-9)
    x0, y0, z0, x1, y1, z1 = bounds(built.body.shape)
    assert (x1 - x0, y1 - y0, z1 - z0) == pytest.approx((10, 30, 5), abs=1e-6)


def test_a_box_at_with_a_turn_turns_too():
    class Turned(Part):
        def build(self):
            self.bar = Box(30 * mm, 10 * mm, 5 * mm).at(0 * mm, 0 * mm, turn=90 * deg)

    built = evaluate(Turned())
    x0, y0, z0, x1, y1, z1 = bounds(built.body.shape)
    assert (x1 - x0, y1 - y0, z1 - z0) == pytest.approx((10, 30, 5), abs=1e-6)
    assert (x0 + x1, y0 + y1) == pytest.approx((0, 0), abs=1e-6)


def _lifted(lift):
    class Lifted(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 10 * mm)
            self.post = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.base.top, offset=(5 * mm, 0 * mm), lift=lift),
                                3 * mm)

    return Lifted()


def test_a_lift_that_floats_off_the_body_is_invalid_solid():
    with pytest.raises(KernelOpError) as exc:
        evaluate(_lifted(2 * mm))
    assert exc.value.code == "invalid-solid"
    assert "does not touch the body" in str(exc.value)


def test_with_no_lift_it_fuses():
    p = _lifted(0 * mm)
    built = evaluate(p)
    assert built.frame_of(p.post.end).origin == pytest.approx((5, 0, 13))


def test_a_negative_lift_sinks_into_the_face():
    p = _lifted(-1 * mm)
    built = evaluate(p)
    assert built.frame_of(p.post.end).origin == pytest.approx((5, 0, 12))


def test_on_a_datum_offset_of_the_origin():
    class OnDatum(Part):
        def build(self):
            self.level = Datum.offset(self.origin, 10 * mm)
            self.post = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.level), 3 * mm)

    p = OnDatum()
    built = evaluate(p)
    assert built.frame_of(p.post.start).origin == pytest.approx((0, 0, 10))


def test_on_a_datum_pattern_instance_uses_that_datum():
    class OnLevel(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [5 * mm, 15 * mm, 25 * mm])
            self.post = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.levels[1]), 3 * mm)
            self.block = Box(2 * mm, 2 * mm, 2 * mm).on(self.levels[2], offset=(10 * mm, 0 * mm))

    p = OnLevel()
    with pytest.raises(KernelOpError):  # two separate solids
        evaluate(p)

    class OnLevelOnly(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [5 * mm, 15 * mm, 25 * mm])
            self.post = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.levels[1]), 3 * mm)

    q = OnLevelOnly()
    built = evaluate(q)
    assert built.frame_of(q.post.start).origin == pytest.approx((0, 0, 15))


def test_a_whole_datum_pattern_is_bad_feature_args():
    from aicad.core.graph import ModelError

    class OnAll(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [5 * mm, 15 * mm])
            self.post = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.levels), 3 * mm)

    with pytest.raises(ModelError) as exc:
        OnAll().record()
    assert exc.value.code == "bad-feature-args"
    assert "use levels[i]" in str(exc.value)


def test_on_the_origin_is_the_default_pose():
    class OnOrigin(Part):
        def build(self):
            self.post = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.origin, lift=2 * mm), 3 * mm)

    p = OnOrigin()
    assert evaluate(p).frame_of(p.post.start).origin == pytest.approx((0, 0, 2))


def test_on_a_datum_on_a_side_face():
    class Side(Part):
        def build(self):
            self.base = Box(30 * mm, 20 * mm, 10 * mm)
            self.plane = Datum.offset(self.base.right, 0 * mm)
            self.lug = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.plane), 5 * mm)

    p = Side()
    built = evaluate(p)
    end = built.frame_of(p.lug.end)
    assert end.n == pytest.approx((1, 0, 0), abs=1e-9)
    assert end.origin == pytest.approx((20, 0, 5))


def test_on_a_cylinders_side_is_not_planar():
    class Peg(Part):
        def build(self):
            self.body = Cylinder(5 * mm, 20 * mm)
            self.knob = Extrude(Sketch.rect(2 * mm, 2 * mm).on(self.body.side), 2 * mm)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Peg())
    assert exc.value.code == "not-planar"
    assert str(exc.value) == "peg.knob: peg.body.side is curved; this needs a flat face"


def test_a_turn_on_a_face_is_counterclockwise_seen_from_its_n():
    class Turned(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 10 * mm)
            self.post = Extrude(Sketch.rect(6 * mm, 4 * mm).on(self.base.top, turn=30 * deg), 3 * mm)

    p = Turned()
    built = evaluate(p)
    a = math.radians(30)
    assert plane_normal(face(built, p.post.side["+u"])) == pytest.approx((math.cos(a), math.sin(a), 0), abs=1e-9)


def test_a_turn_on_a_downward_face_follows_that_faces_n():
    """On a bottom face (n -z, u -x), +30deg is counterclockwise seen from
    below: the +u side (-x at 0deg) turns towards the face's v (+y)."""
    class Under(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 10 * mm).at(0 * mm, 0 * mm, 10 * mm)
            self.post = Extrude(Sketch.rect(6 * mm, 4 * mm).on(self.base.bottom, turn=30 * deg), 3 * mm)

    p = Under()
    built = evaluate(p)
    a = math.radians(30)
    assert plane_normal(face(built, p.post.side["+u"])) == pytest.approx((-math.cos(a), math.sin(a), 0), abs=1e-9)
    assert built.frame_of(p.post.end).origin == pytest.approx((0, 0, 7))


def test_offset_is_applied_before_the_turn():
    class Offset(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 10 * mm)
            self.post = Extrude(Sketch.rect(6 * mm, 4 * mm).on(self.base.top, offset=(10 * mm, 0 * mm),
                                                                turn=90 * deg), 3 * mm)

    p = Offset()
    assert evaluate(p).frame_of(p.post.end).origin == pytest.approx((10, 0, 13))


def test_existing_on_face_offset_keeps_its_meaning():
    class Old(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 10 * mm)
            self.cap = Box(4 * mm, 4 * mm, 4 * mm).on(self.base.front, offset=(5 * mm, 2 * mm))
            self.peg = Cylinder(1 * mm, 3 * mm).on(self.base.top, offset=(-5 * mm, 5 * mm))

    p = Old()
    built = evaluate(p)
    # base.front: n -y, u +x, v +z, centre (0, -20, 5)
    assert built.frame_of(p.cap.top).origin == pytest.approx((5, -24, 7))
    assert built.frame_of(p.peg.top).origin == pytest.approx((-5, 5, 13))
