"""X1 Task 3 (spec §2, §3): an exploded render moves each body by its world offset from the build orders, hides the
cables and belts unless asked, lists what it left in place, draws the plain picture at 0, and refuses section and
print_pose (and highlight, when anything moves). Review fixes: a shown cable rides with its moved sub-assembly, one
below the depth is drawn riding, at 0 none is listed; a turned sub-assembly's step is turned into the world."""
from dataclasses import replace

import pytest

from aicad import Assembly, build, build_order, deg, mm
from aicad.errors import AicadError
from aicad.explode import gap, shown
from aicad.kernel.build_order import orders_of
from aicad.kernel.exploded import explode_nodes, exploded_bodies
from aicad.kernel.faces import bounds
from aicad.kernel.render import render
from tests.test_build_order import Bench, Block, _order
from tests.test_states import Slide


class _Slide(Slide):
    uprights = False

    def checks(self):
        yield build_order(self)


def _near(got: dict, want: dict) -> None:
    assert set(got) == set(want), (got, want)
    for k, v in want.items():
        assert got[k] == pytest.approx(v, abs=1e-5), (k, got[k], v)


@pytest.fixture(scope="module")
def bench():
    r, c = _order(Bench)
    assert c.passed, c.message
    return r


class Outer(Assembly):
    def build(self):
        self.bench = Bench()

    def checks(self):
        yield build_order(self)


@pytest.fixture(scope="module")
def outer():
    return build(Outer(), level="heavy")


def _shift(before, after) -> dict:
    """`{path: (dx, dy, dz)}` of each body's bounding box between two body lists."""
    out = {}
    for (n, a), (m, b) in zip(before, after):
        assert n is m
        lo, lo2 = bounds(a.shape)[:3], bounds(b.shape)[:3]
        out[n.part.path] = tuple(round(y - x, 6) for x, y in zip(lo, lo2))
    return out


def test_explode_zero_draws_the_plain_picture_byte_for_byte(bench):
    plain = render(bench, views=("iso", "front"), size=(200, 150))
    zero = render(bench, views=("iso", "front"), size=(200, 150), explode=0)
    assert [v.png for v in zero] == [v.png for v in plain]


def test_an_exploded_render_differs(bench):
    plain = render(bench, views="iso", size=(200, 150))
    [v] = render(bench, views="iso", size=(200, 150), explode=1.0)
    assert v.png != plain[0].png
    assert v.not_exploded == ()  # every step of the bench has a way off


def test_each_body_moves_by_its_steps_offset(bench):
    """base stays put (step 1); the bracket and the lid, each on the base alone, lift their own shown distance (not
    the lid on the bracket's: it isn't on it); top, jointed to the lid alone, rides with it; a factor scales them."""
    [plan] = orders_of(bench)
    steps = {s.part: s for s in plan.steps}
    assert steps["lid"].supports == steps["bracket"].supports == ("base",)
    [node], _ = explode_nodes(bench.built, plans=[plan])
    assert node.size == pytest.approx(120.0, abs=0.01)  # the base plate's length
    # the bracket's sweep up meets the base's box (between its posts) but covers little of it: it passes nothing
    assert steps["bracket"].passes == steps["lid"].passes == ()
    c = {k: max([shown(s.travel, s.extent, node.size)] + [clr + gap(node.size) for _, clr in s.passes])
         for k, s in steps.items()}
    bodies = bench.built.bodies()
    for factor in (1.0, 2.5):
        moved, skipped = exploded_bodies(bench.built, bodies, factor, plans=[plan])
        d = _shift(bodies, moved)
        lid = c["lid"] * factor
        _near(d, {"bench.base": (0, 0, 0), "bench.bracket": (0, 0, c["bracket"] * factor),
                  "bench.lid": (0, 0, lid), "bench.top": (0, 0, lid)})
        assert skipped == []


def test_a_sub_assembly_moves_whole_then_its_own_plan_within(outer):
    plans = orders_of(outer)
    trav = {(p.node, s.part): s.travel for p in plans for s in p.steps}
    sizes = {n.path: n.size for n in explode_nodes(outer.built, plans=plans)[0]}
    lid = next(s for s in plans[1].steps if s.part == "lid")
    bodies = outer.built.bodies()
    moved, _ = exploded_bodies(outer.built, bodies, 1.0, plans=plans)
    d = _shift(bodies, moved)
    up = trav[("outer", "bench")]  # the bench is outer's only step: step 1 stays put
    assert up == pytest.approx(46.0, abs=1e-3) and d["outer.bench.base"] == pytest.approx((0, 0, 0))
    assert d["outer.bench.lid"] == pytest.approx((0, 0, shown(lid.travel, lid.extent, sizes["outer.bench"])), abs=1e-5)
    flat, _ = exploded_bodies(outer.built, bodies, 1.0, depth=1, plans=plans)
    assert all(v == pytest.approx((0, 0, 0)) for v in _shift(bodies, flat).values())


