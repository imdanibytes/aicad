"""Scoped world selectors `feat.face(d)` (M2a Task 6; spec §3.4 "Scoped
world selectors", §5.2 "Scoped selectors", and the §8.8 scoped-selectors
row): part-local, the closest nominal normal within 45°, exactly one role,
on single features, pattern instances and whole patterns; checked against a
brute-force search over every face."""
import math
import random

import pytest
from hypothesis import assume, given
from hypothesis import strategies as st

from aicad import Box, Cylinder, Extrude, Holes, Part, Sketch, deg, mm, polar
from aicad.core.graph import ModelError, Ref, SelectorRef
from aicad.core.part_joints import mate
from aicad.kernel.evaluate import evaluate
from aicad.kernel.feature_apply import concrete_ref
from aicad.kernel.faces import centroid, is_planar, plane_normal, volume
from aicad.refs.faceset import ReferenceDiagnostic


def tag_of(built, sel):
    return built.selected(sel).tag


def keys(built, ref) -> set:
    return set(built.faces(ref))


def angle(a, b) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    cross = (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])
    return math.atan2(math.sqrt(sum(c * c for c in cross)), dot)


# --- the selector ref ---------------------------------------------------------------------------------


class Lone(Part):
    def build(self):
        self.post = Box(10 * mm, 6 * mm, 4 * mm)


def test_a_selector_is_a_ref_with_a_direction_and_text():
    p = Lone()
    p.record()
    sel = p.post.face("-z")
    assert isinstance(sel, SelectorRef) and isinstance(sel, Ref)
    assert sel.direction == (0, 0, -1)
    assert sel.text == "-z"
    assert str(sel) == "lone.post.face(-z)"
    tup = p.post.face((0, 3, 4))
    assert tup.direction == pytest.approx((0, 0.6, 0.8))
    assert tup.text == "(0, 0.6, 0.8)"
    assert str(tup) == "lone.post.face((0, 0.6, 0.8))"


def test_a_bad_direction_is_bad_feature_args_naming_the_feature():
    p = Lone()
    p.record()
    for bad in ("down", (0, 0, 0), (1, 2), (True, 0, 0)):
        with pytest.raises(ModelError) as info:
            p.post.face(bad)
        assert info.value.code == "bad-feature-args"
        assert str(info.value).startswith("lone.post: ")


def test_face_stays_a_derived_role_of_fillet_and_chamfer():
    from aicad import Fillet

    class Rounded(Part):
        def build(self):
            self.base = Box(20 * mm, 10 * mm, 5 * mm)
            self.round = Fillet(1 * mm, edges_between=(self.base.top, self.base.front))

    p = Rounded()
    built = evaluate(p)
    between = p.round.between(p.base.top, p.base.front)
    assert between.role == "face" and len(built.faces(between)) == 1
    assert isinstance(p.round.face("+z"), SelectorRef)


# --- a Box in the default pose -----------------------------------------------------------------------


def test_a_default_box_selects_by_its_own_axes():
    p = Lone()
    built = evaluate(p)
    post = p.post
    assert tag_of(built, post.face("-z")) == post.start.tag == post.bottom.tag
    assert tag_of(built, post.face("+z")) == post.end.tag
    assert tag_of(built, post.face("+x")) == post.side["+u"].tag == post.right.tag
    assert tag_of(built, post.face((0.9, 0.1, 0))) == post.side["+u"].tag
    assert tag_of(built, post.face("-y")) == post.front.tag
    # an ordinary role ref once chosen: the same faces and frame
    assert keys(built, post.face("-z")) == keys(built, post.bottom)
    assert built.frame_of(post.face("+x")) == built.frame_of(post.right)
    assert type(built.selected(post.face("+x"))) is Ref


def test_concrete_ref_passes_other_refs_through():
    p = Lone()
    built = evaluate(p)
    top = p.post.top
    assert concrete_ref(built.local_body, top, built.roles) is top
    chosen = concrete_ref(built.local_body, p.post.face("+z"), built.roles)
    assert chosen.tag == top.tag and not isinstance(chosen, SelectorRef)


