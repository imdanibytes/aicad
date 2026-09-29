"""Feature patterns recorded (M2a Task 5; spec §3.5): poses, `grid`,
`polar`, `.at_each()`, `.on(pattern)`, instances and `Holes.through()` of
several faces. Pure Python: nothing here evaluates geometry."""
import math

import pytest

from aicad import Box, Cylinder, Datum, Extrude, Holes, Part, Pose, Sketch, deg, grid, mm, polar
from aicad.core.datums import DatumRef
from aicad.core.features import FeatureInstance
from aicad.core.graph import ModelError, Ref
from aicad.core.pattern import poses
from aicad.core.units import UnitError
from aicad.errors import UnknownRoleError
from aicad.refs.tags import Tag

CORNERS = [(-5 * mm, -5 * mm), (5 * mm, -5 * mm), (5 * mm, 5 * mm), (-5 * mm, 5 * mm)]


def _uv(pose):
    return (pose.u.value, pose.v.value)


# --- poses and helpers ---------------------------------------------------------------------------


def test_grid_is_centred_and_row_major():
    g = grid(2, 3, 10 * mm, 5 * mm)
    assert len(g) == 6
    assert all(isinstance(p, Pose) for p in g)
    assert _uv(g[1]) == pytest.approx((5, -5))
    assert _uv(g[4]) == pytest.approx((-5, 5))
    assert _uv(g[0]) == pytest.approx((-5, -5))
    assert all(p.n.value == 0 and p.turn.value == 0 for p in g)


def test_polar_turns_each_pose_to_face_out():
    p = polar(4, 10 * mm)
    assert len(p) == 4
    assert _uv(p[1]) == pytest.approx((0, 10), abs=1e-12)
    assert p[1].turn.value == pytest.approx(90)
    assert _uv(p[0]) == pytest.approx((10, 0))
    q = polar(3, 6 * mm, start=30 * deg)
    assert q[0].turn.value == pytest.approx(30)
    assert _uv(q[1]) == pytest.approx((6 * math.cos(math.radians(150)), 6 * math.sin(math.radians(150))))


def test_helpers_check_their_arguments():
    with pytest.raises(ModelError) as info:
        grid(0, 2, 1 * mm, 1 * mm)
    assert info.value.code == "bad-feature-args"
    with pytest.raises(ModelError) as info:
        polar(0, 1 * mm)
    assert info.value.code == "bad-feature-args"
    with pytest.raises(UnitError):
        grid(2, 2, 1, 1 * mm)
    with pytest.raises(UnitError):
        polar(3, 5 * mm, start=5 * mm)


def test_a_pose_is_a_pair_a_triple_or_a_pose():
    got = poses([(1 * mm, 2 * mm), (1 * mm, 2 * mm, 3 * mm), Pose(1 * mm, 2 * mm, turn=45 * deg)], "at_each", None)
    assert [(p.u.value, p.v.value, p.n.value, p.turn.value) for p in got] == [
        (1, 2, 0, 0), (1, 2, 3, 0), (1, 2, 0, 45)]
    with pytest.raises(UnitError):
        Pose(1, 2 * mm)
    with pytest.raises(UnitError):
        Pose(1 * mm, 2 * mm, turn=3 * mm)


def test_at_each_of_no_poses_is_bad_feature_args():
    with pytest.raises(ModelError) as info:
        Box(1 * mm, 1 * mm, 1 * mm).at_each([])
    assert info.value.code == "bad-feature-args"
    assert "at_each() needs at least one pose" in info.value.message


def test_at_each_of_a_one_tuple_is_bad_feature_args():
    with pytest.raises(ModelError) as info:
        Box(1 * mm, 1 * mm, 1 * mm).at_each([(1 * mm,)])
    assert info.value.code == "bad-feature-args"
    assert "pose 0" in info.value.message
    with pytest.raises(ModelError) as info:
        Sketch.rect(1 * mm, 1 * mm).at_each([(1 * mm, 1 * mm), "x"])
    assert info.value.code == "bad-feature-args"
    assert "pose 1" in info.value.message


# --- one node, indexed instances -----------------------------------------------------------------


class Standoffs(Part):
    def build(self):
        self.plate = Box(30 * mm, 30 * mm, 2 * mm)
        self.standoffs = Cylinder(2 * mm, 5 * mm).on(self.plate.top).at_each(CORNERS)


def test_at_each_makes_one_node_with_a_count():
    p = Standoffs().record()
    assert p.features == [p.plate, p.standoffs]
    assert p.standoffs.count == 4
    assert p.plate.count == 1
    assert p.standoffs.placement.poses is not None and len(p.standoffs.placement.poses) == 4