def test_the_adapter_names_children_and_rotations_as_explode_wants(outer):
    nodes, paths = explode_nodes(outer.built, result=outer)
    by = {n.path: n for n in nodes}
    assert set(by) == {"outer", "outer.bench"}
    assert by["outer.bench"].children == ("base", "bracket", "lid", "top")
    assert [s.part for s in by["outer.bench"].steps] == ["base", "bracket", "lid"]
    assert all(n.has_plan and n.passed for n in nodes) and not any(n.flexible for n in nodes)
    assert by["outer"].rotation == ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0))
    assert paths[id(outer.built.children["bench"].children["lid"])] == "outer.bench.lid"


def test_no_plan_is_reported_and_nothing_moves():
    r = build(Bench())  # build_order heavy alone: no plan at fast
    [v] = render(r, views="iso", size=(120, 90), explode=1.0)
    assert v.not_exploded == tuple((f"bench.{k}", "no build order") for k in ("base", "bracket", "lid", "top"))
    assert v.png == render(r, views="iso", size=(120, 90))[0].png


def test_a_cable_or_belt_is_hidden_unless_shown_and_never_moved(bench):
    """Plan.last names the children fitted last: flexible, so hidden by default and drawn in place when shown."""
    [plan] = orders_of(bench)
    plan = replace(plan, steps=plan.steps[:2], last=("lid",))  # the lid as if it were a belt
    bodies = bench.built.bodies()
    hidden, skipped = exploded_bodies(bench.built, bodies, 1.0, plans=[plan])
    assert [n.part.path for n, _ in hidden] == ["bench.base", "bench.bracket", "bench.top"]
    assert ("bench.lid", "cable or belt") in skipped and ("bench.top", "no build step") in skipped
    shown, _ = exploded_bodies(bench.built, bodies, 1.0, plans=[plan], show_flexible=True)
    assert _shift(bodies, shown)["bench.lid"] == (0, 0, 0)
    [v] = render(bench, views="iso", size=(120, 90), explode=1.0, plans=[plan])
    assert ("bench.lid", "cable or belt") in v.not_exploded


