"""Nominal against current normals (M2b Task 6; the M2a carry-over, spec
§3.4 "Scoped world selectors" and §5.2): with `Draft`, a face's current
plane can differ from the nominal frame its role was given, so each test
here says which normal the consumer reads, and shows it reads that one
and not the other.

- a scoped selector reads the normal recorded when its feature was
  applied (`record_roles`), never the current one;
- a partially drafted tag keeps its nominal frame; a placement or datum
  on it needs one face and is `reference-cardinality`;
- a fully drafted tag has no nominal frame: a placement or datum on it
  reads its current plane (the centroid frame, spec §5.2);
- a datum taken before the draft is frozen and does not tilt.

Expected values are written here (vector arithmetic, each face's normal
measured from its own vertices), never from `frames.*` or `evaluate._*`."""
import math

import pytest
from OCP.BRep import BRep_Tool

from aicad import Box, Datum, Draft, Extrude, Part, Sketch, Split, deg, mm
from aicad.cache import BuildCache
from aicad.kernel.evaluate import evaluate
from aicad.kernel.feature_apply import _is_tilted
from aicad.kernel.faces import vertices_of
from aicad.refs.faceset import ReferenceDiagnostic
from aicad.refs.tags import Tag

X, Z = (1.0, 0.0, 0.0), (0.0, 0.0, 1.0)


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a))
    return tuple(c / n for c in a)


def angle_between(a, b):
    return math.degrees(math.atan2(math.sqrt(dot(cross(a, b), cross(a, b))), dot(a, b)))


def points(shape):
    return [(p.X(), p.Y(), p.Z()) for p in (BRep_Tool.Pnt_s(v) for v in vertices_of(shape))]


def mean(pts):
    return tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))


def measured_normal(face, body):
    """`face`'s unit normal from its vertices, facing away from the convex
    `body`'s centre."""
    pts = points(face)
    c = unit(cross(sub(pts[1], pts[0]), sub(pts[2], pts[0])))
    if abs(dot(c, c) - 1) > 1e-9:
        raise AssertionError("degenerate face")
    return c if dot(sub(pts[0], mean(points(body))), c) > 0 else tuple(-x for x in c)


C30, S30 = math.cos(math.radians(30)), math.sin(math.radians(30))


class Leaning(Part):
    """A 30 x 20 x 10 rect extrude, its whole side[+u] drafted 30deg about
    the start plane: its current normal is (cos 30, 0, sin 30)."""

    def build(self):
        self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
        self.before()
        self.draft = Draft(self.body.side["+u"], 30 * deg, neutral=self.origin)
        self.after()

    def before(self):
        pass

    def after(self):
        pass


def test_the_drafted_face_now_leans():
    """The premise: the current normal differs from the nominal +x."""
    p = Leaning()
    built = evaluate(p)
    face = built.faces(p.body.side["+u"]).one().face
    assert measured_normal(face, built.body.shape) == pytest.approx((C30, 0, S30), abs=1e-9)


def test_a_selector_reads_the_nominal_normal_not_the_current_one():
    """Reads: the normals recorded when `body` was applied (+x, +z).
    `(1, 0, 1)` is 45deg from both, a tie: `reference-cardinality`. By the
    current normal side[+u] would have been 15deg away, a clear pick."""
    class Tie(Leaning):
        def after(self):
            self.boss = Box(2 * mm, 2 * mm, 2 * mm).on(self.body.face((1, 0, 1)))

    with pytest.raises(ReferenceDiagnostic) as info:
        evaluate(Tie())
    assert info.value.code == "reference-cardinality"
    assert "two roles point equally close to" in info.value.message
    assert "side[+u] (+x)" in info.value.message and "end (+z)" in info.value.message
    diagonal = unit((1, 0, 1))
    assert angle_between((C30, 0, S30), diagonal) == pytest.approx(15, abs=1e-9)
    assert angle_between(X, diagonal) == pytest.approx(45, abs=1e-9)
    assert angle_between(Z, diagonal) == pytest.approx(45, abs=1e-9)


def test_a_selector_keeps_its_role_and_places_on_the_tilted_face():
    """Reads: the nominal +x to choose the role (side[+u]); the placement
    then reads that face's current plane, as it has no nominal frame."""
    class OnIt(Leaning):
        def after(self):
            self.boss = Box(2 * mm, 2 * mm, 2 * mm).on(self.body.face("+x"))

    p = OnIt()
    built = evaluate(p)
    assert built.selected(p.body.face("+x")).tag == Tag(p.body, "side", key="+u")
    face = built.faces(p.body.side["+u"]).one().face
    frame = built.frame_of(p.body.face("+x"))
    body_before_boss = built.faces(p.draft.faces).one().face
    assert body_before_boss.IsSame(face)
    n = measured_normal(face, built.body.shape)
    assert frame.n == pytest.approx(n, abs=1e-9) and n == pytest.approx((C30, 0, S30), abs=1e-9)
    # the drafted face is a 20 x 10/cos30 rectangle: its centroid is its vertices' mean
    assert frame.origin == pytest.approx(mean(points(face)), abs=1e-9)


