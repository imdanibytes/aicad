"""Patterns of parts (spec §3.5): `Post(...).at_each(poses)` and
`Post(...).on(pattern)` assign one instance per pose or target, named
`posts[i]` (0-based, list order), all of one class with one set of params.
An override on the pattern applies to every instance; an indexed override
is `bad-override`. Geometry and the cache are in
tests/test_part_pattern_cache.py."""
import pytest

import aicad
from aicad import Assembly, Box, Datum, Length, Part, mm
from aicad.core.graph import ModelError
from aicad.core.part import PartPattern
from aicad.core.pattern import PatternMixin
from aicad.project import Overrides


class Post(Part):
    height: Length = 1200 * mm

    def build(self):
        self.stock = Box(40 * mm, 40 * mm, self.height)


POSES = [(0 * mm, 0 * mm), (600 * mm, 0 * mm), (0 * mm, 300 * mm), (600 * mm, 300 * mm)]


class Bookshelf(Assembly):
    def build(self):
        self.posts = Post().at_each(POSES)


def _error(part) -> ModelError:
    with pytest.raises(aicad.core.graph.AicadError) as info:
        part.record()
    return info.value


def test_four_posts_are_four_children_named_by_index():
    shelf = Bookshelf()
    assert list(shelf.children) == ["posts[0]", "posts[1]", "posts[2]", "posts[3]"]
    assert shelf.children["posts[2]"].path == "bookshelf.posts[2]"
    assert isinstance(shelf.posts, PartPattern) and isinstance(shelf.posts, PatternMixin)
    assert shelf.posts.count == 4 and shelf.posts.path == "bookshelf.posts"
    assert shelf.posts[2] is shelf.children["posts[2]"]
    assert shelf.posts.instances == list(shelf.children.values())
    assert [p._name for p in shelf.posts] == ["posts[0]", "posts[1]", "posts[2]", "posts[3]"]
    for i, post in enumerate(shelf.posts):
        assert type(post) is Post and post._pattern == (shelf.posts, i)
        assert post.height == 1200 * mm
        assert post is not shelf.posts.prototype
    assert shelf.posts[-1] is shelf.posts[3]
    assert shelf.posts[1:3] == [shelf.posts[1], shelf.posts[2]]


def test_each_instance_is_placed_by_its_pose():
    shelf = Bookshelf()
    for post, (u, v) in zip(shelf.posts, POSES):
        placement = post._placement
        assert placement.ref is None and placement.poses is None
        assert placement.offset == (u.value, v.value)
        assert post._placed_by[0] == ".at_each()"


def test_poses_follow_an_on_placement():
    class Rack(Assembly):
        def build(self):
            self.level = Datum.offset(self.origin, 100 * mm)
            self.posts = Post().on(self.level, offset=(5 * mm, 0 * mm)).at_each([(0 * mm, 0 * mm), (10 * mm, 0 * mm)])

    rack = Rack()
    assert [p._placement.offset for p in rack.posts] == [(5.0, 0.0), (15.0, 0.0)]
    assert all(p._placement.ref is rack.level for p in rack.posts)


def test_an_index_past_the_end_is_unknown_role():
    shelf = Bookshelf()
    with pytest.raises(aicad.errors.UnknownRoleError) as info:
        shelf.posts[4]
    assert info.value.code == "unknown-role"
    assert "bookshelf.posts has 4 instances (0-3)" in info.value.message


def test_at_each_of_nothing_is_bad_feature_args():
    class Empty(Assembly):
        def build(self):
            self.posts = Post().at_each([])

    err = _error(Empty())
    assert err.code == "bad-feature-args" and "at_each() needs at least one pose" in err.message


def test_on_a_slice_of_datum_levels_makes_one_instance_per_datum():
    class Shelf(Assembly):
        def build(self):
            self.levels = Datum.offsets(self.origin, [0 * mm, 300 * mm, 600 * mm, 900 * mm, 1200 * mm])
            self.boards = Post().on(self.levels[1:])

    shelf = Shelf()
    assert list(shelf.children) == ["boards[0]", "boards[1]", "boards[2]", "boards[3]"]
    assert [str(b._placement.ref) for b in shelf.boards] == [f"shelf.levels[{i}]" for i in range(1, 5)]
    assert all(b._placed_by[0] == ".on()" for b in shelf.boards)


