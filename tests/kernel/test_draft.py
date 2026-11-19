"""`Draft` through the DSL (M2b Task 6, spec §3.4, the §8.8 `Draft` row):
the post's tapered foot, an angle sweep in both signs, a face above the
neutral plane, a whole tag tilted, an oblique face, the errors (each
naming the face at fault), a turned part, a consumed drafted piece, the
M0 scenarios on a drafted face, and a 40-face guard.

Every expected value is computed here, never from `faceops`, `explain`,
`frames`, `sweeps` or `evaluate._*` helpers (the M2a review, finding 6):
volumes from the closed-form taper of a post foot, normals from
Rodrigues' formula and from each face's own vertices (`measured_normal`:
a plane through three of them, facing away from the body's centre, never
the kernel's `plane_normal`), extents from vertices."""
import math
import time

import pytest
from OCP.BRep import BRep_Tool

from aicad import (
    Assembly, Box, Cylinder, Datum, Draft, Extrude, Fillet, Holes, Length, Part, Shell, Sketch, Split, deg, mm,
)
from aicad.kernel.evaluate import evaluate
from aicad.kernel.feature_apply import _is_tilted
from aicad.kernel.faces import area, edges_of, faces_of, is_valid, solids_of, vertices_of, volume
from aicad.kernel.tagged import KernelOpError
from aicad.refs.faceset import ReferenceDiagnostic
from aicad.refs.tags import Tag
from tests.kernel.invariants import assert_all_faces_tagged

X, Y, Z = (1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)


# --- arithmetic and oracles, written here ----------------------------------------------------------


def dot(a, b):
    return sum(x * y for x, y in zip(a, b))


def sub(a, b):
    return tuple(x - y for x, y in zip(a, b))


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def unit(a):
    n = math.sqrt(dot(a, a))
    return tuple(c / n for c in a)


def rodrigues(v, k, deg_):
    """`v` turned `deg_` degrees right-handed about the unit axis `k`."""
    c, s = math.cos(math.radians(deg_)), math.sin(math.radians(deg_))
    kv, kxv = dot(k, v), cross(k, v)
    return tuple(v[i] * c + kxv[i] * s + k[i] * kv * (1 - c) for i in range(3))


def points(shape):
    out = []
    for v in vertices_of(shape):
        p = BRep_Tool.Pnt_s(v)
        out.append((p.X(), p.Y(), p.Z()))
    return out


def centre(shape):
    """The mean of a convex body's vertices: a point inside it."""
    pts = points(shape)
    return tuple(sum(p[i] for p in pts) / len(pts) for i in range(3))


def measured_normal(face, body):
    """The unit normal of planar `face` from three of its vertices (the
    pair spanning the largest cross product), facing away from the centre
    of the convex `body`: the test's own measurement."""
    pts = points(face)
    best = (0.0, None)
    for i in range(1, len(pts)):
        for j in range(i + 1, len(pts)):
            c = cross(sub(pts[i], pts[0]), sub(pts[j], pts[0]))
            size = math.sqrt(dot(c, c))
            if size > best[0]:
                best = (size, c)
    n = unit(best[1])
    for p in pts:  # every vertex in the plane
        assert abs(dot(sub(p, pts[0]), n)) < 1e-7
    return n if dot(sub(pts[0], centre(body)), n) > 0 else tuple(-c for c in n)


def angle_between(a, b):
    return math.degrees(math.atan2(math.sqrt(dot(cross(a, b), cross(a, b))), dot(a, b)))


def span(face, axis):
    values = [dot(p, axis) for p in points(face)]
    return min(values), max(values)


def foot(a_deg):
    """The closed form of a 40 x 40 x 1600 post whose two adjacent sides
    are drafted `a_deg` over the 150mm foot: two wedges less their overlap."""
    t = math.tan(math.radians(a_deg))
    return 2560000 - (40 * 150**2 * t - 150**3 * t**2 / 3)


def error_of(part) -> KernelOpError:
    with pytest.raises(KernelOpError) as info:
        evaluate(part)
    return info.value


# --- the post ---------------------------------------------------------------------------------------


class Post(Part):
    """The bookshelf's post (spec §3.8): 40 x 40 x 1600, its +u and +v
    sides split at the 150mm knee and the pieces below drafted."""

    taper = 2.0

    def build(self):
        self.stock = Extrude(Sketch.rect(40 * mm, 40 * mm), 1600 * mm)
        self.knee = Datum.offset(self.origin, 150 * mm)
        self.split = Split([self.stock.side["+u"], self.stock.side["+v"]], at=self.knee)
        self.draft = Draft(self.split.below, self.taper * deg, neutral=self.knee)
        self.more()

    def more(self):
        pass


def test_the_post_foot_tapers_its_two_inner_faces():
    p = Post()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape) and len(solids_of(body.shape)) == 1
    assert_all_faces_tagged(body)
    assert foot(2) == pytest.approx(2529943.200, abs=1e-3)
    assert volume(body.shape) == pytest.approx(foot(2), rel=1e-7)
    floor = built.faces(p.stock.start).one().face
    t = math.tan(math.radians(2))
    for axis in (X, Y):
        lo, hi = span(floor, axis)
        assert lo == pytest.approx(-20, abs=1e-6)
        assert hi == pytest.approx(-20 + 40 - 150 * t, abs=1e-6) and hi == pytest.approx(14.76188, abs=1e-5)
    # each below piece: its source's nominal n turned 2deg about the knee line, toward the material
    for key, n, line in (("+u", X, Y), ("+v", Y, (-1.0, 0.0, 0.0))):
        expected = rodrigues(n, line, 2)
        piece = built.faces(p.split.below(p.stock.side[key])).one().face
        assert measured_normal(piece, body.shape) == pytest.approx(expected, abs=1e-9)
    assert rodrigues(X, Y, 2) == pytest.approx((math.cos(math.radians(2)), 0, -math.sin(math.radians(2))), abs=1e-15)
    assert rodrigues(Y, (-1.0, 0.0, 0.0), 2) == pytest.approx((0, math.cos(math.radians(2)), -math.sin(math.radians(2))),
                                                              abs=1e-15)
    # the upper pieces stay where they were
    for key, axis in (("+u", X), ("+v", Y)):
        upper = built.faces(p.split.above(p.stock.side[key])).one().face
        assert span(upper, axis) == pytest.approx((20, 20), abs=1e-9)


