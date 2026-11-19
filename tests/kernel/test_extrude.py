"""`Extrude` evaluated, add and cut (M2a Task 3; spec §3.4, §5.2): the M2
frames table, pockets, through cuts, a cut's `start`, and the errors."""
import math

import pytest

from aicad import Box, Cylinder, Extrude, Holes, Part, Sketch, deg, mm
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import evaluate
from aicad.kernel.feature_apply import _is_derived
from aicad.kernel.faces import centroid, faces_of, is_planar, plane_normal, volume
from aicad.kernel.frames import Frame
from aicad.kernel.tagged import KernelOpError

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
NX, NY, NZ = (-1, 0, 0), (0, -1, 0), (0, 0, -1)


def axes(frame: Frame, n, u, v, tol=1e-9):
    assert frame.n == pytest.approx(n, abs=tol), frame
    assert frame.u == pytest.approx(u, abs=tol), frame
    assert frame.v == pytest.approx(v, abs=tol), frame


def one_face(built, ref):
    return built.faces(ref).one().face


# --- the spec §5.2 M2 frames table, default pose ------------------------------------------------------


class Post(Part):
    def build(self):
        self.post = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)


class Rod(Part):
    def build(self):
        self.rod = Extrude(Sketch.circle(5 * mm), 10 * mm)


def test_an_add_rect_extrude_has_the_box_frames():
    p = Post()
    built = evaluate(p)
    post = p.post
    rows = [
        (post.start, NZ, NX, Y), (post.end, Z, X, Y),
        (post.side["+u"], X, Y, Z), (post.side["-u"], NX, NY, Z),
        (post.side["+v"], Y, NX, Z), (post.side["-v"], NY, X, Z),
    ]
    for ref, n, u, v in rows:
        assert ref.tag in built.body.frames, ref  # nominal: an add extrude's faces are primitive faces
        axes(built.frame_of(ref), n, u, v)
    assert built.frame_of(post.start).origin == pytest.approx((0, 0, 0))
    assert built.frame_of(post.end).origin == pytest.approx((0, 0, 10))
    assert built.frame_of(post.side["+u"]).origin == pytest.approx((15, 0, 5))
    assert volume(built.body.shape) == pytest.approx(6000)
    assert len(built.faces(post.side)) == 4


def test_an_add_rect_extrude_equals_a_box():
    class B(Part):
        def build(self):
            self.post = Box(30 * mm, 20 * mm, 10 * mm)

    b, e = evaluate(B()), evaluate(Post())
    for box_role, ref in [("top", e.part.post.end), ("bottom", e.part.post.start), ("right", e.part.post.side["+u"]),
                          ("left", e.part.post.side["-u"]), ("back", e.part.post.side["+v"]),
                          ("front", e.part.post.side["-v"])]:
        fb, fe = b.frame_of(getattr(b.part.post, box_role)), e.frame_of(ref)
        for x, y in zip((fb.origin, fb.u, fb.v, fb.n), (fe.origin, fe.u, fe.v, fe.n)):
            assert x == pytest.approx(y, abs=1e-9), box_role


def test_an_add_circle_extrude_has_the_cylinder_frames():
    p = Rod()
    built = evaluate(p)
    axes(built.frame_of(p.rod.start), NZ, NX, Y)
    axes(built.frame_of(p.rod.end), Z, X, Y)
    assert len(built.faces(p.rod.side)) == 1
    assert not is_planar(one_face(built, p.rod.side))


def test_extrude_faces_are_not_derived_but_a_cuts_are():
    assert not _is_derived(Post().record().post.end.tag)
    assert not _is_derived(Post().record().post.side["+u"].tag)
    p = Pocket().record()
    for ref in (p.pocket.side["+u"], p.pocket.end, p.pocket.start):
        assert _is_derived(ref.tag)


# --- a cut ----------------------------------------------------------------------------------------------


class Pocket(Part):
    def build(self):
        self.base = Box(30 * mm, 20 * mm, 10 * mm)
        self.pocket = Extrude(Sketch.rect(10 * mm, 6 * mm).on(self.base.top), 4 * mm, cut=True)