class Rig(Assembly):
    """Two benches side by side: the right goes on first, the left after it (off along +z), each by its own plan."""

    def build(self):
        self.left = Bench()
        self.right = Bench().at(200 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield build_order(self)


@pytest.fixture(scope="module")
def rig():
    r = build(Rig(), level="heavy")
    plans = {p.node: p for p in orders_of(r)}
    assert [s.part for s in plans["rig"].steps] == ["right", "left"]
    # the benches stand apart, so the left rests on nothing fitted before it: a co-base that stays put. Read as an
    # older record (supports unknown), it still comes off along +z
    top = plans["rig"]
    plans["rig"] = replace(top, steps=(top.steps[0], replace(top.steps[1], supports=None)))
    # the left bench's lid as if it were a belt: fitted last, no step of its own
    left = plans["rig.left"]
    plans["rig.left"] = replace(left, steps=left.steps[:2], last=("lid",))
    return r, list(plans.values())


def test_a_shown_cable_rides_with_its_moved_sub_assembly(rig):
    r, plans = rig
    bodies = r.built.bodies()
    hidden, skipped = exploded_bodies(r.built, bodies, 1.0, plans=plans)
    assert "rig.left.lid" not in [n.part.path for n, _ in hidden]
    assert ("rig.left.lid", "cable or belt") in skipped
    shown_, _ = exploded_bodies(r.built, bodies, 1.0, plans=plans, show_flexible=True)
    d = _shift(bodies, shown_)
    assert d["rig.left.base"][2] > 1 and d["rig.left.lid"] == pytest.approx(d["rig.left.base"])  # with its bench
    assert d["rig.left.bracket"][2] > d["rig.left.base"][2]  # the bracket pulled off within it; the lid not


def test_below_the_depth_a_cable_rides_with_its_sub_assembly_and_is_drawn(rig):
    r, plans = rig
    bodies = r.built.bodies()
    flat, skipped = exploded_bodies(r.built, bodies, 1.0, depth=1, plans=plans)
    d = _shift(bodies, flat)
    assert d["rig.left.lid"] == pytest.approx(d["rig.left.base"]) and d["rig.left.lid"][2] > 1
    assert d["rig.left.bracket"] == pytest.approx(d["rig.left.base"])  # its own level not pulled apart
    assert skipped == []


def test_at_zero_a_cable_is_drawn_and_not_listed(rig):
    r, plans = rig
    [v] = render(r, views="iso", size=(120, 90), explode=0, plans=plans)
    assert not [p for p, why in v.not_exploded if why == "cable or belt"]
    assert v.png == render(r, views="iso", size=(120, 90))[0].png


class Turned(Assembly):
    """The Slide turned 90 degrees about z: its carriage leaves along its own x, the world's y."""

    def build(self):
        self.slide = _Slide().at(0 * mm, 0 * mm, 0 * mm, turn=90 * deg)

    def checks(self):
        yield build_order(self)


def test_a_turned_sub_assemblys_local_x_step_moves_along_world_y():
    r = build(Turned(), level="heavy")
    plans = orders_of(r)
    car = next(s for p in plans if p.node == "turned.slide" for s in p.steps if s.part == "car")
    assert abs(car.direction[0]) == pytest.approx(1.0)  # along its own x
    size = {n.path: n.size for n in explode_nodes(r.built, plans=plans)[0]}["turned.slide"]
    bodies = r.built.bodies()
    moved, _ = exploded_bodies(r.built, bodies, 1.0, plans=plans)
    d = _shift(bodies, moved)["turned.slide.car"]
    c = shown(car.travel, car.extent, size)
    rail = _shift(bodies, moved)["turned.slide.rail"]  # it rides its rail (lifted off +z), then slides its own way
    assert car.supports == ("rail",) and rail[2] > 0
    assert d == pytest.approx((0.0, car.direction[0] * c, rail[2]), abs=1e-5)  # +x turned 90 about z is +y


def test_highlight_does_not_combine_with_a_moving_explode(bench):
    for h in ("bench.lid", "diagnostics"):
        with pytest.raises(AicadError) as e:
            render(bench, views="iso", size=(120, 90), explode=1.0, highlight=h)
        assert e.value.code == "bad-render-args"
    plain = render(bench, views="iso", size=(120, 90), highlight="bench.lid")
    assert render(bench, views="iso", size=(120, 90), explode=0, highlight="bench.lid")[0].png == plain[0].png


@pytest.mark.parametrize("kw", [
    {"explode": 1.0, "section": {"plane": "xy", "offset": 5}},
    {"explode": 0, "section": {"plane": "xy", "offset": 5}},
    {"explode": 1.0, "print_pose": True, "part": "bench.base"},
    {"explode": -1.0},
    {"explode": float("nan")},
    {"explode": 1.0, "explode_depth": 0},
])
def test_bad_combinations_are_refused(bench, kw):
    with pytest.raises(AicadError) as e:
        render(bench, views="iso", size=(120, 90), **kw)
    assert e.value.code == "bad-render-args"



class Solo(Assembly):
    """A sub-assembly of one part: no build order is given one part."""

    def build(self):
        from tests.reach.test_states import Lid

        self.piece = Lid()


class WithSolo(Assembly):
    def build(self):
        self.bench = Bench()
        self.solo = Solo().at(200 * mm, 0 * mm, 0 * mm)

    def checks(self):
        yield build_order(self)


def test_a_one_part_sub_assembly_is_its_own_base_not_reported():
    from aicad.explode import offsets

    r = build(WithSolo(), level="heavy")
    plans = orders_of(r)
    assert "with_solo.solo" not in {p.node for p in plans}  # no order for one part
    nodes, _ = explode_nodes(r.built, plans=plans, result=r)
    solo = next(n for n in nodes if n.path == "with_solo.solo")
    assert solo.has_plan and solo.passed and [s.part for s in solo.steps] == ["piece"]
    world, skipped = offsets(nodes, 1.0)
    assert not [p for p, _ in skipped if p.startswith("with_solo.solo")], skipped
    assert world["with_solo.solo.piece"] == world["with_solo.solo"]  # it moves only with its sub-assembly


def test_a_part_drawn_through_another_is_said_not_hidden(bench):
    """The lid's step as if it came off downwards: drawn into the base and the bracket under it, a pair each,
    which did not overlap as built. The plan as verified draws nothing through anything."""
    from aicad.replies import not_exploded_text

    [plan] = orders_of(bench)
    lid = next(s for s in plan.steps if s.part == "lid")
    down = replace(plan, steps=tuple(replace(s, direction=(0.0, 0.0, -1.0), travel=40.0) if s is lid else s
                                     for s in plan.steps))
    [v] = render(bench, views="iso", size=(120, 90), explode=1.0, plans=[down])
    assert ("bench.base", "bench.lid") in v.overlaps and all("bench.lid" in p or "bench.top" in p
                                                             for p in v.overlaps), v.overlaps
    assert render(bench, views="iso", size=(120, 90), explode=1.0)[0].overlaps == ()
    assert render(bench, views="iso", size=(120, 90), explode=0, plans=[down])[0].overlaps == ()
    assert not_exploded_text({"overlaps": [{"a": "bench.base", "b": "bench.lid"}]}) == [
        "overlaps in the exploded view: bench.base / bench.lid"]


def test_a_co_base_held_inside_an_earlier_parts_box_rides_with_it():
    """The table: a button's tongue sits in the apron's groove touching neither, so its step rests on nothing and was
    a co-base left in place while the apron was pulled away (`explode-iso.png` overlapped). Its box reaching into the
    apron's makes the apron its support: it rides with it, then comes off its own way."""
    from OCP.Bnd import Bnd_Box
    from OCP.gp import gp_Pnt

    from aicad.explode import ExplodeStep
    from aicad.kernel.exploded import _held

    def box(lo, hi):
        b = Bnd_Box()
        b.Add(gp_Pnt(*lo))
        b.Add(gp_Pnt(*hi))
        return b

    steps = (ExplodeStep("leg"), ExplodeStep("apron", direction=(0.0, -1.0, 0.0), travel=700.0, supports=("leg",)),
             ExplodeStep("button", direction=(1.0, 0.0, 0.0), travel=47.0, supports=()),
             ExplodeStep("foot", direction=(0.0, 0.0, -1.0), travel=20.0, supports=()))
    boxes = {"leg": box((0, 0, 0), (60, 60, 700)), "apron": box((10, 60, 500), (32, 900, 620)),
             "button": box((25, 300, 590), (70, 320, 610)),  # its tongue 7mm into the apron's box
             "foot": box((200, 200, 0), (220, 220, 10))}  # apart from everything: still a co-base
    held = _held(steps, boxes)
    assert held[2].supports == ("apron",) and held[3].supports == () and held[:2] == steps[:2]


class Cap(Block):
    SIZE = (20, 20, 20)


class Column(Block):
    SIZE = (20, 20, 60)


class Hood(Block):
    SIZE = (20, 20, 10)


class Stand(Assembly):
    """A post with a cap on it."""

    def build(self):
        self.post = Column()
        self.cap = Cap().at(0 * mm, 0 * mm, 60 * mm)

    def checks(self):
        yield build_order(self)


class Hooded(Assembly):
    """A hood on the stand's cap: it lifts off the stand, and the cap off its post at the stand's own level."""

    def build(self):
        self.stand = Stand()
        self.hood = Hood().at(0 * mm, 0 * mm, 80 * mm)

    def checks(self):
        yield build_order(self)


@pytest.mark.parametrize("factor", [0.5, 1.0, 2.0])
def test_a_part_goes_past_what_a_sub_assembly_was_pulled_out_to(factor):
    """#57: the hood's distance was worked out from the stand as placed, so the cap, pulled off inside the stand, was
    drawn through it."""
    r = build(Hooded(), level="heavy")
    bodies = r.built.bodies()
    moved, _, (found, unchecked) = exploded_bodies(r.built, bodies, factor, result=r, overlaps=True)
    assert found == () and unchecked == ()
    d = _shift(bodies, moved)
    assert d["hooded.stand.cap"][2] > 0
    assert d["hooded.hood"][2] > d["hooded.stand.cap"][2]


def test_a_pair_the_build_order_proved_clear_is_never_measured():
    """Straight along its own way off, a step's part meets nothing fitted before it: `crosses` isn't asked."""
    from aicad.explode import ExplodeNode, ExplodeStep, cleared, offsets

    up, out = (0.0, 0.0, 1.0), (1.0, 0.0, 0.0)
    boxes = {"a.tube": ((0, 0, 0), (50, 50, 50)), "a.rod": ((20, 20, 0), (30, 30, 60)),
             "a.arm": ((30, 20, 20), (45, 30, 30))}
    asked = []

    def crosses(p, q, move):
        asked.append((p, q))
        return True

    rod = ExplodeStep("rod", (), up, 20.0, ("tube",))
    [node] = cleared([ExplodeNode("a", steps=(ExplodeStep("tube"), rod))], boxes, crosses)
    assert asked == [] and node.steps[1].push == 0.0
    # carried up by the rod, then out sideways: through the tube's wall, which nothing proved
    arm = ExplodeStep("arm", (), out, 5.0, ("rod",))
    [node] = cleared([ExplodeNode("a", steps=(ExplodeStep("tube"), rod, arm))], boxes, crosses)
    assert set(asked) == {("a.arm", "a.tube"), ("a.arm", "a.rod")} or asked == [("a.arm", "a.tube")]
    assert 30 + offsets([node])[0]["a.arm"][0] == pytest.approx(50 + gap(None))  # past the tube's far side


def test_only_what_the_build_order_proved_is_taken_as_clear():
    """A step's way was swept past the parts fitted before it, for its travel: a part fitted later that stays put, or
    one farther along than that, is looked at (the plotter's carriage was drawn through its end block)."""
    from aicad.explode import ExplodeNode, ExplodeStep, cleared, offsets

    out = (1.0, 0.0, 0.0)
    boxes = {"a.rail": ((0, 0, 0), (100, 10, 10)), "a.car": ((0, 0, 10), (20, 10, 30)),
             "a.end": ((30, 0, 10), (40, 10, 30))}
    car, end = ExplodeStep("car", (), out, 30.0, ("rail",)), ExplodeStep("end", (), (0.0, 0.0, 1.0), 20.0, ())
    for steps, want in (((ExplodeStep("rail"), car, end), 40 + 10), ((ExplodeStep("rail"), end, car), 30)):
        [node] = cleared([ExplodeNode("a", steps=steps)], boxes, lambda p, q, move: "a.end" in (p, q))
        assert offsets([node])[0]["a.car"][0] == pytest.approx(want), steps


def test_a_part_that_comes_off_in_two_moves_is_looked_at():
    """Its last move was swept from where its first left it, not from its place (the PC case's supply, lifted off the
    base and then slid out over a standoff, was drawn through the standoff)."""
    from aicad.explode import ExplodeNode, ExplodeStep, cleared, offsets

    boxes = {"a.base": ((0, 0, 0), (100, 50, 2)), "a.post": ((40, 0, 2), (45, 10, 10)),
             "a.supply": ((60, 0, 4), (100, 50, 60))}
    for straight in (True, False):
        out = ExplodeStep("supply", (), (-1.0, 0.0, 0.0), 45.0, ("base",), straight=straight)
        [node] = cleared([ExplodeNode("a", steps=(ExplodeStep("base", ("post",)), out))], boxes,
                         lambda p, q, move: q == "a.post")
        moved = -offsets([node])[0]["a.supply"][0]
        assert moved == pytest.approx(45.0 if straight else 100 - 40 + gap(None))


def test_a_cable_in_an_opened_sub_assembly_hides_with_the_level_it_was_opened_into():
    """#189: its path has one more name than its level, and depth 1 left it drawn."""
    from types import SimpleNamespace
    from unittest.mock import patch

    from aicad.explode import ExplodeNode
    from aicad.kernel import exploded

    flex = SimpleNamespace(children={}, part=SimpleNamespace(path="root.sub.flex", kind="part"))
    sub = SimpleNamespace(children={"flex": flex}, part=SimpleNamespace(path="root.sub", kind="assembly"))
    root = SimpleNamespace(children={"sub": sub}, part=SimpleNamespace(path="root", kind="assembly"))
    paths = {id(root): "root", id(sub): "root.sub", id(flex): "root.sub.flex"}
    node = ExplodeNode("root", children=("sub.flex",), flexible=("sub.flex",))
    with patch.object(exploded, "explode_nodes", return_value=([node], paths)):
        for depth in (1, 2, None):
            assert exploded_bodies(root, [(flex, SimpleNamespace(shape=None))], 1.0, depth)[0] == [], depth