def test_the_post_keeps_every_tag_and_the_partial_tags_frame():
    p = Post()
    built = evaluate(p)
    body = built.body
    assert len(built.faces(p.draft.faces)) == 2
    assert set(built.faces(p.draft.faces)) == set(built.faces(p.split.below))
    for role in (p.stock.start, p.stock.end, p.stock.side["-u"], p.stock.side["-v"], p.split.above):
        assert len(built.faces(role)) >= 1
    for key in ("+u", "+v"):
        assert len(built.faces(p.stock.side[key])) == 2
    frame = body.frames[Tag(p.stock, "side", key="+u")]  # nominal: still +x at x = 20
    assert frame.n == pytest.approx(X, abs=1e-12)
    assert frame.origin[0] == pytest.approx(20, abs=1e-12)
    assert not _is_tilted(body, Tag(p.stock, "side", key="+u"))
    for key in built.faces(p.draft.faces):  # drafted faces keep every tag and gain draft.faces
        tags = body.table.faces[key]
        assert Tag(p.draft, "faces") in tags
        assert any(t.feature is p.stock for t in tags) and any(t.feature is p.split for t in tags)


@pytest.mark.parametrize("a", [0.5, 1.0, 2.0, 5.0, 10.0, -0.5, -1.0, -2.0, -5.0, -10.0])
def test_the_angle_sweep_moves_the_volume_with_its_sign(a):
    class Swept(Post):
        taper = a

    built = evaluate(Swept())
    v = volume(built.body.shape)
    assert is_valid(built.body.shape)
    assert (v < 2560000) if a > 0 else (v > 2560000)
    assert v == pytest.approx(foot(a), rel=1e-7)


# --- one face ---------------------------------------------------------------------------------------


class Block(Part):
    """The 30 x 20 x 10 rect extrude."""

    def build(self):
        self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm)
        self.more()

    def more(self):
        pass


def test_a_piece_above_the_neutral_plane_narrows_upward():
    class Above(Block):
        def more(self):
            self.cut_at = Datum.offset(self.origin, 4 * mm)
            self.split = Split(self.body.side["+u"], at=self.cut_at)
            self.draft = Draft(self.split.above(self.body.side["+u"]), 2 * deg, neutral=self.cut_at)

    p = Above()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    end = built.faces(p.body.end).one().face
    assert span(end, X) == pytest.approx((-15, 15 - 6 * math.tan(math.radians(2))), abs=1e-9)
    below = built.faces(p.split.below(p.body.side["+u"])).one().face
    assert span(below, X) == pytest.approx((15, 15), abs=1e-12)
    assert volume(built.body.shape) == pytest.approx(6000 - 20 * 36 / 2 * math.tan(math.radians(2)), rel=1e-9)


class Tilted(Block):
    """side[+u] drafted 3deg about the bottom (z = 0)."""

    def more(self):
        self.floor = Datum.offset(self.origin, 0 * mm)
        self.draft = Draft(self.body.side["+u"], 3 * deg, neutral=self.floor)
        self.after()

    def after(self):
        pass


def test_a_whole_side_drafted_about_its_bottom_edge():
    class Read(Tilted):
        def after(self):
            self.plane = Datum.offset(self.body.side["+u"], 0 * mm)

    p = Read()
    built = evaluate(p)
    body = built.body
    assert is_valid(body.shape)
    t = math.tan(math.radians(3))
    top = built.faces(p.body.end).one().face
    assert span(top, X) == pytest.approx((-15, 15 - 10 * t), abs=1e-9)
    tag = Tag(p.body, "side", key="+u")
    assert tag not in body.frames
    assert _is_tilted(body, tag)
    assert not _is_tilted(body, Tag(p.body, "end"))
    face = built.faces(p.body.side["+u"]).one().face
    n = measured_normal(face, body.shape)
    assert n == pytest.approx((math.cos(math.radians(3)), 0, math.sin(math.radians(3))), abs=1e-9)
    frame = built.frame_of(p.plane)
    assert frame.n == pytest.approx(n, abs=1e-9)
    assert abs(dot(sub(frame.origin, points(face)[0]), n)) < 1e-9  # its origin on the face


def test_an_oblique_face_is_set_to_the_angle_from_the_pull_direction():
    """A +5deg tapered rect's side[+u] drafted +2deg about its start plane
    ends at 2deg from the pull direction (+z), not 7deg: the angle is set,
    not added (M2 decision, 2026-09-29)."""
    class Oblique(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm, taper=5 * deg)
            self.draft = Draft(self.body.side["+u"], 2 * deg, neutral=self.origin)

    p = Oblique()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    face = built.faces(p.body.side["+u"]).one().face
    n = measured_normal(face, built.body.shape)
    assert angle_between(n, X) == pytest.approx(2, abs=1e-7)
    assert n == pytest.approx((math.cos(math.radians(2)), 0, math.sin(math.radians(2))), abs=1e-9)


