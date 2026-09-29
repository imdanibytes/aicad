"""Feature patterns evaluated (M2a Task 5; spec §3.5, §5.2 "Pattern
instances", and the patterns row of §8.8): instances, index stability
across a sweep, holes through a pattern, overlapping hole instances,
polar ribs and per-instance nominal frames."""
import math
import random

import pytest

from aicad import Box, Cylinder, Datum, Extrude, Holes, Length, Part, Pose, Sketch, deg, mm, polar
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import FaceKey, area, centroid, is_valid, plane_normal, solids_of, volume
from aicad.refs.faceset import ReferenceCardinalityError


def face(built, ref):
    return built.faces(ref).one().face


def keys(built, ref) -> set:
    return set(built.faces(ref))


def corners(dx: Length, dy: Length) -> list:
    return [(-dx / 2, -dy / 2), (dx / 2, -dy / 2), (dx / 2, dy / 2), (-dx / 2, dy / 2)]


class Case(Part):
    boss_d: Length = 5 * mm
    standoff: Length = 6 * mm
    hole_dx: Length = 40 * mm
    hole_dy: Length = 24 * mm
    extra = False  # a fifth pose, appended
    boss = False  # a boss on standoffs[0].top

    def build(self):
        self.base = Box(70 * mm, 50 * mm, 3 * mm)
        poses = corners(self.hole_dx, self.hole_dy)
        if self.extra:
            poses.append((0 * mm, 0 * mm))
        self.standoffs = Cylinder(self.boss_d / 2, self.standoff).on(self.base.top).at_each(poses)
        self.inserts = Holes(self.boss_d / 2, 4 * mm).through(self.standoffs.top)
        if self.boss:
            self.cap = Cylinder(2 * mm, 2 * mm).on(self.standoffs[0].top)  # wider than the insert hole


class CaseExtra(Case):
    extra = True


class CaseBoss(Case):
    boss = True


def _corner(p: Case, i: int) -> tuple[float, float]:
    sx, sy = [(-1, -1), (1, -1), (1, 1), (-1, 1), (0, 0)][i]
    return (sx * p.hole_dx.value / 2, sy * p.hole_dy.value / 2)


# --- instances -----------------------------------------------------------------------------------


def test_four_standoffs_are_one_pattern():
    p = Case()
    built = evaluate(p)
    assert p.standoffs.count == 4
    assert len(built.faces(p.standoffs.top)) == 4
    top2 = face(built, p.standoffs[2].top)
    assert centroid(top2) == pytest.approx((*_corner(p, 2), 9))
    assert plane_normal(top2) == pytest.approx((0, 0, 1))
    union = set().union(*(keys(built, p.standoffs[i].top) for i in range(4)))
    assert union == keys(built, p.standoffs.top)
    assert len(solids_of(built.body.shape)) == 1 and is_valid(built.body.shape)


def test_each_instance_has_its_own_nominal_frame():
    p = Case()
    built = evaluate(p)
    for i in range(4):
        frame = built.frame_of(p.standoffs[i].top)
        assert frame.origin == pytest.approx((*_corner(p, i), 9))
        assert frame.n == pytest.approx((0, 0, 1))
        assert frame.u == pytest.approx((1, 0, 0))


def test_a_plain_ref_to_several_faces_is_still_reference_cardinality():
    class Several(Part):
        def build(self):
            self.base = Box(70 * mm, 50 * mm, 3 * mm)
            self.lug = Box(1 * mm, 1 * mm, 1 * mm).on(self.base.side)  # 4 faces, not a pattern

    p = Several()
    assert p.record().lug.count == 1
    with pytest.raises(ReferenceCardinalityError) as info:
        evaluate(p)
    assert info.value.code == "reference-cardinality"


def test_index_stability_across_a_sweep():
    rng = random.Random("m2a-patterns")
    for _ in range(20):
        p = Case(boss_d=rng.uniform(3, 8) * mm, hole_dx=rng.uniform(30, 55) * mm, hole_dy=rng.uniform(20, 35) * mm)
        built = evaluate(p)
        for i in range(4):
            top = face(built, p.standoffs[i].top)
            assert centroid(top)[:2] == pytest.approx(_corner(p, i), abs=1e-6)
            wall = face(built, p.inserts[i].wall)
            assert centroid(wall)[:2] == pytest.approx(_corner(p, i), abs=1e-6)