def test_on_a_whole_datum_pattern_and_on_a_list():
    class Shelf(Assembly):
        def build(self):
            self.levels = Datum.offsets(self.origin, [0 * mm, 300 * mm])
            self.a = Post().on(self.levels)
            self.b = Post().on([self.levels[1], self.levels[0]])

    shelf = Shelf()
    assert [str(p._placement.ref) for p in shelf.a] == ["shelf.levels[0]", "shelf.levels[1]"]
    assert [str(p._placement.ref) for p in shelf.b] == ["shelf.levels[1]", "shelf.levels[0]"]


def test_a_part_pattern_cannot_be_placed_again_or_follow_a_pattern():
    class Twice(Assembly):
        def build(self):
            self.posts = Post().at_each(POSES).at_each(POSES)

    class AfterOn(Assembly):
        def build(self):
            self.levels = Datum.offsets(self.origin, [0 * mm, 300 * mm])
            self.posts = Post().on(self.levels).at_each(POSES)

    assert _error(Twice()).code == "bad-feature-args"
    assert _error(AfterOn()).code == "bad-feature-args"


def test_part_has_no_count_property():
    """Part params named `count` must keep working (Task 5 carry-over)."""

    class Labeled(Part):
        count: Length = 3 * mm

        def build(self):
            self.plate = Box(10 * mm, 10 * mm, self.count)

    assert Labeled().count == 3 * mm
    assert Labeled(count=4 * mm).count == 4 * mm


def test_a_pattern_is_an_ordinary_attribute_name_and_rerecords():
    shelf = Bookshelf()
    shelf.record()
    shelf._reset()
    assert list(shelf.children) == ["posts[0]", "posts[1]", "posts[2]", "posts[3]"]


# --- overrides -----------------------------------------------------------------------------------------


def _build(raw: dict[str, str]):
    plan = Overrides(raw, "bookshelf")
    return aicad.build(plan.construct(Bookshelf), overrides=plan)


def test_an_override_on_the_pattern_sets_every_instance():
    result = _build({"bookshelf.posts.height": "1500mm"})
    assert result.ok, str(result)
    posts = result.built.part.posts
    assert [p.height for p in posts] == [1500 * mm] * 4


def test_an_indexed_override_is_bad_override():
    result = _build({"bookshelf.posts[0].height": "1500mm"})
    assert not result.ok
    (d,) = [d for d in result.diagnostics if d.level == "error"]
    assert d.code == "bad-override"
    assert d.path == "bookshelf.posts[0].height"
    assert str(d.message) == ("a pattern's instances share their params; override bookshelf.posts.height, or give "
                              "this part its own attribute")


def test_an_unknown_pattern_param_suggests_the_pattern_path():
    result = _build({"bookshelf.posts.heigth": "1500mm"})
    (d,) = [d for d in result.diagnostics if d.level == "error"]
    assert d.code == "unknown-param"
    assert "bookshelf.posts.height" in d.message and "posts[0]" not in d.message


class Foot(Part):
    w: Length = 10 * mm

    def build(self):
        self.pad = Box(self.w, self.w, 2 * mm)


class Leg(Assembly):
    def build(self):
        self.foot = Foot()


class Table(Assembly):
    def build(self):
        self.legs = Leg().at_each(POSES)


def test_a_pattern_override_reaches_parts_inside_every_instance():
    plan = Overrides({"table.legs.foot.w": "12mm"}, "table")
    result = aicad.build(plan.construct(Table), overrides=plan)
    assert result.ok, str(result)
    assert [leg.foot.w for leg in result.built.part.legs] == [12 * mm] * 4
    plan = Overrides({"table.legs[1].foot.w": "12mm"}, "table")
    result = aicad.build(plan.construct(Table), overrides=plan)
    (d,) = [d for d in result.diagnostics if d.level == "error"]
    assert d.code == "bad-override" and d.path == "table.legs[1].foot.w"
    assert "override table.legs.foot.w" in d.message