def test_two_faces_drafted_to_2deg_have_their_own_normals():
    class Two(Block):
        def more(self):
            self.draft = Draft([self.body.side["+u"], self.body.side["-v"]], 2 * deg, neutral=self.origin)

    p = Two()
    built = evaluate(p)
    c, s = math.cos(math.radians(2)), math.sin(math.radians(2))
    for key, n in (("+u", (c, 0, s)), ("-v", (0, -c, s))):
        face = built.faces(p.body.side[key]).one().face
        assert measured_normal(face, built.body.shape) == pytest.approx(n, abs=1e-9)
    assert len(built.faces(p.draft.faces)) == 2


# --- errors -----------------------------------------------------------------------------------------


def test_a_face_parallel_to_the_neutral_plane_is_feature_failed():
    class Flat(Block):
        def more(self):
            self.draft = Draft(self.body.end, 2 * deg, neutral=self.origin)

    err = error_of(Flat())
    assert err.code == "feature-failed"
    assert err.path == "flat.draft"
    assert err.message == ("flat.body.end is parallel to the neutral plane flat.origin, so it has no line to "
                           "tilt about")


def test_the_face_at_fault_is_named_not_the_first():
    class Flat(Block):
        def more(self):
            self.draft = Draft([self.body.side["+u"], self.body.end], 2 * deg, neutral=self.origin)

    err = error_of(Flat())
    assert err.code == "feature-failed"
    assert err.message.startswith("flat.body.end is parallel to the neutral plane")


def test_a_face_the_neutral_plane_crosses_is_feature_failed():
    class Crossed(Block):
        def more(self):
            self.mid = Datum.offset(self.origin, 5 * mm)
            self.draft = Draft(self.body.side["+u"], 2 * deg, neutral=self.mid)

    err = error_of(Crossed())
    assert err.code == "feature-failed"
    assert err.message == ("crossed.mid crosses crossed.body.side[+u]; a draft narrows away from the neutral plane "
                           "on both sides, which one face cannot do: Split it at crossed.mid first and draft the "
                           "pieces")


def test_an_angle_the_neighbours_cannot_follow_names_the_face_and_its_neighbour():
    """side[+u] drafted 75deg about the top: at the bottom it would reach
    x = 15 - 10 tan 75deg = -22.3, past the -u side at -15, so the start
    face would shrink past zero (60deg and 70deg build: -2.3, -12.5)."""
    class Steep(Block):
        a = 75

        def more(self):
            self.top = Datum.offset(self.origin, 10 * mm)
            self.draft = Draft(self.body.side["+u"], self.a * deg, neutral=self.top)

    err = error_of(Steep())
    assert err.code == "feature-failed"
    assert err.message == ("draft 75deg failed: steep.body.side[+u] cannot tilt 75deg; its neighbour steep.body.start "
                           "would have to shrink past zero")

    class Sixty(Steep):
        a = 60

    built = evaluate(Sixty())
    assert volume(built.body.shape) == pytest.approx(6000 - 20 * 50 * math.tan(math.radians(60)), rel=1e-9)


def test_a_0deg_draft_is_no_effect():
    class Zero(Block):
        def more(self):
            self.draft = Draft(self.body.side["+u"], 0 * deg, neutral=self.origin)

    err = error_of(Zero())
    assert err.code == "no-effect"
    assert err.message == "a 0deg draft changes nothing"
    assert err.path == "zero.draft"


def test_a_curved_face_is_not_planar():
    """A cylinder's side drafts about a neutral plane square to its axis (freeform round two); pulled across its
    axis it is curved across the pull, with no line to tilt about."""
    class Round(Part):
        def build(self):
            self.body = Cylinder(10 * mm, 20 * mm)
            self.across = Datum.frame(at=(0 * mm, 0 * mm, 0 * mm), normal=(1, 0, 0))
            self.draft = Draft(self.body.side, 2 * deg, neutral=self.across)

    err = error_of(Round())
    assert err.code == "not-planar"
    assert "round.body.side" in err.message and "curved across the pull" in err.message


def test_a_ref_with_no_faces_is_reference_cardinality():
    class Gone(Block):
        def more(self):
            # a 2mm strip through the block at x = 14..16: side[+u] is cut away
            self.strip = Extrude(Sketch.rect(2 * mm, 30 * mm).on(self.body.end, offset=(15 * mm, 0 * mm)), cut=True)
            self.draft = Draft(self.body.side["+u"], 2 * deg, neutral=self.origin)

    with pytest.raises(ReferenceDiagnostic) as info:
        evaluate(Gone())
    assert info.value.code == "reference-cardinality"
    assert "gone.body.side[+u]" in info.value.message and "consumed by 'gone.strip'" in info.value.message


def test_same_face_siblings_drafted_about_another_plane_say_why():
    """side[+u] split at z = 3, a piece drafted about z = 0 (the spike's
    probe 9): the crease between the pieces lies 3mm off the neutral
    plane, so the sibling cannot follow; drafting both pieces would need
    one face to narrow two ways. Refused before building, saying why."""
    class Sibling(Block):
        both = False

        def more(self):
            self.at3 = Datum.offset(self.origin, 3 * mm)
            self.split = Split(self.body.side["+u"], at=self.at3)
            faces = [self.split.below, self.split.above] if self.both else self.split.below
            self.draft = Draft(faces, 2 * deg, neutral=self.origin)

    err = error_of(Sibling())
    assert err.code == "feature-failed"
    assert err.message == (
        "sibling.split.below[sibling.body.side[+u]] and sibling.split.above[sibling.body.side[+u]] lie in one plane "
        "and meet along an edge 3mm off the neutral plane sibling.origin: sibling.split.above[sibling.body.side[+u]] "
        "cannot follow the tilt there; draft about a plane through that edge (sibling.at3), or draft before "
        "splitting")

    class Both(Sibling):
        both = True

    err = error_of(Both())
    assert err.code == "feature-failed"
    assert err.message == (
        "both.split.below[both.body.side[+u]] and both.split.above[both.body.side[+u]] lie in one plane and meet "
        "along an edge 3mm off the neutral plane both.origin: pieces of one face tilt apart only about the edge "
        "between them; draft about a plane through that edge (both.at3), or draft before splitting")