def test_appending_a_pose_adds_only_the_last_index():
    four, five = Case(), CaseExtra()
    b4, b5 = evaluate(four), evaluate(five)
    assert five.standoffs.count == 5
    for i in range(4):
        for role in ("top", "side"):
            a = sorted(centroid(k.face) for k in b4.faces(getattr(four.standoffs[i], role)))
            b = sorted(centroid(k.face) for k in b5.faces(getattr(five.standoffs[i], role)))
            assert a == pytest.approx(b)
        assert b4.frame_of(four.standoffs[i].top) == b5.frame_of(five.standoffs[i].top)
    assert centroid(face(b5, five.standoffs[4].top)) == pytest.approx((0, 0, 9))
    indices4 = {t.index for t in b4.body.table.all_tags() if t.feature is four.standoffs}
    indices5 = {t.index for t in b5.body.table.all_tags() if t.feature is five.standoffs}
    assert indices4 == {0, 1, 2, 3} and indices5 == {0, 1, 2, 3, 4}


# --- holes through a pattern ---------------------------------------------------------------------


def test_holes_through_a_pattern():
    p = Case()
    built = evaluate(p)
    assert p.inserts.count == 4
    assert len(built.faces(p.inserts.wall)) == 4
    wall = face(built, p.inserts[1].wall)
    x, y, z = centroid(wall)
    assert (x, y) == pytest.approx(_corner(p, 1))
    assert 5 < z < 9  # 4mm down from the standoff's top at 9
    bottom = face(built, p.inserts[1].bottom)
    assert centroid(bottom) == pytest.approx((*_corner(p, 1), 5))
    union = set().union(*(keys(built, p.inserts[i].wall) for i in range(4)))
    assert union == keys(built, p.inserts.wall)


def test_overlapping_hole_instances_merge():
    class Pads(Part):
        pattern = True

        def build(self):
            self.base = Box(40 * mm, 20 * mm, 5 * mm)
            self.pads = Box(10 * mm, 10 * mm, 2 * mm).on(self.base.top).at_each([(-4 * mm, 0 * mm), (4 * mm, 0 * mm)])
            if self.pattern:
                self.drill = Holes(10 * mm).through(self.pads.top)
            else:
                self.drill = Holes(10 * mm, at=[(0 * mm, 0 * mm), (8 * mm, 0 * mm)]).through(self.pads[0].top)

    class Offsets(Pads):
        pattern = False

    p, q = Pads(), Offsets()
    bp, bq = evaluate(p), evaluate(q)
    assert len(solids_of(bp.body.shape)) == 1 and is_valid(bp.body.shape)
    assert volume(bp.body.shape) == pytest.approx(volume(bq.body.shape))
    for i in range(2):
        assert len(bp.faces(p.drill[i].wall)) >= 1
    assert keys(bp, p.drill.wall) == set().union(*(keys(bp, p.drill[i].wall) for i in range(2)))


# --- polar ---------------------------------------------------------------------------------------


def test_polar_ribs_face_out():
    class Wheel(Part):
        def build(self):
            self.disc = Cylinder(30 * mm, 5 * mm)
            self.ribs = Box(6 * mm, 2 * mm, 3 * mm).on(self.disc.top, turn=15 * deg).at_each(polar(8, 20 * mm))

    p = Wheel()
    built = evaluate(p)
    assert p.ribs.count == 8
    for i in range(8):
        normal = plane_normal(face(built, p.ribs[i].right))
        a = math.radians(i * 45 + 15)
        assert normal == pytest.approx((math.cos(a), math.sin(a), 0), abs=1e-9)
        a = math.radians(i * 45)
        c = centroid(face(built, p.ribs[i].top))
        assert c == pytest.approx((20 * math.cos(a), 20 * math.sin(a), 8), abs=1e-9)
    # instance 2 sits at 90deg: its side[+u] points at 90deg + the rib's own 15deg
    assert plane_normal(face(built, p.ribs[2].side["+u"])) == pytest.approx(
        (math.cos(math.radians(105)), math.sin(math.radians(105)), 0), abs=1e-9)
    frame = built.frame_of(p.ribs[2].top)
    assert frame.u == pytest.approx((math.cos(math.radians(105)), math.sin(math.radians(105)), 0), abs=1e-9)