def test_an_upside_down_box_selects_its_end_for_minus_z():
    """Friction-log item 4: a Box placed `.on(x.bottom)` hangs down, so its
    `top` (`end`) has n -z and its `bottom` (`start`) n +z in the part. The
    choice is by those normals alone: `+z` selects `start`, which was merged
    into `x` on placement, and says so rather than picking another role."""

    class Hanging(Part):
        def build(self):
            self.x = Box(30 * mm, 30 * mm, 3 * mm)
            self.post = Box(4 * mm, 4 * mm, 10 * mm).on(self.x.bottom)

    p = Hanging()
    built = evaluate(p)
    assert tag_of(built, p.post.face("-z")) == p.post.end.tag
    assert plane_normal(built.faces(p.post.face("-z")).one().face) == pytest.approx((0, 0, -1))
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.post.face("+z"))
    assert info.value.code == "reference-cardinality"
    assert str(info.value) == (
        "hanging.post.face(+z): selects hanging.post.bottom, which has no face in the result: it was merged into "
        "hanging.x when the feature was placed; did you mean hanging.post.top?")


def test_two_roles_equally_close_is_reference_cardinality_naming_both():
    p = Lone()
    built = evaluate(p)
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.post.face((1, 1, 0)))
    err = info.value
    assert err.code == "reference-cardinality"
    assert str(err).startswith("lone.post.face((0.707107, 0.707107, 0)): two roles point equally close to "
                               "(0.707107, 0.707107, 0): ")
    assert "right (+x)" in str(err) and "back (+y)" in str(err)


def test_an_extrude_names_its_sides_canonically_in_the_error():
    class Post(Part):
        def build(self):
            self.post = Extrude(Sketch.rect(10 * mm, 6 * mm), 4 * mm)

    p = Post()
    built = evaluate(p)
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.post.face((1, -1, 0)))
    assert "side[+u] (+x)" in str(info.value) and "side[-v] (-y)" in str(info.value)


def test_a_curved_side_never_matches():
    class Rod(Part):
        def build(self):
            self.rod = Cylinder(5 * mm, 10 * mm)

    p = Rod()
    built = evaluate(p)
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.rod.face("+x"))
    assert info.value.code == "reference-cardinality"
    assert str(info.value) == (
        "rod.rod.face(+x): no face role points within 45deg of +x (bottom: -z, top: +z, side: curved)"
    )
    assert tag_of(built, p.rod.face("+z")) == p.rod.top.tag


def test_no_role_in_the_cone_lists_every_role_with_its_direction():
    class Post(Part):
        def build(self):
            self.post = Extrude(Sketch.rect(10 * mm, 6 * mm), 4 * mm)

    p = Post()
    built = evaluate(p)
    # about 50deg from +z and 57deg from +x and +y: nothing within 45deg
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.post.face((1, 1, 1.2)))
    assert info.value.code == "reference-cardinality"
    assert "no face role points within 45deg of (0.539164, 0.539164, 0.646997) (" in str(info.value)
    assert str(info.value).endswith(
        "(start: -z, end: +z, side[+u]: +x, side[-u]: -x, side[+v]: +y, side[-v]: -y)")


def test_the_cone_is_45deg():
    p = Lone()
    built = evaluate(p)

    def tilted(a):  # `a` from +z, halfway between +x and +y: 60deg or more from each side
        r = math.radians(a)
        return (math.sin(r) * math.sqrt(0.5), math.sin(r) * math.sqrt(0.5), math.cos(r))

    assert tag_of(built, p.post.face(tilted(44.9))) == p.post.end.tag
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.post.face(tilted(45.1)))
    assert "no face role points within 45deg" in str(info.value)


def test_the_cone_includes_exactly_45deg():
    p = Lone()
    built = evaluate(p)
    r = math.radians(45)
    d = (math.sin(r) * math.sqrt(0.5), math.sin(r) * math.sqrt(0.5), math.cos(r))  # 45deg from +z, 60deg from x, y
    assert tag_of(built, p.post.face(d)) == p.post.end.tag


def test_a_role_merged_on_placement_is_still_the_choice():
    class Standing(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 3 * mm)
            self.post = Box(4 * mm, 4 * mm, 10 * mm).on(self.base.top)

    p = Standing()
    built = evaluate(p)
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.post.face("-z"))  # its bottom is fused into base.top
    assert "selects standing.post.bottom, which has no face in the result: it was merged into standing.base" in str(
        info.value)


# --- the choice is fixed when the feature is applied --------------------------------------------------

FIVE = (math.cos(math.radians(5)), math.sin(math.radians(5)), 0)