def test_pieces_drafted_about_their_own_crease_build():
    """The same pieces about the split's own plane: each narrows away from
    the crease (the post foot's rule, above and below)."""
    class Crease(Block):
        def more(self):
            self.at3 = Datum.offset(self.origin, 3 * mm)
            self.split = Split(self.body.side["+u"], at=self.at3)
            self.draft = Draft([self.split.below, self.split.above], 2 * deg, neutral=self.at3)

    p = Crease()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    t = math.tan(math.radians(2))
    assert volume(built.body.shape) == pytest.approx(6000 - 20 * (9 + 49) / 2 * t, rel=1e-9)
    c, s = math.cos(math.radians(2)), math.sin(math.radians(2))
    below = built.faces(p.split.below(p.body.side["+u"])).one().face
    above = built.faces(p.split.above(p.body.side["+u"])).one().face
    assert measured_normal(below, built.body.shape) == pytest.approx((c, 0, -s), abs=1e-9)
    assert measured_normal(above, built.body.shape) == pytest.approx((c, 0, s), abs=1e-9)


# --- a turned part ------------------------------------------------------------------------------------


def test_the_post_turned_in_an_assembly():
    class Shelf(Assembly):
        def build(self):
            self.post = Post().at(0 * mm, 0 * mm, turn=90 * deg)

    a = Shelf()
    built = evaluate(a)
    post = built.children["post"]
    p = post.part
    body = post.body
    c, s = math.cos(math.radians(2)), math.sin(math.radians(2))
    turn = (0.0, 0.0, 1.0)
    for key, local in (("+u", (c, 0, -s)), ("+v", (0, c, -s))):
        face = post.faces(p.split.below(p.stock.side[key])).one().face
        expected = rodrigues(local, turn, 90)
        assert measured_normal(face, body.shape) == pytest.approx(expected, abs=1e-9)
    # +u faces +y, +v faces -x in the world
    assert rodrigues((c, 0, -s), turn, 90) == pytest.approx((0, c, -s), abs=1e-15)
    assert rodrigues((0, c, -s), turn, 90) == pytest.approx((-c, 0, -s), abs=1e-15)
    t = math.tan(math.radians(2))
    local_floor = [(-20, -20), (20 - 150 * t, -20), (20 - 150 * t, 20 - 150 * t), (-20, 20 - 150 * t)]
    world_floor = sorted((round(-v, 6) + 0.0, round(u, 6) + 0.0) for u, v in local_floor)  # turned 90deg about z
    floor = post.faces(p.stock.start).one().face
    assert sorted((round(x, 6) + 0.0, round(y, 6) + 0.0) for x, y, _ in points(floor)) == world_floor


def test_a_draft_in_a_tilted_turned_frame():
    """The block built on a datum tilted to n = (0, 1, 1) and turned 25deg,
    its side[+u] drafted 3deg about that same datum: the pull direction is
    the datum's n, written here, and the face's normal before the draft is
    measured on an undrafted build. After it the normal is sin 3 n + cos 3
    n0, and the wedge 20 x 10^2 / 2 tan 3 is gone."""
    class OnTilt(Part):
        a = 3.0

        def build(self):
            self.tilt = Datum.frame(normal=(0, 1, 1), turn=25 * deg)
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm).on(self.tilt), 10 * mm)
            if self.a:
                self.draft = Draft(self.body.side["+u"], self.a * deg, neutral=self.tilt)

    class Plain(OnTilt):
        a = 0.0

    plain = evaluate(Plain())
    n0 = measured_normal(plain.faces(plain.part.body.side["+u"]).one().face, plain.body.shape)
    n = unit((0.0, 1.0, 1.0))
    assert abs(dot(n0, n)) < 1e-9  # the side stands square to the datum
    p = OnTilt()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    face = built.faces(p.body.side["+u"]).one().face
    c, s = math.cos(math.radians(3)), math.sin(math.radians(3))
    expected = tuple(s * a + c * b for a, b in zip(n, n0))
    assert measured_normal(face, built.body.shape) == pytest.approx(expected, abs=1e-9)
    assert volume(built.body.shape) == pytest.approx(6000 - 20 * 100 / 2 * math.tan(math.radians(3)), rel=1e-9)


# --- consumption --------------------------------------------------------------------------------------


def test_a_later_cut_consuming_a_drafted_piece_never_retargets():
    class Notched(Post):
        def more(self):
            # the start's frame: n -z, u -x, v +y; a 20 x 60 rect centred at x = +20, cut 150mm up
            self.notch = Extrude(Sketch.rect(20 * mm, 60 * mm).on(self.stock.start, offset=(-20 * mm, 0 * mm)),
                                 150 * mm, cut=True)

    p = Notched()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert len(built.faces(p.draft.faces)) == 1
    assert set(built.faces(p.draft.faces)) == set(built.faces(p.split.below(p.stock.side["+v"])))
    piece = p.split.below(p.stock.side["+u"])
    assert len(built.faces(piece)) == 0
    assert built.why_no_face(piece) == "it was consumed by a later feature, notched.notch"
    above = built.faces(p.split.above(p.stock.side["+u"]))
    assert len(above) == 1 and span(above.one().face, X) == pytest.approx((20, 20), abs=1e-9)


# --- the M0 scenarios on a drafted face ----------------------------------------------------------------


def _drafted_face(built, p):
    return built.faces(p.body.side["+u"]).one().face