def test_a_pose_after_on_is_in_the_refs_frame_from_the_on_point():
    class Posed(Part):
        def build(self):
            self.base = Box(60 * mm, 60 * mm, 10 * mm)
            # front: n -y, u +x, v +z; the on() point is 5mm along u from its centre, sunk 1mm into the base
            self.lugs = Box(2 * mm, 2 * mm, 2 * mm).on(self.base.front, offset=(5 * mm, 0 * mm), lift=-1 * mm).at_each(
                [(0 * mm, 0 * mm), (10 * mm, 2 * mm, 1 * mm), Pose(-10 * mm, 0 * mm, turn=90 * deg)])

    p = Posed()
    built = evaluate(p)
    # each top is 2mm out along the front's n (-y) from its bottom
    assert built.frame_of(p.lugs[0].top).origin == pytest.approx((5, -31, 5))
    assert built.frame_of(p.lugs[1].top).origin == pytest.approx((15, -32, 7))
    assert built.frame_of(p.lugs[2].top).origin == pytest.approx((-5, -31, 5))
    assert built.frame_of(p.lugs[2].top).u == pytest.approx((0, 0, 1), abs=1e-12)


def test_poses_alone_are_in_the_owners_origin_frame():
    class Alone(Part):
        def build(self):
            # the second post stands on the first's end face: one body
            self.posts = Extrude(Sketch.circle(1 * mm).at_each([(0 * mm, 0 * mm), (0.5 * mm, 0 * mm, 5 * mm)]), 5 * mm)

    p = Alone()
    built = evaluate(p)
    assert built.frame_of(p.posts[0].start).origin == pytest.approx((0, 0, 0))
    assert built.frame_of(p.posts[1].end).origin == pytest.approx((0.5, 0, 10))


def test_on_levels_places_one_per_level():
    class Shelves(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm, 30 * mm])
            self.post = Box(4 * mm, 4 * mm, 30 * mm)
            self.shelves = Box(20 * mm, 20 * mm, 1 * mm).on(self.levels[1:])

    p = Shelves()
    built = evaluate(p)
    assert p.shelves.count == 2
    assert built.frame_of(p.shelves[0].bottom).origin == pytest.approx((0, 0, 20))
    assert built.frame_of(p.shelves[1].top).origin == pytest.approx((0, 0, 31))


def test_on_a_patterns_set_role_places_one_per_instance():
    class Caps(Part):
        def build(self):
            self.base = Box(70 * mm, 50 * mm, 3 * mm)
            self.standoffs = Cylinder(3 * mm, 6 * mm).on(self.base.top).at_each(corners(40 * mm, 24 * mm))
            self.caps = Cylinder(1 * mm, 2 * mm).on(self.standoffs.top)

    p = Caps()
    built = evaluate(p)
    assert p.caps.count == 4
    for i, (x, y) in enumerate([(-20, -12), (20, -12), (20, 12), (-20, 12)]):
        assert centroid(face(built, p.caps[i].top)) == pytest.approx((x, y, 11))


def test_a_cut_pattern_cuts_each_instance():
    class Slots(Part):
        def build(self):
            self.plate = Box(60 * mm, 30 * mm, 5 * mm)
            self.slots = Extrude(
                Sketch.slot(10 * mm, 4 * mm).on(self.plate.top, turn=90 * deg).at_each(
                    [(-20 * mm, 0 * mm), (20 * mm, 0 * mm)]), cut=True)

    p = Slots()
    built = evaluate(p)
    assert p.slots.count == 2
    for i, x in enumerate((-20, 20)):
        assert len(built.faces(p.slots[i].side)) == 4
        cx, cy, _ = centroid(face(built, p.slots[i].side["+u"]))
        assert cx == pytest.approx(x) and cy > 3  # the round +u end, turned 90deg to +y
    slot = 6 * 4 + math.pi * 4
    assert volume(built.body.shape) == pytest.approx(60 * 30 * 5 - 2 * 5 * slot)


# --- nominal frames ------------------------------------------------------------------------------


def test_a_boss_on_one_instance_leaves_anothers_frame():
    plain, bossed = Case(), CaseBoss()
    a, b = evaluate(plain), evaluate(bossed)
    assert a.frame_of(plain.standoffs[3].top) == b.frame_of(bossed.standoffs[3].top)
    assert b.frame_of(bossed.standoffs[0].top) == a.frame_of(plain.standoffs[0].top)
    assert centroid(face(b, bossed.cap.top)) == pytest.approx((*_corner(bossed, 0), 11))


def test_indexed_frames_survive_the_cache(tmp_path):
    from aicad.cache import BuildCache

    cache = BuildCache(tmp_path)
    p = Case()
    first = evaluate(p, cache)
    stats = {"hits": [], "misses": []}
    q = Case()
    second = evaluate(q, cache, stats=stats)
    assert stats["hits"] == [q.path]
    for i in range(4):
        assert first.frame_of(p.standoffs[i].top) == second.frame_of(q.standoffs[i].top)
        assert area(face(second, q.standoffs[i].top)) == pytest.approx(area(face(first, p.standoffs[i].top)))
