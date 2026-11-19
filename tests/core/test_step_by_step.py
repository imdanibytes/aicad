"""Step-by-step creation (spec 2026-10-29-aicad-step-by-step-design.md §2): lists of children (C), `attach()` with
`at=` in the host's axes (B), and a child's outer face by its normal, `facing()` (A)."""
import pytest
from hypothesis import given, strategies as st

from aicad import Assembly, Box, Length, Part, attach, build, deg, mm, xyz
from aicad.core.graph import AicadError, ModelError
from aicad.core.part_class import NodeList
from aicad.kernel.evaluate import evaluate
from aicad.kernel.faces import bounds
from aicad.project import Overrides

TOL = 1e-6


class Post(Part):
    height: Length = 100 * mm

    def build(self):
        self.stock = Box(20 * mm, 20 * mm, self.height)
        self.port("foot", self.stock.bottom)


class Plate(Part):
    def build(self):
        self.slab = Box(300 * mm, 200 * mm, 10 * mm)
        self.boss = Box(40 * mm, 40 * mm, 5 * mm).on(self.slab.top, offset=(100 * mm, 0 * mm))
        self.port("top", self.slab.top)


def _box(built, name):
    return bounds(built.children[name].body.shape)


def _error(part) -> AicadError:
    with pytest.raises(AicadError) as info:
        evaluate(part)
    return info.value


# --- C: lists of children -----------------------------------------------------------------------------


def test_a_list_of_parts_names_each_and_keeps_its_own_params():
    class Rack(Assembly):
        def build(self):
            self.posts = [Post(height=h).at(x, 0 * mm) for x, h in ((0 * mm, 100 * mm), (50 * mm, 150 * mm))]

    rack = Rack()
    rack.record()
    assert isinstance(rack.posts, NodeList) and [p.path for p in rack.posts] == ["rack.posts[0]", "rack.posts[1]"]
    assert list(rack.children) == ["posts[0]", "posts[1]"]
    built = evaluate(rack)
    assert _box(built, "posts[1]")[5] == pytest.approx(150, abs=TOL)
    assert _box(built, "posts[0]")[5] == pytest.approx(100, abs=TOL)


def test_a_list_items_own_override_applies_after_the_lists():
    class Rack(Assembly):
        def build(self):
            self.posts = [Post().at(x, 0 * mm) for x in (0 * mm, 50 * mm, 100 * mm)]

    plan = Overrides({"rack.posts.height": "10mm", "rack.posts[2].height": "30mm"}, "rack")
    rack = plan.construct(Rack)
    result = build(rack, overrides=plan, checks=False)
    assert result.ok, result
    assert [p.height.value for p in rack.posts] == [10, 10, 30]


class Wall(Assembly):
    def build(self):
        self.studs = [Post().at(x, 0 * mm) for x in (0 * mm, 50 * mm, 100 * mm)]


@pytest.mark.parametrize("key, want", [
    ("shed.walls[1].studs[2].height", [[100, 100, 100], [100, 100, 30]]),
    ("shed.walls[1].studs.height", [[100, 100, 100], [30, 30, 30]]),
    ("shed.walls.studs[2].height", [[100, 100, 30], [100, 100, 30]]),
    ("shed.walls.studs.height", [[30, 30, 30], [30, 30, 30]]),
])
def test_nested_lists_take_a_key_indexed_at_any_level(key, want):
    class Shed(Assembly):
        def build(self):
            self.walls = [Wall().at(0 * mm, y) for y in (0 * mm, 500 * mm)]

    plan = Overrides({key: "30mm"}, "shed")
    shed = plan.construct(Shed)
    result = build(shed, overrides=plan, checks=False)
    assert result.ok, result
    assert [[s.height.value for s in w.studs] for w in shed.walls] == want


def test_a_pattern_of_assemblies_with_lists_takes_the_patterns_key_not_an_instances():
    class Rack(Assembly):
        def build(self):
            self.walls = Wall().at_each([(0 * mm, 0 * mm), (0 * mm, 500 * mm)])

    plan = Overrides({"rack.walls.studs[2].height": "30mm"}, "rack")
    rack = plan.construct(Rack)
    assert build(rack, overrides=plan, checks=False).ok
    assert [[s.height.value for s in w.studs] for w in rack.walls.instances] == [[100, 100, 30], [100, 100, 30]]
    plan = Overrides({"rack.walls[1].studs[2].height": "30mm"}, "rack")
    result = build(plan.construct(Rack), overrides=plan, checks=False)
    assert [d.code for d in result.diagnostics if d.level == "error"] == ["bad-override"]