def test_scenario_a_hole_through_the_drafted_face():
    class Drilled(Tilted):
        def after(self):
            self.hole = Holes(2 * mm, depth=3 * mm).through(self.draft.faces)

    p = Drilled()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    face = _drafted_face(built, p)
    c, s = math.cos(math.radians(3)), math.sin(math.radians(3))
    assert measured_normal(face, built.body.shape) == pytest.approx((c, 0, s), abs=1e-9)
    assert area(face) == pytest.approx(20 * 10 / c - math.pi, rel=1e-9)


def test_scenario_a_fillet_on_the_drafted_faces_edges():
    class Rounded(Tilted):
        def after(self):
            self.round = Fillet(1 * mm, edges_between=(self.draft.faces, self.body.end))

    p = Rounded()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert_all_faces_tagged(built.body)
    assert len(built.faces(p.round.faces)) == 1
    assert len(built.faces(p.draft.faces)) == 1


def test_scenario_a_shell_keeps_the_drafted_wall():
    class Hollow(Tilted):
        def after(self):
            self.shell = Shell(self.body.end, 1 * mm)

    p = Hollow()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    inner = built.faces(p.shell.inner(p.body.side["+u"])).one().face
    c, s = math.cos(math.radians(3)), math.sin(math.radians(3))
    outer = _drafted_face(built, p)
    # the inner wall lies parallel to the drafted face, 1mm in (its normal faces into the cavity)
    n = measured_normal(outer, built.body.shape)
    assert n == pytest.approx((c, 0, s), abs=1e-9)
    gap = [dot(sub(q, points(outer)[0]), n) for q in points(inner)]
    assert gap == pytest.approx([-1.0] * len(gap), abs=1e-7)


def test_scenario_a_boss_on_the_drafted_face_stands_on_its_centroid_frame():
    class Boss(Tilted):
        def after(self):
            self.boss = Box(2 * mm, 2 * mm, 2 * mm).on(self.draft.faces)

    p = Boss()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(6000 - 20 * 50 * math.tan(math.radians(3)) + 8, rel=1e-9)


# --- the guard ------------------------------------------------------------------------------------------


def test_forty_split_pieces_drafted_in_time():
    class Gon(Part):
        def build(self):
            self.prism = Extrude(Sketch.polygon(40, across_flats=50 * mm), 30 * mm)
            self.mid = Datum.offset(self.origin, 15 * mm)
            self.split = Split(self.prism.side, at=self.mid)
            self.draft = Draft(self.split.below, 1 * deg, neutral=self.mid)

    p = Gon()
    start = time.process_time()
    built = evaluate(p)
    elapsed = time.process_time() - start
    assert elapsed < 5, elapsed
    assert is_valid(built.body.shape)
    assert len(built.faces(p.draft.faces)) == 40
    assert len(built.faces(p.prism.side)) == 80
    assert_all_faces_tagged(built.body)


# --- carry-overs from Split (M2b Task 5 review) ------------------------------------------------------------


class SplitBlock(Block):
    """side[+u] split at z = 4, then `draft()` and `later()`."""

    drafted = False
    a = 2.0

    def more(self):
        self.at4 = Datum.offset(self.origin, 4 * mm)
        self.split = Split(self.body.side["+u"], at=self.at4)
        if self.drafted:
            self.draft = Draft(self.split.below, self.a * deg, neutral=self.at4)
        self.later()

    def later(self):
        pass


@pytest.mark.parametrize("drafted", [False, True], ids=["undrafted", "drafted"])
def test_edges_of_a_split_face_leave_out_the_crease_until_a_draft_makes_it_a_corner(drafted, monkeypatch):
    """side[+u] split at z = 4 has 6 outer edge segments (top, bottom, and
    each upright in two) and the crease. Undrafted, the crease lies between
    two pieces in one plane: no corner, left out. Drafted, it is a real
    edge (178deg), and included."""
    from aicad.kernel import feature_apply

    seen = []
    real = feature_apply.fillet

    def spy(body, edges, r, feature, **kw):
        seen.append(len(edges))
        return real(body, edges, r, feature, **kw)

    monkeypatch.setattr(feature_apply, "fillet", spy)

    class Rounded(SplitBlock):
        def later(self):
            self.round = Fillet(1 * mm, edges_of=self.body.side["+u"])

    Rounded.drafted = drafted
    built = evaluate(Rounded())
    assert seen == [7 if drafted else 6]
    assert is_valid(built.body.shape)


def test_fillet_between_the_pieces_of_an_undrafted_split_says_why():
    class Between(SplitBlock):
        def later(self):
            self.round = Fillet(1 * mm, edges_between=(self.split.below, self.split.above))

    err = error_of(Between())
    assert err.code == "feature-failed"
    assert err.message == ("fillet r=1mm failed: between.split.below and between.split.above meet smoothly (in one "
                           "plane, as the pieces of a split face do until one is drafted, or tangent), so the edge "
                           "between them is no corner to round")


def test_fillet_between_the_pieces_once_one_is_drafted():
    """Drafted 20deg, the crease is a 160deg corner, which a fillet rounds
    (OCCT finds no suitable edge at 178deg)."""
    class Between(SplitBlock):
        drafted = True
        a = 20.0

        def later(self):
            self.round = Fillet(1 * mm, edges_between=(self.split.below, self.split.above))

    p = Between()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    assert len(built.faces(p.round.faces)) == 1