def test_a_cut_on_a_box_top_has_the_frames_table_rows():
    p = Pocket()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(6000 - 10 * 6 * 4)
    floor = built.frame_of(p.pocket.end)
    assert p.pocket.end.tag in built.body.frames  # nominal
    axes(floor, Z, X, Y)
    assert floor.origin == pytest.approx((0, 0, 6))
    wall = p.pocket.side["+u"]
    assert wall.tag not in built.body.frames  # a derived face: centroid fallback
    frame = built.frame_of(wall)
    assert frame.n == pytest.approx(NX, abs=1e-9)
    assert frame.origin == pytest.approx((5, 0, 8))
    assert len(built.faces(p.pocket.side)) == 4


def test_a_through_cut_has_no_floor():
    class Through(Part):
        def build(self):
            self.base = Box(30 * mm, 20 * mm, 10 * mm)
            self.pocket = Extrude(Sketch.slot(12 * mm, 4 * mm).on(self.base.top), cut=True)

    p = Through()
    built = evaluate(p)
    assert len(built.faces(p.pocket.end)) == 0
    assert built.why_no_face(p.pocket.end) == "never produced (a through cut has no floor)"
    assert built.no_face_message(p.pocket.end) == (
        "through.pocket.end has no face in the result: never produced (a through cut has no floor)"
    )
    assert len(built.faces(p.pocket.side)) == 4


def test_a_cuts_start_is_never_produced():
    p = Pocket()
    built = evaluate(p)
    assert built.why_no_face(p.pocket.start) == (
        "never produced (a cut Extrude's start is its opening, which has no face)"
    )


def test_a_blind_cut_as_deep_as_the_body_goes_through():
    class Deep(Part):
        def build(self):
            self.base = Box(30 * mm, 20 * mm, 10 * mm)
            self.pocket = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.base.top), 12 * mm, cut=True)

    p = Deep()
    built = evaluate(p)
    assert "goes through" in built.why_no_face(p.pocket.end)


def test_a_cut_into_empty_space_is_no_effect_with_the_bounds_cause():
    class Miss(Part):
        def build(self):
            self.base = Box(30 * mm, 20 * mm, 10 * mm)
            self.pocket = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.base.top, offset=(100 * mm, 0 * mm)),
                                  4 * mm, cut=True)

    with pytest.raises(KernelOpError) as exc:
        evaluate(Miss())
    assert exc.value.code == "no-effect"
    assert str(exc.value).startswith("miss.pocket: cut had no effect: the tool (")
    assert "does not reach the body" in str(exc.value)


def test_a_cut_with_no_body_is_needs_body():
    class Nothing(Part):
        def build(self):
            self.pocket = Extrude(Sketch.rect(4 * mm, 4 * mm), 4 * mm, cut=True)

    with pytest.raises(ModelError) as exc:
        evaluate(Nothing())
    assert exc.value.code == "needs-body"
    assert str(exc.value).startswith("nothing.pocket: ")


def test_every_sketch_kind_cuts_with_every_side_tagged():
    class Kinds(Part):
        def build(self):
            self.base = Box(60 * mm, 40 * mm, 10 * mm)
            top = self.base.top
            self.a = Extrude(Sketch.rect(6 * mm, 4 * mm).on(top, offset=(-20 * mm, 10 * mm)), 3 * mm, cut=True)
            self.b = Extrude(Sketch.circle(2 * mm).on(top, offset=(-10 * mm, 10 * mm)), 3 * mm, cut=True)
            self.c = Extrude(Sketch.slot(8 * mm, 3 * mm).on(top, offset=(5 * mm, 10 * mm)), cut=True)
            self.d = Extrude(Sketch.polygon(6, across_flats=5 * mm).on(top, offset=(-15 * mm, -10 * mm)), 3 * mm,
                             cut=True)
            self.e = Extrude(Sketch.d_shape(6 * mm, 4.5 * mm).on(top, offset=(0 * mm, -10 * mm)), 3 * mm, cut=True)
            self.f = Extrude(Sketch.polygon(points=[(0 * mm, 0 * mm), (6 * mm, 0 * mm), (0 * mm, 4 * mm)])
                             .on(top, offset=(15 * mm, -10 * mm)), 3 * mm, cut=True)

    p = Kinds()
    built = evaluate(p)
    for feature in (p.a, p.c, p.d, p.e, p.f):
        for key in feature.sketch.keys:
            assert len(built.faces(feature.side[key])) == 1, (feature, key)
    assert len(built.faces(p.b.side)) == 1
    assert all(face_tags for face_tags in built.body.table.faces.values())  # every face is named


# --- a cut's and a hole's start: the ceiling under an overhang (Task 1 carry-overs) --------------------