def test_a_kit_node_of_a_list_of_kit_calls_is_overridden_by_its_own_path():
    """`top_ties[0]_anchor`'s index is part of its name: no pattern's, so not stripped (and not refused)."""
    from aicad.project import _segments_match, _unindexed

    assert _unindexed("shed.l_wall.top_ties[0]_anchor") == "shed.l_wall.top_ties[0]_anchor"
    path = "shed.l_wall.top_ties[0]_anchor".split(".")
    assert _segments_match(path, path, (False,) * 3) == "ok"
    assert _segments_match("shed.l_wall.top_ties_anchor".split("."), path, (False,) * 3) is None


def test_a_list_holding_a_part_already_assigned_is_a_container_as_before():
    class Rack(Assembly):
        def build(self):
            self.a = Post()
            self.both = [self.a, Post()]

    with pytest.raises(ModelError, match="records nothing"):
        Rack().record()


# --- B: attach -------------------------------------------------------------------------------------------


def test_attach_puts_the_port_at_a_point_in_the_hosts_axes_wherever_the_host_stands():
    class Stand(Assembly):
        def build(self):
            self.base = Plate().at(10 * mm, 20 * mm, 5 * mm, turn=90 * deg)
            self.post = Post()
            attach(self.post.foot, to=self.base.top, at=xyz(x=-100 * mm, y=50 * mm))

    box = _box(evaluate(Stand()), "post")
    # the base's (-100, 50) turned 90deg is (-50, -100), moved by (10, 20); its top is at 5 + 10
    assert box[0] + 10 == pytest.approx(-40, abs=TOL) and box[1] + 10 == pytest.approx(-80, abs=TOL)
    assert box[2] == pytest.approx(15, abs=TOL)


def test_attach_is_a_joint_with_its_gap_along_the_normal():
    class Stand(Assembly):
        def build(self):
            self.base = Plate()
            self.post = Post()
            attach(self.post.foot, to=self.base.top, gap=2 * mm)

    stand = Stand()
    stand.record()
    (j,) = stand.joints
    assert j.offset == (0.0, 0.0, 2.0) and j._how == "attach()"
    assert _box(evaluate(stand), "post")[2] == pytest.approx(12, abs=TOL)


def test_attach_at_takes_a_point():
    class Stand(Assembly):
        def build(self):
            self.base = Plate()
            self.post = Post()
            attach(self.post.foot, to=self.base.top, at=(1 * mm, 2 * mm))

    with pytest.raises(ModelError, match="xyz"):
        Stand().record()


# --- A: facing --------------------------------------------------------------------------------------------


def test_facing_is_the_outermost_face_and_at_picks_the_one_under_a_point():
    class Stand(Assembly):
        def build(self):
            self.base = Plate()
            self.on_boss = Post()
            attach(self.on_boss.facing("-z"), to=self.base.facing("+z"))
            self.on_slab = Post()
            attach(self.on_slab.facing("-z"), to=self.base.facing("+z"), at=xyz(x=-100 * mm, y=0 * mm))

    built = evaluate(Stand())
    boss, slab = _box(built, "on_boss"), _box(built, "on_slab")
    assert boss[2] == pytest.approx(15, abs=TOL) and (boss[0] + boss[3]) / 2 == pytest.approx(100, abs=TOL)
    assert slab[2] == pytest.approx(10, abs=TOL) and (slab[0] + slab[3]) / 2 == pytest.approx(-100, abs=TOL)


def test_facing_a_side_puts_face_against_face():
    class Stand(Assembly):
        def build(self):
            self.base = Plate()
            self.post = Post(height=20 * mm)
            attach(self.post.facing("-x"), to=self.base.facing("+x"))

    box = _box(evaluate(Stand()), "post")
    assert box[0] == pytest.approx(150, abs=TOL) and box[3] == pytest.approx(170, abs=TOL)
    assert (box[2] + box[5]) / 2 == pytest.approx(5, abs=TOL)