def test_a_plate_fused_across_a_split_face_names_the_split_as_the_cause():
    """The block's end split at x = 0, a plate fused flush with it: the
    kept crease leaves the plate's top several faces. `.on(plate.top)` is
    `reference-cardinality` naming the split whose crease divides it, not
    the plate."""
    class Plated(Block):
        def more(self):
            self.cut_at = Datum.frame(normal="+x")
            self.split = Split(self.body.end, at=self.cut_at)
            self.plate = Box(120 * mm, 120 * mm, 5 * mm).at(0 * mm, 0 * mm, 5 * mm)
            self.boss = Box(2 * mm, 2 * mm, 2 * mm).on(self.plate.top)

    with pytest.raises(ReferenceDiagnostic) as info:
        evaluate(Plated())
    err = info.value
    assert err.code == "reference-cardinality"
    assert "expected 1 face, got 3" in err.message
    assert "(split by 'plated.split', whose crease stays through later merges; last changed by 'plated.plate')" \
        in err.message


def test_the_shell_guard_compares_curved_pieces_as_surfaces():
    """Two pieces of a split cylinder side lie on one cylinder; a piece and
    a face of another cylinder (another radius) do not."""
    from aicad.kernel.blend_ops import _one_surface

    class Tube(Part):
        def build(self):
            self.body = Cylinder(10 * mm, 20 * mm)
            self.other = Cylinder(4 * mm, 30 * mm)
            self.mid = Datum.offset(self.origin, 8 * mm)
            self.split = Split(self.body.side, at=self.mid)

    p = Tube()
    built = evaluate(p)
    below = built.faces(p.split.below(p.body.side)).one().face
    above = built.faces(p.split.above(p.body.side)).one().face
    assert _one_surface(below, above) and _one_surface(above, below)
    inner = [k.face for k in built.faces(p.other.side)]
    assert all(not _one_surface(below, f) and not _one_surface(f, below) for f in inner)

    class Opened(Tube):
        def build(self):
            super().build()
            self.shell = Shell(self.split.below(self.body.side), 1 * mm)

    err = error_of(Opened())
    assert err.code == "feature-failed" and "a shell opens whole faces only" in err.message


def test_drafting_a_pattern_names_the_instance_at_fault_on_both_routes(monkeypatch):
    """Three bosses on a 40 x 10 x 10 base; [0] and [1] sunk 3mm (z 7..11),
    [2] standing on the top (z 10..14). The neutral plane at z = 11 crosses
    only [2]'s side, and the error names it, batched or not."""
    from aicad.core.pattern import Pose
    from aicad.kernel import feature_apply

    class Bosses(Part):
        def build(self):
            self.base = Box(40 * mm, 10 * mm, 10 * mm)
            self.bosses = Box(4 * mm, 4 * mm, 4 * mm).at_each([
                Pose(-10 * mm, 0 * mm, 7 * mm), Pose(0 * mm, 0 * mm, 7 * mm), Pose(10 * mm, 0 * mm, 10 * mm)])
            self.at11 = Datum.offset(self.origin, 11 * mm)
            self.draft = Draft(self.bosses.side["+u"], 2 * deg, neutral=self.at11)

    messages = []
    for batch in (True, False):
        monkeypatch.setattr(feature_apply, "BATCH_PATTERNS", batch)
        err = error_of(Bosses())
        assert err.code == "feature-failed"
        messages.append(err.message)
    assert messages[0] == messages[1]
    assert messages[0].startswith("bosses.at11 crosses bosses.bosses[2].right;")


# --- the kernel's own guards -------------------------------------------------------------------------------


def test_a_face_tilted_through_modified_is_refused():
    """The `Modified` half of the refusal to tilt an unnamed face. No
    construction is known where DraftAngle reports a tilted neighbour
    through `Modified` (it reports spread faces as `Generated`), so this
    feeds the guard a history that does: the end's image is a face whose
    plane turned 3deg."""
    from OCP.collections import List_TopoDS_Shape

    from aicad.kernel import faceops
    from aicad.kernel.faces import FaceKey
    from aicad.kernel.frames import Frame
    from aicad.kernel.ops import extrude
    from aicad.kernel.sketch import sketch_face
    from aicad.refs.faceset import resolve

    b = extrude("b", sketch_face("rect", {"du": 30, "dv": 20}, Frame((0.0, 0.0, 0.0), X, Y, Z)), 10)
    side = resolve(b.table, Tag("b", "side", key="+u"))
    tilted = faceops.draft(b, [("b.side[+u]", side)], 3, Frame((0.0, 0.0, 0.0), X, Y, Z), "d")
    leaning = resolve(tilted.table, Tag("d", "faces")).one().face
    end = resolve(b.table, Tag("b", "end")).one().face

    class History:
        def Modified(self, face):
            out = List_TopoDS_Shape()
            if face.IsSame(end):
                out.Append(leaning)
            return out

    oriented = {FaceKey(leaning): leaning}
    with pytest.raises(KernelOpError) as info:
        faceops._refuse_tilted(History(), b, [("b.side[+u]", side.one())], oriented, "d")
    assert info.value.code == "feature-failed"
    assert info.value.message == ("drafting b.side[+u] also tilts b.end (its plane turned 87deg), which was not "
                                  "named: draft both, or break the edge")


def test_explain_draft_finds_the_neighbour_that_would_vanish():
    from aicad.kernel import explain
    from aicad.kernel.frames import Frame
    from aicad.kernel.ops import extrude
    from aicad.kernel.sketch import sketch_face
    from aicad.refs.faceset import resolve

    b = extrude("b", sketch_face("rect", {"du": 30, "dv": 20}, Frame((0.0, 0.0, 0.0), X, Y, Z)), 10)
    side = resolve(b.table, Tag("b", "side", key="+u")).one().face
    top = Frame((0.0, 0.0, 10.0), X, Y, Z)
    # 10 tan a > 30 from about 71.57deg: the bottom's far edge is passed
    assert explain.explain_draft(b, side, top, 75) == "its neighbour b.start would have to shrink past zero"
    assert explain.explain_draft(b, side, top, 70) is None
    assert math.degrees(math.atan(3)) == pytest.approx(71.565, abs=1e-3)