def test_a_single_drafted_face_selector_gives_its_tilted_normal():
    """Reads: the normal recorded when the draft was applied, its face's
    current (tilted) plane: `draft.face("+x")` is `draft.faces`, 30deg off +x."""
    p = Leaning()
    built = evaluate(p)
    assert built.selected(p.draft.face("+x")).tag == Tag(p.draft, "faces")
    assert built.roles[(p.draft, None)][("faces", None)] == pytest.approx((C30, 0, S30), abs=1e-9)


class Post(Part):
    def build(self):
        self.stock = Extrude(Sketch.rect(40 * mm, 40 * mm), 1600 * mm)
        self.knee = Datum.offset(self.origin, 150 * mm)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, 2 * deg, neutral=self.knee)
        self.after()

    def after(self):
        pass


def test_the_posts_draft_selector_points_at_the_source():
    """The post's draft tilted two faces, so its one role has several
    normals: `post.draft.face("+x")` selects nothing and says where to
    select instead."""
    p = Post()
    built = evaluate(p)
    with pytest.raises(ReferenceDiagnostic) as info:
        built.faces(p.draft.face("+x"))
    assert info.value.code == "reference-cardinality"
    assert "faces: several normals" in info.value.message
    assert info.value.message.endswith(
        'select on post.stock (post.stock.face("+x")) or a piece (post.split.below(post.stock.face("+x")))')
    # and the advice works
    piece = built.faces(p.split.below(p.stock.face("+x"))).one()
    assert piece == built.faces(p.split.below(p.stock.side["+u"])).one()


def test_a_partially_drafted_tag_keeps_its_nominal_frame():
    """Reads: the nominal frame (inspect shows it over the tag's 2 faces:
    n +x at x = 20). The upper piece still lies in it."""
    from aicad.kernel.query import ref_detail

    p = Post()
    built = evaluate(p)
    detail = ref_detail(built, p.stock.side["+u"])
    assert detail["faces"] == 2
    assert detail["frame"]["n"] == pytest.approx([1.0, 0.0, 0.0], abs=1e-12)
    assert detail["frame"]["origin"][0]["value"] == pytest.approx(20, abs=1e-12)
    assert not _is_tilted(built.body, Tag(p.stock, "side", key="+u"))


def test_a_datum_on_a_partially_drafted_tag_needs_one_face():
    class OnPartial(Post):
        def after(self):
            self.plane = Datum.offset(self.stock.side["+u"], 0 * mm)

    with pytest.raises(ReferenceDiagnostic) as info:
        evaluate(OnPartial())
    assert info.value.code == "reference-cardinality"
    assert "expected 1 face, got 2" in info.value.message


def test_a_datum_on_a_fully_drafted_tag_reads_its_current_plane():
    """Reads: the current plane (no nominal frame is left), not the old
    nominal +x at x = 15."""
    class OnWhole(Leaning):
        def after(self):
            self.plane = Datum.offset(self.body.side["+u"], 0 * mm)

    p = OnWhole()
    built = evaluate(p)
    frame = built.frame_of(p.plane)
    assert frame.n == pytest.approx((C30, 0, S30), abs=1e-9)
    assert angle_between(frame.n, X) == pytest.approx(30, abs=1e-7)
    face = built.faces(p.body.side["+u"]).one().face
    assert abs(dot(sub(frame.origin, points(face)[0]), frame.n)) < 1e-9


def test_a_datum_taken_before_the_draft_is_frozen():
    """Reads: the frame the datum froze when recorded (n +x at x = 15);
    the draft after it does not tilt it."""
    class Frozen(Leaning):
        def before(self):
            self.plane = Datum.offset(self.body.side["+u"], 0 * mm)

    p = Frozen()
    built = evaluate(p)
    frame = built.frame_of(p.plane)
    assert frame.n == pytest.approx(X, abs=1e-12)
    assert frame.origin[0] == pytest.approx(15, abs=1e-12)


@pytest.mark.parametrize("cls", [Post, Leaning], ids=["partial", "whole"])
def test_the_cache_round_trip_keeps_frames_and_tilted_tags(cls):
    from aicad import build

    cache = BuildCache(None)
    first = build(cls(), cache=cache)
    second = build(cls(), cache=cache)
    assert first.ok and second.ok, (str(first), str(second))
    assert second.cache["hits"] == [first.built.part.path]
    a, b = first.built.local_body, second.built.local_body
    by_path = {str(t): f for t, f in a.frames.items()}
    assert {str(t) for t in b.frames} == set(by_path)
    for tag, frame in b.frames.items():
        assert frame.n == pytest.approx(by_path[str(tag)].n, abs=1e-12)
        assert frame.origin == pytest.approx(by_path[str(tag)].origin, abs=1e-12)
    tilted_a = {str(t): _is_tilted(a, t) for t in a.table.all_tags()}
    tilted_b = {str(t): _is_tilted(b, t) for t in b.table.all_tags()}
    assert tilted_a == tilted_b
    # a primitive tag is tilted only when the draft took all of it
    primitive = {k for k in tilted_b if k.startswith(("post.stock", "leaning.body"))}
    assert {k for k in primitive if tilted_b[k]} == ({"leaning.body.side[+u]"} if cls is Leaning else set())