class Octagon(Part):
    pad_on = False  # a flush pad over side[0] that consumes it

    def build(self):
        self.oct = Extrude(Sketch.polygon(8, across_flats=20 * mm), 10 * mm)
        if self.pad_on:
            self.pad = Box(14 * mm, 14 * mm, 3 * mm).on(self.oct.face(FIVE))


class Padded(Octagon):
    pad_on = True


def test_a_consumed_role_is_an_error_never_the_next_role():
    plain, padded = Octagon(), Padded()
    b_plain, b_padded = evaluate(plain), evaluate(padded)
    assert tag_of(b_plain, plain.oct.face(FIVE)) == plain.oct.side[0].tag
    assert tag_of(b_plain, plain.oct.face("+x")) == plain.oct.side[0].tag
    assert not b_padded.local_body.table.faces_with(padded.oct.side[0].tag)  # the pad covers side[0]
    for d in (FIVE, (1, 0, 0)):
        with pytest.raises(ReferenceDiagnostic) as info:
            b_padded.selected(padded.oct.face(d))
        err = str(info.value)
        assert info.value.code == "reference-cardinality"
        assert "selects padded.oct.side[0], which has no face in the result: it was consumed by a later feature, " \
               "padded.pad" in err, err
        assert "side[1]" not in err and "equally close" not in err


def test_a_selector_in_the_timeline_and_afterwards_select_the_same_role():
    p = Padded()
    built = evaluate(p)
    # the timeline resolved the pad's .on() selector to side[0]: the pad stands on it
    pad_top = built.frame_of(p.pad.top)
    assert pad_top.n == pytest.approx((1, 0, 0), abs=1e-9)
    assert pad_top.origin == pytest.approx((13, 0, 5), abs=1e-9)  # side[0] is 10mm out; the pad 3mm thick
    # afterwards, the same selector is still side[0] (consumed by the pad), never side[1] or side[7]
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.oct.face(FIVE))
    assert "padded.oct.side[0]" in str(info.value)
    # a role that keeps its face: the same role as the timeline placed the foot on
    q = OnSelector()
    bq = evaluate(q)
    assert bq.selected(q.post.face("-z")).tag == q.post.start.tag


def test_selector_roles_round_trip_through_the_cache():
    from aicad import build
    from aicad.cache import BuildCache

    cache = BuildCache(None)
    first = build(Padded(), cache=cache)
    second = build(Padded(), cache=cache)
    assert second.cache["hits"] == ["padded"]
    for result in (first, second):
        p = result.built.part
        assert tag_of(result.built, p.oct.face("+z")) == p.oct.end.tag
        with pytest.raises(ReferenceDiagnostic) as info:  # side[0]'s frame was pruned, its role was not
            result.built.selected(p.oct.face(FIVE))
        assert "padded.oct.side[0]" in str(info.value)
    assert second.built.roles == {
        (second.built.part.oct if f.name == "oct" else second.built.part.pad, i): v
        for (f, i), v in first.built.roles.items()}


# --- operations without nominal frames ---------------------------------------------------------------


class Pocketed(Part):
    def build(self):
        self.base = Box(40 * mm, 30 * mm, 10 * mm)
        self.pocket = Extrude(Sketch.rect(10 * mm, 6 * mm).on(self.base.top), 4 * mm, cut=True)


def test_a_pocket_wall_is_selected_by_its_current_planar_normal():
    p = Pocketed()
    built = evaluate(p)
    chosen = built.selected(p.pocket.face("-x"))
    assert chosen.role == "side" and chosen.tag not in built.local_body.frames  # no nominal frame
    wall = built.faces(p.pocket.face("-x")).one().face
    assert plane_normal(wall) == pytest.approx((-1, 0, 0))
    assert centroid(wall)[0] == pytest.approx(5)  # the wall at +u faces back into the pocket
    assert chosen.tag == p.pocket.side["+u"].tag
    # the floor has a nominal frame, n up out of the pocket
    assert tag_of(built, p.pocket.face("+z")) == p.pocket.end.tag


# --- patterns -----------------------------------------------------------------------------------------