def test_a_face_that_comes_out_at_another_angle_is_refused(monkeypatch):
    """The post-check on every drafted face (silent wrong geometry is the
    worst failure): a builder that tilts the face 2.5deg when 2deg was asked
    is caught, naming the face and the angle it reached."""
    from OCP.BRepOffsetAPI import BRepOffsetAPI_DraftAngle

    from aicad.kernel import faceops

    class Off(BRepOffsetAPI_DraftAngle):
        def Add(self, face, direction, angle, plane, *rest):
            return super().Add(face, direction, angle * 1.25, plane, *rest)

    monkeypatch.setattr(faceops, "BRepOffsetAPI_DraftAngle", Off)

    class Two(Block):
        def more(self):
            self.draft = Draft(self.body.side["+u"], 2 * deg, neutral=self.origin)

    err = error_of(Two())
    assert err.code == "feature-failed"
    assert err.message == ("draft 2deg failed: two.body.side[+u] came out 2.5deg from the pull direction, not 2deg "
                           "about its line on the neutral plane")


# --- fix round 1 ------------------------------------------------------------------------------------------


class Stale(Block):
    """side[+u] split at z = 4, its below piece drafted -5deg about the
    split plane, then a 2mm cut down from the top at x = 14..16 removing
    the whole upper piece: side[+u]'s only face left is the tilted one."""

    def more(self):
        self.at4 = Datum.offset(self.origin, 4 * mm)
        self.split = Split(self.body.side["+u"], at=self.at4)
        self.draft = Draft(self.split.below, -5 * deg, neutral=self.at4)
        self.notch = Extrude(Sketch.rect(2 * mm, 30 * mm).on(self.body.end, offset=(15 * mm, 0 * mm)), 6 * mm,
                             cut=True)
        self.after()

    def after(self):
        pass


C5, S5 = math.cos(math.radians(5)), math.sin(math.radians(5))


def test_a_tag_whose_undrafted_face_was_cut_away_reads_its_tilted_face():
    """Reads: the current plane of the one face left, which a draft tilted
    to (cos 5, 0, sin 5); never the stale nominal +x at x = 15."""
    class Plane(Stale):
        def after(self):
            self.plane = Datum.offset(self.body.side["+u"], 0 * mm)

    p = Plane()
    built = evaluate(p)
    face = built.faces(p.body.side["+u"]).one().face
    n = measured_normal(face, built.body.shape)
    assert n == pytest.approx((C5, 0, S5), abs=1e-9)
    frame = built.frame_of(p.plane)
    assert frame.n == pytest.approx(n, abs=1e-9)
    assert abs(dot(sub(frame.origin, points(face)[0]), n)) < 1e-9
    assert Tag(p.body, "side", key="+u") not in built.body.frames
    assert _is_tilted(built.body, Tag(p.body, "side", key="+u"))


def test_a_box_on_that_tag_stands_on_the_tilted_face():
    class Boss(Stale):
        def after(self):
            self.boss = Box(2 * mm, 2 * mm, 2 * mm).on(self.body.side["+u"])

    plain = evaluate(Stale())
    built = evaluate(Boss())
    assert is_valid(built.body.shape)
    assert volume(built.body.shape) == pytest.approx(volume(plain.body.shape) + 8, rel=1e-9)


def test_the_frame_invariant_catches_a_stale_frame_on_wholly_drafted_faces():
    """`assert_frames_on_faces` checks drafted faces: a frame may stay off
    a drafted face only while an undrafted face of its tag still lies on
    it. The kernel ops alone leave the stale frame (the cut knows nothing
    of drafts); `drop_tilted_frames` drops it, as evaluation does
    after every feature."""
    from aicad.kernel import faceops
    from aicad.kernel.frames import Frame
    from aicad.kernel.ops import extrude, extrude_cut
    from aicad.kernel.sketch import sketch_face
    from aicad.refs.faceset import resolve
    from aicad.kernel.tagged import drop_tilted_frames
    from tests.kernel.invariants import assert_frames_on_faces

    world = Frame((0.0, 0.0, 0.0), X, Y, Z)
    at4 = Frame((0.0, 0.0, 4.0), X, Y, Z)
    b = extrude("b", sketch_face("rect", {"du": 30, "dv": 20}, world), 10)
    s = faceops.split_faces(b, [("b.side[+u]", resolve(b.table, Tag("b", "side", key="+u")))], at4, "split")
    d = faceops.draft(s, [("piece", resolve(s.table, Tag("split", "below")))], -5, at4, "draft")
    assert_frames_on_faces(d)  # the upper piece still lies on the frame
    top = Frame((15.0, 0.0, 10.0), X, Y, Z)
    cut_ = extrude_cut(d, sketch_face("rect", {"du": 2, "dv": 30}, top), 6, "notch")
    assert len(resolve(cut_.table, Tag("b", "side", key="+u"))) == 1
    with pytest.raises(AssertionError, match=r"b\.side\[\+u\]"):
        assert_frames_on_faces(cut_)
    dropped = drop_tilted_frames(cut_, lambda t: t.role == "faces" and t.feature == "draft")
    assert Tag("b", "side", key="+u") not in dropped.frames
    assert_frames_on_faces(dropped)


def _warnings(part, code="draft-reduces"):
    from aicad import build

    result = build(part)
    assert result.ok, str(result)
    return [d for d in result.diagnostics if d.code == code], result