class Overhung(Part):
    def build(self):
        self.base = Box(30 * mm, 30 * mm, 10 * mm)
        self.boss = Box(4 * mm, 4 * mm, 3 * mm).on(self.base.top, offset=(2 * mm, 0 * mm))
        self.pocket = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.base.top), 3 * mm, cut=True)
        # hanging from the ceiling into the pocket, at x = 1 (the ceiling frame's u is -x)
        self.stub = Box(1 * mm, 1 * mm, 1 * mm).on(self.pocket.start, offset=(-1 * mm, 0 * mm))


def test_a_feature_on_a_cuts_start_under_an_overhang_builds():
    p = Overhung()
    built = evaluate(p)
    frame = built.frame_of(p.pocket.start)
    assert frame.origin == pytest.approx((0, 0, 10))
    axes(frame, NZ, NX, Y)
    stub_end = built.frame_of(p.stub.top)
    assert stub_end.n == pytest.approx(NZ)
    assert stub_end.origin == pytest.approx((1, 0, 9))


class HoleOverhung(Part):
    def build(self):
        self.base = Box(30 * mm, 30 * mm, 10 * mm)
        self.boss = Box(4 * mm, 4 * mm, 3 * mm).on(self.base.top, offset=(2 * mm, 0 * mm))
        self.hole = Holes(3 * mm, 4 * mm, at=[(1 * mm, 0 * mm)]).through(self.base.top)
        self.stub = Cylinder(0.3 * mm, 1 * mm).on(self.hole.start, offset=(-1 * mm, 0 * mm))


def test_a_feature_on_a_holes_start_under_an_overhang_builds():
    p = HoleOverhung()
    built = evaluate(p)
    frame = built.frame_of(p.hole.start)
    axes(frame, NZ, NX, Y)
    assert built.frame_of(p.stub.top).origin == pytest.approx((1, 0, 9))


def test_a_clear_holes_start_is_never_produced():
    class Clear(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 10 * mm)
            self.hole = Holes(3 * mm).through(self.base.top)

    p = Clear()
    built = evaluate(p)
    assert built.why_no_face(p.hole.start) == "never produced (a hole's start is its opening, which has no face)"


# --- an add placed on a face: its start fused away -------------------------------------------------------


def test_a_placed_add_extrudes_start_is_merged_and_suggests_end():
    class Stack(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 10 * mm)
            self.post = Extrude(Sketch.circle(3 * mm).on(self.base.top), 5 * mm)

    p = Stack()
    built = evaluate(p)
    assert built.why_no_face(p.post.start) == (
        "it was merged into stack.base when the feature was placed; did you mean stack.post.end?"
    )


def test_a_polygon_extrudes_sides_face_along_their_edge_normals():
    class Hex(Part):
        def build(self):
            self.hex = Extrude(Sketch.polygon(6, across_flats=10 * mm), 4 * mm)

    p = Hex()
    built = evaluate(p)
    for i in range(6):
        a = math.radians(60 * i)
        face = one_face(built, p.hex.side[i])
        assert plane_normal(face) == pytest.approx((math.cos(a), math.sin(a), 0), abs=1e-9)
        assert math.hypot(*centroid(face)[:2]) == pytest.approx(5.0)
    assert len(faces_of(built.body.shape)) == 8


def test_a_turned_sketch_turns_its_keys():
    class Turned(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 10 * mm)
            self.slot = Extrude(Sketch.slot(10 * mm, 4 * mm).on(self.base.top, turn=90 * deg), 3 * mm, cut=True)

    p = Turned()
    built = evaluate(p)
    # turned 90deg: the sketch's u is +y and its v is -x. The +u end is the half cylinder about (0, 3), its
    # centroid 2r/pi beyond the axis; the +v flat faces -x from the solid, into the slot: +x.
    r = 2.0
    assert centroid(one_face(built, p.slot.side["+u"])) == pytest.approx((0, 3 + 2 * r / math.pi, 8.5), abs=1e-6)
    assert centroid(one_face(built, p.slot.side["-u"])) == pytest.approx((0, -3 - 2 * r / math.pi, 8.5), abs=1e-6)
    assert plane_normal(one_face(built, p.slot.side["+v"])) == pytest.approx((1, 0, 0), abs=1e-9)
    assert centroid(one_face(built, p.slot.side["+v"])) == pytest.approx((-2, 0, 8.5), abs=1e-6)