def test_an_instance_names_its_roles_with_its_index():
    p = Standoffs().record()
    inst = p.standoffs[2]
    assert isinstance(inst, FeatureInstance)
    assert inst.feature is p.standoffs and inst.index == 2
    assert inst.top.tag == Tag(p.standoffs, "end", index=2)
    assert inst.end.tag == inst.top.tag
    assert inst.side.tag == Tag(p.standoffs, "side", index=2)
    assert str(inst.top) == f"{p.path}.standoffs[2].top"
    assert str(inst) == f"{p.path}.standoffs[2]"
    # the set role names every instance
    assert p.standoffs.top.tag == Tag(p.standoffs, "end")
    assert p.standoffs.top.tag.matches(Tag(p.standoffs, "end", index=3))


def test_an_index_past_the_end_is_unknown_role():
    p = Standoffs().record()
    with pytest.raises(UnknownRoleError) as info:
        p.standoffs[4]
    assert "standoffs has 4 instances (0-3)" in info.value.message
    assert p.standoffs[-1].index == 3
    with pytest.raises(UnknownRoleError):
        p.standoffs[2].nope


def test_a_slice_is_a_list_of_instances():
    p = Standoffs().record()
    got = p.standoffs[1:3]
    assert isinstance(got, list)
    assert [i.index for i in got] == [1, 2]
    assert all(isinstance(i, FeatureInstance) for i in got)
    assert [i.index for i in p.standoffs] == [0, 1, 2, 3]


def test_a_feature_that_is_not_a_pattern_has_no_instances():
    p = Standoffs().record()
    with pytest.raises(UnknownRoleError) as info:
        p.plate[0]
    assert "not a pattern" in info.value.message


def test_keyed_sides_of_an_instance():
    class Pads(Part):
        def build(self):
            self.pads = Box(2 * mm, 2 * mm, 1 * mm).at_each([(0 * mm, 0 * mm), (5 * mm, 0 * mm)])
            self.ribs = Extrude(Sketch.rect(1 * mm, 3 * mm).at_each(polar(3, 5 * mm)), 2 * mm)

    p = Pads().record()
    assert p.pads[1].right.tag == Tag(p.pads, "side", key="+u", index=1)
    assert p.ribs[2].side["+u"].tag == Tag(p.ribs, "side", key="+u", index=2)
    assert p.ribs.count == 3
    with pytest.raises(UnknownRoleError):
        p.ribs[0].side["+w"]


def test_at_each_after_at_and_on_keeps_the_placement():
    class Both(Part):
        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 2 * mm)
            self.a = Box(1 * mm, 1 * mm, 1 * mm).at(3 * mm, 4 * mm, turn=10 * deg).at_each(CORNERS)
            self.b = Extrude(Sketch.circle(1 * mm).on(self.plate.top, offset=(1 * mm, 0 * mm)).at_each(CORNERS),
                             cut=True)

    p = Both().record()
    assert p.a.placement.offset == (3, 4) and p.a.placement.turn == 10 and len(p.a.placement.poses) == 4
    assert p.b.placement.ref is not None and p.b.count == 4


def test_placing_again_after_at_each_is_bad_feature_args():
    class Twice(Part):
        def build(self):
            self.a = Box(1 * mm, 1 * mm, 1 * mm).at_each(CORNERS).at(1 * mm, 1 * mm)

    with pytest.raises(ModelError) as info:
        Twice().record()
    assert info.value.code == "bad-feature-args"
    with pytest.raises(ModelError) as info:
        Sketch.rect(1 * mm, 1 * mm).at_each(CORNERS).at_each(CORNERS)
    assert info.value.code == "bad-feature-args"
    with pytest.raises(ModelError) as info:
        Sketch.rect(1 * mm, 1 * mm).at_each(CORNERS).on(Ref(Box(1 * mm, 1 * mm, 1 * mm), "top"))
    assert info.value.code == "bad-feature-args"


def test_an_extrude_has_no_at_each_of_its_own():
    with pytest.raises(ModelError) as info:
        Extrude(Sketch.rect(1 * mm, 1 * mm), 1 * mm).at_each(CORNERS)
    assert info.value.code == "bad-feature-args"
    assert "place its sketch" in info.value.message


# --- .on(pattern) --------------------------------------------------------------------------------


class Shelves(Part):
    def build(self):
        self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm, 30 * mm, 40 * mm])
        self.shelves = Box(10 * mm, 10 * mm, 1 * mm).on(self.levels[1:])


def test_on_a_slice_of_a_datum_pattern_places_one_per_element():
    p = Shelves().record()
    assert p.shelves.count == 3
    assert p.shelves.placement.targets[0] == DatumRef(p.levels, 1)
    assert [t.index for t in p.shelves.placement.targets] == [1, 2, 3]
    assert p.shelves[0].top.tag == Tag(p.shelves, "end", index=0)


def test_on_a_whole_datum_pattern_places_one_per_datum():
    class All(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm])
            self.posts = Extrude(Sketch.rect(4 * mm, 4 * mm).on(self.levels), 3 * mm)

    p = All().record()
    assert p.posts.count == 2
    assert p.posts.placement.targets == (DatumRef(p.levels, 0), DatumRef(p.levels, 1))