class Case(Part):
    def build(self):
        self.base = Box(70 * mm, 50 * mm, 3 * mm)
        poses = [(-20 * mm, -12 * mm), (20 * mm, -12 * mm), (20 * mm, 12 * mm), (-20 * mm, 12 * mm)]
        self.standoffs = Cylinder(2.5 * mm, 6 * mm).on(self.base.top).at_each(poses)
        self.posts = Box(3 * mm, 3 * mm, 8 * mm).on(self.base.bottom).at_each(poses)


def test_a_whole_pattern_selects_the_set_role():
    p = Case()
    built = evaluate(p)
    chosen = built.selected(p.standoffs.face("+z"))
    assert chosen.tag == p.standoffs.top.tag and chosen.index is None
    assert len(built.faces(p.standoffs.face("+z"))) == 4
    assert keys(built, p.standoffs.face("+z")) == keys(built, p.standoffs.top)


def test_a_pattern_instance_selects_its_own_role():
    p = Case()
    built = evaluate(p)
    sel = p.posts[2].face("-z")
    assert str(sel) == "case.posts[2].face(-z)"
    assert tag_of(built, sel) == p.posts[2].end.tag
    assert keys(built, sel) == keys(built, p.posts[2].top)
    assert centroid(built.faces(sel).one().face) == pytest.approx((-20, 12, -8))  # base.bottom's u is -x
    assert tag_of(built, p.posts[0].face("+x")) == p.posts[0].side["-u"].tag  # hanging: its +u points -x


class Ribs(Part):
    def build(self):
        self.base = Box(60 * mm, 60 * mm, 3 * mm)
        self.ribs = Box(6 * mm, 2 * mm, 4 * mm).on(self.base.top).at_each(polar(4, 15 * mm))


def test_a_polar_pattern_whose_instances_disagree_is_reference_cardinality():
    p = Ribs()
    built = evaluate(p)
    assert tag_of(built, p.ribs[0].face("+x")) == p.ribs[0].side["+u"].tag
    assert tag_of(built, p.ribs[1].face("+x")) == p.ribs[1].side["-v"].tag  # turned 90deg: its -v points +x
    with pytest.raises(ReferenceDiagnostic) as info:
        built.selected(p.ribs.face("+x"))
    err = str(info.value)
    assert info.value.code == "reference-cardinality"
    assert err.startswith("ribs.ribs.face(+x): the instances select different roles: ")
    assert "[0] right" in err and "[1] front" in err and "[2] left" in err and "[3] back" in err
    # every instance agrees on +z
    assert tag_of(built, p.ribs.face("+z")) == p.ribs.top.tag


def test_on_a_pattern_selector_places_one_instance_per_target():
    class Capped(Case):
        def build(self):
            super().build()
            self.caps = Cylinder(1 * mm, 1 * mm).on(self.standoffs.face("+z"))

    p = Capped()
    built = evaluate(p)
    assert p.caps.count == 4
    for i in range(4):
        assert built.frame_of(p.caps[i].top).origin == pytest.approx(
            (*built.frame_of(p.standoffs[i].top).origin[:2], 10))


# --- use in the timeline -------------------------------------------------------------------------------


class OnSelector(Part):
    use_selector = True

    def build(self):
        self.post = Box(8 * mm, 6 * mm, 20 * mm).on(self.origin, turn=30 * deg)
        target = self.post.face("-z") if self.use_selector else self.post.start
        self.foot = Box(3 * mm, 2 * mm, 5 * mm).on(target, offset=(1 * mm, 0.5 * mm), turn=10 * deg)
        self.hole = Holes(1 * mm).through(self.post.face("+z") if self.use_selector else self.post.end)


class OnRole(OnSelector):
    use_selector = False


def test_a_feature_placed_on_a_selector_is_placed_on_its_role():
    a, b = OnSelector(), OnRole()
    ba, bb = evaluate(a), evaluate(b)
    assert volume(ba.body.shape) == pytest.approx(volume(bb.body.shape))
    for ref_a, ref_b in ((a.foot.top, b.foot.top), (a.foot.right, b.foot.right)):
        fa, fb = ba.frame_of(ref_a), bb.frame_of(ref_b)
        for x, y in zip((fa.origin, fa.u, fa.v, fa.n), (fb.origin, fb.u, fb.v, fb.n)):
            assert x == pytest.approx(y, abs=1e-9)
    assert sorted(centroid(k.face) for k in ba.faces(a.hole.wall)) == pytest.approx(
        sorted(centroid(k.face) for k in bb.faces(b.hole.wall)))