def test_a_positive_draft_below_an_existing_lean_warns_draft_reduces():
    """A +5deg taper's side drafted +2deg is set to 2deg from the pull
    direction: it moves outward. That builds (the geometry as before) and
    warns, saying how to add instead."""
    class Oblique(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm, taper=5 * deg)
            self.draft = Draft(self.body.side["+u"], 2 * deg, neutral=self.origin)

    found, result = _warnings(Oblique())
    assert len(found) == 1
    w = found[0]
    assert w.level == "warning" and w.path == "oblique.draft"
    assert w.message == ("oblique.body.side[+u]: already leans 5deg from the pull direction; drafting to 2deg moves "
                         "it outward (adds material). To lean 7deg in total, use 7deg.")
    face = result.built.faces(result.built.part.body.side["+u"]).one().face
    n = measured_normal(face, result.built.body.shape)
    assert n == pytest.approx((math.cos(math.radians(2)), 0, math.sin(math.radians(2))), abs=1e-9)


def test_draft_reduces_can_be_allowed():
    class Deliberate(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm, taper=5 * deg)
            self.draft = Draft(self.body.side["+u"], 2 * deg, neutral=self.origin)
            self.allow("draft-reduces", reason="the side is opened up on purpose")

    found, _ = _warnings(Deliberate())
    assert len(found) == 1 and found[0].suppressed_reason == "the side is opened up on purpose"


def test_a_loft_side_leaning_18deg_warns():
    """A ruled loft from 30 x 20 at z = 0 to 20 x 20 at z = 15: side[+u]
    leans atan(5/15) = 18.43deg; drafting it +2deg opens it up."""
    from aicad import Loft

    class Lofted(Part):
        def build(self):
            self.body = Loft([Sketch.rect(30 * mm, 20 * mm), Sketch.rect(20 * mm, 20 * mm).at(0 * mm, 0 * mm, 15 * mm)])
            self.draft = Draft(self.body.side["+u"], 2 * deg, neutral=self.origin)

    found, _ = _warnings(Lofted())
    lean = math.degrees(math.atan(5 / 15))
    assert lean == pytest.approx(18.4349, abs=1e-4)
    assert len(found) == 1
    assert found[0].message.startswith("lofted.body.side[+u]: already leans 18.4349deg from the pull direction; "
                                       "drafting to 2deg moves it outward")
    assert found[0].message.endswith("To lean 20.4349deg in total, use 20.4349deg.")


def test_a_plain_side_does_not_warn():
    found, _ = _warnings(Tilted())
    assert found == []


def test_a_draft_to_the_angle_a_face_already_has_is_no_effect():
    class Twice(Tilted):
        def after(self):
            self.again = Draft(self.body.side["+u"], 3 * deg, neutral=self.floor)

    err = error_of(Twice())
    assert err.code == "no-effect"
    assert err.path == "twice.again"
    assert err.message == "twice.body.side[+u] already stands 3deg from the pull direction"

    class Same(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm, taper=5 * deg)
            self.draft = Draft(self.body.side["+u"], 5 * deg, neutral=self.origin)

    err = error_of(Same())
    assert err.code == "no-effect"
    assert err.message == "same.body.side[+u] already stands 5deg from the pull direction"


def test_fillet_edges_of_a_face_whose_every_edge_is_smooth_says_so():
    """A box's top rounded once: every edge of the top now meets a fillet
    face tangentially, so rounding its edges again has no corner to round."""
    class Round(Part):
        def build(self):
            self.box = Box(30 * mm, 20 * mm, 10 * mm)
            self.first = Fillet(1 * mm, edges_of=self.box.top)
            self.again = Fillet(1 * mm, edges_of=self.box.top)

    err = error_of(Round())
    assert err.code == "feature-failed"
    assert err.path == "round.again"
    assert err.message == ("fillet r=1mm failed: the edges of round.box.top meet their neighbours smoothly, so "
                           "there is no corner to round")


def test_a_frame_that_still_lies_on_a_face_is_kept_after_a_coplanar_fuse():
    """side[+u] drafted 3deg about the bottom, then a loft `wing` beside it
    (y 10..20) whose +u continues the drafted plane: the coplanar merge
    gives the wing's face the draft's tag too, but the wing's own frame
    still lies on it, so it is kept and a peg on wing.side[+u] stands at
    the wing's frame (y = 15), not the merged face's centroid (y = 5)."""
    from aicad import Loft

    t = math.tan(math.radians(3))

    class Wing(Tilted):
        def after(self):
            top = 10 - 10 * t
            self.wing = Loft([Sketch.rect(10 * mm, 10 * mm).at(10 * mm, 15 * mm),
                              Sketch.rect(top * mm, 10 * mm).at((5 + top / 2) * mm, 15 * mm, 10 * mm)])
            self.peg = Box(2 * mm, 2 * mm, 2 * mm).on(self.wing.side["+u"])

    p = Wing()
    built = evaluate(p)
    assert is_valid(built.body.shape)
    faces = built.faces(p.wing.side["+u"])
    assert Tag(p.wing, "side", key="+u") in built.body.frames
    frame = built.frame_of(p.wing.side["+u"])
    assert frame.origin[1] == pytest.approx(15, abs=1e-6)
    c, s = math.cos(math.radians(3)), math.sin(math.radians(3))
    assert frame.n == pytest.approx((c, 0, s), abs=1e-9)
    assert len(faces) >= 1


def test_a_negative_draft_past_an_outward_lean_warns_too():
    """The mirror case: a -5deg taper (widening) drafted -2deg is set to
    lean -2deg: it moves inward, removing material."""
    class Wide(Part):
        def build(self):
            self.body = Extrude(Sketch.rect(30 * mm, 20 * mm), 10 * mm, taper=-5 * deg)
            self.draft = Draft(self.body.side["+u"], -2 * deg, neutral=self.origin)

    found, result = _warnings(Wide())
    assert len(found) == 1
    assert found[0].message == ("wide.body.side[+u]: already leans -5deg from the pull direction; drafting to -2deg "
                                "moves it inward (removes material). To lean -7deg in total, use -7deg.")