def test_two_faces_equally_outermost_need_at():
    class Feet(Part):
        def build(self):
            self.slab = Box(100 * mm, 40 * mm, 10 * mm)
            self.a = Box(10 * mm, 10 * mm, 5 * mm).on(self.slab.top, offset=(-40 * mm, 0 * mm))
            self.b = Box(10 * mm, 10 * mm, 5 * mm).on(self.slab.top, offset=(40 * mm, 0 * mm))

    class Stand(Assembly):
        def build(self):
            self.feet = Feet()
            self.post = Post()
            attach(self.post.foot, to=self.feet.facing("+z"))

    err = _error(Stand())
    assert err.code == "reference-cardinality" and "say which with at=" in str(err)


def test_facing_in_a_parts_own_build_is_refused():
    class Own(Part):
        def build(self):
            self.slab = Box(10 * mm, 10 * mm, 1 * mm)
            self.port("top", self.facing("+z"))

    with pytest.raises(ModelError, match="by its feature"):
        Own().record()


def test_facing_a_direction_with_no_face_says_so():
    class Stand(Assembly):
        def build(self):
            self.base = Plate()
            self.post = Post()
            attach(self.post.foot, to=self.base.facing((1, 1, 0)))

    err = _error(Stand())
    assert err.code == "reference-cardinality" and "no flat face facing" in str(err)


def test_facing_reads_the_body_as_cut_by_the_assembly():
    """A post attached to a plate's top, at the middle of a 2mm pocket the assembly cut there, stands on its floor."""
    from aicad.core.boolean import Cut, Tool

    class Pocket(Tool):
        approach = "-z"

        def build(self):
            self.body = Box(60 * mm, 60 * mm, 4 * mm)

    class Stand(Assembly):
        def build(self):
            self.base = Plate()
            self.pocket = Pocket().at(0 * mm, 0 * mm, 8 * mm)
            self.pocketed = Cut(self.base, by=self.pocket)
            self.post = Post()
            attach(self.post.foot, to=self.base.facing("+z", at=xyz(x=0 * mm, y=0 * mm)))

    assert bounds(evaluate(Stand()).children["post"].body.shape)[2] == pytest.approx(8, abs=1e-4)


@given(x=st.integers(-140, 140), y=st.integers(-90, 90), turn=st.sampled_from([0, 90, 180, 270]))
def test_fuzz_attach_lands_on_the_point_in_the_hosts_axes(x, y, turn):
    class Stand(Assembly):
        def build(self):
            self.base = Plate().at(7 * mm, -3 * mm, 0 * mm, turn=turn * deg)
            self.post = Post()
            attach(self.post.facing("-z"), to=self.base.facing("+z", at=xyz(x=-140 * mm, y=0 * mm)),
                   at=xyz(x=x * mm, y=y * mm))

    box = _box(evaluate(Stand()), "post")
    import math

    c, s = math.cos(math.radians(turn)), math.sin(math.radians(turn))
    want = (7 + c * x - s * y, -3 + s * x + c * y)
    assert ((box[0] + box[3]) / 2, (box[1] + box[4]) / 2) == pytest.approx(want, abs=1e-5)
    assert box[2] == pytest.approx(10, abs=TOL)


# --- the monitor stand: Daniel's sentence as an example -----------------------------------------------------------


def test_the_monitor_stand_builds_clean_with_its_parts_where_its_steps_say():
    from pathlib import Path

    from aicad.project import build_file

    examples = Path(__file__).resolve().parents[2] / "examples"
    result = build_file("monitor_stand.py", root=examples)
    assert result.ok and all(c.passed for c in result.checks), str(result)
    assert not [d for d in result.diagnostics if d.level in ("error", "warning")], str(result)
    rail, head = (bounds(result.built.children[n].body.shape) for n in ("rail", "head"))
    # the rail on the base's left taps (x -110, y 0), standing on its 12mm top
    assert ((rail[0] + rail[3]) / 2, (rail[1] + rail[4]) / 2, rail[2]) == pytest.approx((-110, 0, 12), abs=1e-4)
    # the head's boss on the rail's front (-y) face, 60mm under its top
    assert head[4] == pytest.approx(rail[1], abs=1e-4)
    assert (head[2] + head[5]) / 2 == pytest.approx(rail[5] - 60, abs=1e-4)