def test_a_selector_error_in_the_timeline_names_the_feature_that_used_it():
    class Bad(Part):
        def build(self):
            self.post = Box(8 * mm, 8 * mm, 8 * mm)
            self.foot = Box(1 * mm, 1 * mm, 1 * mm).on(self.post.face((1, 1, 0)))

    with pytest.raises(ReferenceDiagnostic) as info:
        evaluate(Bad())
    err = info.value
    assert err.code == "reference-cardinality" and err.path == "bad.foot"
    assert err.message.startswith("bad.post.face((0.707107, 0.707107, 0)): two roles point equally close")


def test_a_selector_in_a_shell_and_a_fillet():
    from aicad import Fillet, Shell

    class Cup(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.round = Fillet(3 * mm, edges_between=(self.body.face("+z"), self.body.face("+x")))
            self.cavity = Shell(self.body.face("-z"), 1 * mm)

    class CupRoles(Part):
        def build(self):
            self.body = Box(20 * mm, 20 * mm, 10 * mm)
            self.round = Fillet(3 * mm, edges_between=(self.body.top, self.body.right))
            self.cavity = Shell(self.body.bottom, 1 * mm)

    p = Cup()
    built = evaluate(p)
    assert volume(built.body.shape) == pytest.approx(volume(evaluate(CupRoles()).body.shape))
    # a derived ref whose sources are selectors resolves through them
    by_selector = p.round.between(p.body.face("+z"), p.body.face("+x"))
    assert keys(built, by_selector) == keys(built, p.round.between(p.body.top, p.body.right))
    assert len(built.faces(by_selector)) == 1


# --- part-local: a mate that turns the part cannot retarget it ---------------------------------------


class Post(Part):
    def build(self):
        self.stock = Box(6 * mm, 6 * mm, 30 * mm)
        self.port("foot", self.stock.bottom)


class Stand(Part):
    def build(self):
        self.floor = Box(60 * mm, 40 * mm, 8 * mm)
        seat = self.port("seat", self.floor.back)
        self.post = Post()
        mate(seat, self.post.foot)


def test_a_mated_and_turned_part_keeps_its_selection():
    stand = Stand()
    built = evaluate(stand)
    stock = stand.post.stock
    assert tag_of(built, stock.face("-z")) == stock.start.tag
    # in the stand it points -y now, but the selection is the part's own
    world = plane_normal(built.faces(stock.face("-z")).one().face)
    assert world == pytest.approx((0, -1, 0), abs=1e-9)
    assert tag_of(built, stock.face("+z")) == stock.end.tag
    assert tag_of(built, stock.face("+x")) == stock.right.tag


# --- sweep: dimensions and the feature's own turn ---------------------------------------------------


def test_selection_is_stable_across_a_sweep_of_sizes_and_turns():
    rng = random.Random("m2a-selectors")
    for _ in range(20):
        dx, dy, dz = (rng.uniform(2, 20) for _ in range(3))
        turn = rng.uniform(-40, 40)
        hexagon_turn = rng.uniform(-25, 25)

        class Swept(Part):
            def build(self):
                self.base = Box(80 * mm, 80 * mm, 4 * mm)
                self.post = Box(dx * mm, dy * mm, dz * mm).on(self.base.top, offset=(-20 * mm, 0 * mm), turn=turn * deg)
                self.nut = Extrude(
                    Sketch.polygon(6, across_flats=dx * mm).on(self.base.top, offset=(20 * mm, 0 * mm),
                                                               turn=hexagon_turn * deg), dz * mm)
                self.pocket = Extrude(
                    Sketch.rect(dx * mm, dy * mm).on(self.base.bottom, turn=turn * deg), 2 * mm, cut=True)

        p = Swept()
        built = evaluate(p)
        assert tag_of(built, p.post.face("+z")) == p.post.end.tag
        assert tag_of(built, p.post.face("+x")) == p.post.side["+u"].tag
        assert tag_of(built, p.post.face("-y")) == p.post.side["-v"].tag
        assert tag_of(built, p.nut.face("+x")) == p.nut.side[0].tag
        assert tag_of(built, p.nut.face("+z")) == p.nut.end.tag
        assert tag_of(built, p.pocket.face("-z")) == p.pocket.end.tag  # the floor's n faces out of the pocket


# --- brute force (Hypothesis) ---------------------------------------------------------------------------

HOSTS = ("top", "bottom", "front", "right", "origin")
SKETCHES = ("box", "rect", "hexagon", "triangle", "slot", "cut")


def _programs():
    return st.tuples(
        st.sampled_from(SKETCHES), st.sampled_from(HOSTS), st.floats(-180, 180, allow_nan=False),
        st.floats(2, 12), st.floats(2, 12), st.floats(1, 8),
        st.one_of(st.sampled_from(["+x", "-x", "+y", "-y", "+z", "-z"]),
                  st.tuples(*(st.integers(-3, 3),) * 3).filter(any)),
    )


COS_CONE = math.cos(math.radians(45))  # the oracle's own cone: cos(angle) >= cos 45deg


def _brute_force(body, feature, direction, host_n, add):
    """The role tag of `feature` closest in angle to `direction`, found
    face by face and independently of the production code: each face's
    normal is the nominal frame of one of its role tags of `feature`, else
    its own planar normal (curved: skipped); an add feature's `start` and
    `end` whose faces are gone (merged on placement, or consumed) point
    -n and +n of the frame it was placed on (`host_n`). The cone is
    `cos(angle) >= cos 45deg`. None when nothing is within 45deg, "tie"
    when two roles are (nearly) equally close."""
    normals = {}
    for key, tags in body.table.faces.items():
        for tag in tags:
            if tag.feature is not feature or tag.source is not None:
                continue
            frame = body.frames.get(tag)
            if frame is not None:
                normals[tag] = frame.n
            elif is_planar(key.face):
                normals.setdefault(tag, plane_normal(key.face))
    if add:
        normals.setdefault(Ref(feature, "start").tag, tuple(-c for c in host_n))
        normals.setdefault(Ref(feature, "end").tag, tuple(host_n))
    cosines = sorted(((sum(a * b for a, b in zip(n, direction)), tag) for tag, n in normals.items()),
                     key=lambda c: -c[0])
    if not cosines or cosines[0][0] < COS_CONE - 1e-9:
        return None
    if len(cosines) > 1 and cosines[0][0] - cosines[1][0] < 1e-6:
        return "tie"
    return cosines[0][1]


@given(_programs())
def test_the_selected_role_equals_a_brute_force_search(program):
    kind, host, turn, a, b, depth, direction = program
    t = turn * deg

    class Random(Part):
        def build(self):
            self.base = Box(40 * mm, 40 * mm, 20 * mm)
            where = self.origin if host == "origin" else getattr(self.base, host)
            if kind == "box":
                self.feat = Box(a * mm, b * mm, depth * mm).on(where, turn=t)
                return
            sketch = {
                "rect": lambda: Sketch.rect(a * mm, b * mm), "cut": lambda: Sketch.rect(a * mm, b * mm),
                "hexagon": lambda: Sketch.polygon(6, across_flats=a * mm),
                "triangle": lambda: Sketch.polygon(points=[(0 * mm, 0 * mm), (a * mm, 0 * mm), (0 * mm, b * mm)]),
                "slot": lambda: Sketch.slot(max(a, b) * mm + 1 * mm, min(a, b) * mm),
            }[kind]().on(where, turn=t)
            self.feat = Extrude(sketch, depth * mm, cut=kind == "cut")

    p = Random()
    try:
        built = evaluate(p)
    except ReferenceDiagnostic:
        raise
    except Exception:  # a floating tool (origin inside the base) and the like: not this test's business
        assume(False)
    host_n = (0, 0, 1) if host == "origin" else built.frame_of(getattr(p.base, host)).n
    sel = p.feat.face(direction)
    want = _brute_force(built.local_body, p.feat, sel.direction, host_n, kind != "cut")
    assume(want != "tie")
    if want is None:
        with pytest.raises(ReferenceDiagnostic) as info:
            built.selected(sel)
        assert "no face role points within 45deg" in str(info.value)
        return
    if not built.local_body.table.faces_with(want):  # the role it selects has no face now: an error, no fallback
        with pytest.raises(ReferenceDiagnostic) as info:
            built.selected(sel)
        assert f"selects {want}, which has no face in the result" in str(info.value)
        return
    chosen = built.selected(sel)
    assert chosen.tag == want
    assert any(want in built.local_body.table.faces[k] for k in built.faces(sel))