def test_on_a_feature_patterns_set_role_expands_at_record_time():
    class Caps(Part):
        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 2 * mm)
            self.standoffs = Cylinder(2 * mm, 5 * mm).on(self.plate.top).at_each(CORNERS)
            self.caps = Cylinder(1 * mm, 1 * mm).on(self.standoffs.top)

    p = Caps().record()
    assert p.caps.count == 4
    assert [t.tag for t in p.caps.placement.targets] == [Tag(p.standoffs, "end", index=i) for i in range(4)]
    assert all(r.node is p.standoffs for r in p.caps.inputs())


def test_on_a_list_of_refs_numbers_in_list_order():
    class Two(Part):
        def build(self):
            self.base = Box(30 * mm, 30 * mm, 10 * mm)
            self.lugs = Box(2 * mm, 2 * mm, 2 * mm).on([self.base.front, self.base.top, self.base.back])

    p = Two().record()
    assert p.lugs.count == 3
    assert [t.tag for t in p.lugs.placement.targets] == [p.base.front.tag, p.base.top.tag, p.base.back.tag]


def test_on_a_pattern_then_at_each_is_bad_feature_args():
    class Both(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [10 * mm, 20 * mm])
            self.posts = Box(1 * mm, 1 * mm, 1 * mm).on(self.levels).at_each(CORNERS)

    with pytest.raises(ModelError) as info:
        Both().record()
    assert info.value.code == "bad-feature-args"


def test_on_an_instance_is_one_placement():
    class One(Part):
        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 2 * mm)
            self.standoffs = Cylinder(2 * mm, 5 * mm).on(self.plate.top).at_each(CORNERS)
            self.cap = Cylinder(1 * mm, 1 * mm).on(self.standoffs[2].top)

    p = One().record()
    assert p.cap.count == 1 and p.cap.placement.targets is None
    with pytest.raises(UnknownRoleError):
        p.cap[0]


# --- Holes.through() of several faces ------------------------------------------------------------


def test_holes_through_a_pattern_is_a_pattern():
    class Inserts(Part):
        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 2 * mm)
            self.standoffs = Cylinder(2 * mm, 5 * mm).on(self.plate.top).at_each(CORNERS)
            self.inserts = Holes(1 * mm, 3 * mm).through(self.standoffs.top)
            self.one = Holes(1 * mm).through(self.plate.bottom)
            self.listed = Holes(1 * mm).through([self.plate.front, self.plate.back])

    p = Inserts().record()
    assert p.inserts.count == 4
    assert p.inserts[2].wall.tag == Tag(p.inserts, "wall", index=2)
    assert p.inserts[1].bottom.tag == Tag(p.inserts, "bottom", index=1)
    assert p.one.count == 1
    with pytest.raises(UnknownRoleError):
        p.one[0]
    assert p.listed.count == 2
    assert p.inserts.faces[3].tag == Tag(p.standoffs, "end", index=3)


def test_datum_offset_of_a_whole_pattern_stays_refused():
    """Carry-over decided by spec §3.3/§3.5: `Datum.offset(plane, h)` takes
    one frame (`Datum.offsets` is the datum pattern); only placement,
    `.on(pattern)`, places one per element."""

    class Above(Part):
        def build(self):
            self.levels = Datum.offsets(self.origin, [1 * mm, 2 * mm])
            self.bad = Datum.offset(self.levels, 5 * mm)

    with pytest.raises(ModelError) as info:
        Above().record()
    assert info.value.code == "bad-feature-args"


def test_holes_through_an_empty_list_names_through():
    with pytest.raises(ModelError) as info:
        Holes(1 * mm).through([])
    assert info.value.code == "bad-feature-args"
    assert "through() of an empty list" in info.value.message
    with pytest.raises(ModelError) as info:
        Sketch.rect(1 * mm, 1 * mm).on([])
    assert "on() of an empty list" in info.value.message


def test_on_instances_says_to_name_a_role():
    class Bare(Part):
        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 2 * mm)
            self.standoffs = Cylinder(2 * mm, 5 * mm).on(self.plate.top).at_each(CORNERS)
            self.caps = Cylinder(1 * mm, 1 * mm).on(self.standoffs[1:])

    with pytest.raises(ModelError) as info:
        Bare().record()
    assert info.value.code == "bad-feature-args"
    assert "[i.top for i in " in info.value.message
    assert "standoffs[1:]]" in info.value.message

    class One(Part):
        def build(self):
            self.plate = Box(30 * mm, 30 * mm, 2 * mm)
            self.standoffs = Cylinder(2 * mm, 5 * mm).on(self.plate.top).at_each(CORNERS)
            self.drill = Holes(1 * mm).through(self.standoffs[2])

    with pytest.raises(ModelError) as info:
        One().record()
    assert "standoffs[2].top" in info.value.message
