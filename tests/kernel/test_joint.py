"""Joints (spec §3.6; the joints half of §8.8's joints and placements row):
the moving port's frame lands on the anchor's point `offset` = (u, v, n) in
the anchor frame, facing it (n -> -n, v kept, u -> -u), turned `turn` about
the anchor's n; `flip=True` makes the frames coincide. Placement accuracy is
1e-6 mm."""
import itertools

import pytest

from aicad import Assembly, Box, Datum, Part, deg, joint, mate, mm
from aicad.core.graph import ModelError
from aicad.kernel.evaluate import _placement_order, evaluate, port_frame
from aicad.kernel.faces import bounds, plane_normal
from aicad.kernel.frames import Frame

TOL = 1e-6


def assert_frame(got: Frame, want: Frame, tol: float = TOL):
    for a, b in zip((got.origin, got.u, got.v, got.n), (want.origin, want.u, want.v, want.n)):
        assert a == pytest.approx(b, abs=tol)


class Base(Part):
    def build(self):
        self.slab = Box(40 * mm, 40 * mm, 4 * mm)
        self.port("top_port", self.slab.top)
        self.port("front_port", self.slab.front)


class Block(Part):
    def build(self):
        self.body = Box(20 * mm, 10 * mm, 10 * mm)
        self.port("bottom_port", self.body.bottom)
        self.port("top_port", self.body.top)


# --- offset, turn, flip -------------------------------------------------------------------------------


def test_offset_puts_the_bottom_centre_at_top_centre_plus_5u_plus_2n():
    class Kit(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()
            joint(self.base.top_port, self.block.bottom_port, offset=(5 * mm, 0 * mm, 2 * mm))

    kit = Kit()
    built = evaluate(kit)
    top = port_frame(built, kit.base.top_port)
    bottom = port_frame(built, kit.block.bottom_port)
    assert bottom.origin == pytest.approx(top.point(5, 0, 2), abs=TOL)
    assert bottom.n == pytest.approx(tuple(-c for c in top.n), abs=TOL)  # faces opposed
    assert bottom.v == pytest.approx(top.v, abs=TOL) and bottom.u == pytest.approx(tuple(-c for c in top.u), abs=TOL)
    assert bounds(built.children["block"].body.shape) == pytest.approx((-5, -5, 6, 15, 5, 16), abs=TOL)
    record = built.placement_of("block")
    assert record["by"] == "joint" and record["anchor"] == "kit.base.top_port"
    assert record["moving"] == "kit.block.bottom_port"
    assert record["offset"] == [{"value": 5.0, "unit": "mm"}, {"value": 0.0, "unit": "mm"}, {"value": 2.0, "unit": "mm"}]
    assert record["turn"] == {"value": 0.0, "unit": "deg"} and record["flip"] is False


def test_turn_rotates_counterclockwise_about_the_anchor_normal():
    class Kit(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()
            joint(self.base.top_port, self.block.bottom_port, turn=90 * deg)

    kit = Kit()
    built = evaluate(kit)
    # seen from +z (the anchor's n), the block's +x turned onto +y
    assert_frame(built.frame_of(kit.block.origin), Frame((0, 0, 4), (0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    assert bounds(built.children["block"].body.shape) == pytest.approx((-5, -10, 4, 5, 10, 14), abs=TOL)
    assert built.placement_of("block")["turn"] == {"value": 90.0, "unit": "deg"}


def test_turn_on_a_side_face_is_about_that_faces_normal():
    class Kit(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()
            joint(self.base.front_port, self.block.bottom_port, turn=30 * deg)

    kit = Kit()
    built = evaluate(kit)
    front = port_frame(built, kit.base.front_port)
    want = Frame(front.origin, front.u, front.v, front.n).turned(30).flipped()
    assert_frame(port_frame(built, kit.block.bottom_port), want)


class Marked(Part):
    def build(self):
        self.body = Box(6 * mm, 6 * mm, 6 * mm)
        self.frame = Datum.frame(at=(1 * mm, 2 * mm, 3 * mm), normal="+x", turn=10 * deg)
        self.port("mark", self.frame)


def test_flip_of_a_datum_port_onto_a_datum_makes_the_frames_coincide():
    class Kit(Assembly):
        def build(self):
            self.dock = Datum.frame(at=(10 * mm, 0 * mm, 5 * mm), normal="+y", turn=30 * deg)
            self.m = Marked()
            joint(self.dock, self.m.mark, flip=True)

    kit = Kit()
    built = evaluate(kit)
    assert_frame(built.frame_of(kit.m.frame), built.frame_of(kit.dock))
    assert_frame(port_frame(built, kit.m.mark), built.frame_of(kit.dock))
    assert built.placement_of("m")["flip"] is True


def test_flip_with_an_offset_and_turn():
    class Kit(Assembly):
        def build(self):
            self.dock = Datum.frame(at=(10 * mm, 0 * mm, 5 * mm), normal="+y")
            self.m = Marked()
            joint(self.dock, self.m.mark, offset=(1 * mm, 2 * mm, 3 * mm), turn=45 * deg, flip=True)

    kit = Kit()
    built = evaluate(kit)
    dock = built.frame_of(kit.dock)
    want = Frame(dock.point(1, 2, 3), dock.u, dock.v, dock.n).turned(45)
    assert_frame(built.frame_of(kit.m.frame), want)


def test_a_positive_n_offset_leaves_a_gap():
    class Kit(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()
            joint(self.base.top_port, self.block.bottom_port, offset=(0 * mm, 0 * mm, 3 * mm))

    built = evaluate(Kit())
    assert bounds(built.children["block"].body.shape)[2] == pytest.approx(7, abs=TOL)


def test_a_datum_port_forwarded_through_an_assembly():
    class Sub(Assembly):
        def build(self):
            self.m = Marked()
            self.port("mark", self.m.mark)

    class Kit(Assembly):
        def build(self):
            self.dock = Datum.frame(at=(0 * mm, 0 * mm, 20 * mm))
            self.sub = Sub()
            joint(self.dock, self.sub.mark)

    kit = Kit()
    built = evaluate(kit)
    dock = built.frame_of(kit.dock)
    assert_frame(port_frame(built, kit.sub.mark), dock.flipped())


def test_an_origin_port_joints_the_child_by_its_origin():
    class Exposed(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.port("origin", self.origin)

    class Kit(Assembly):
        def build(self):
            self.level = Datum.offset(self.origin, 50 * mm)
            self.e = Exposed()
            joint(self.level, self.e.origin, flip=True)

    kit = Kit()
    built = evaluate(kit)
    assert_frame(built.frame_of(kit.e.origin), built.frame_of(kit.level))


def test_a_selector_port_joints():
    class Post(Part):
        def build(self):
            self.post = Box(4 * mm, 4 * mm, 10 * mm)
            self.port("floor", self.post.face("-z"))

    class Kit(Assembly):
        def build(self):
            self.base = Base()
            self.p = Post()
            joint(self.base.top_port, self.p.floor, offset=(3 * mm, 0 * mm, 0 * mm))

    kit = Kit()
    built = evaluate(kit)
    assert bounds(built.children["p"].body.shape) == pytest.approx((1, -2, 4, 5, 2, 14), abs=TOL)


# --- 1d mates -----------------------------------------------------------------------------------------


def test_a_mate_places_exactly_as_a_plain_joint():
    class ByMate(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()
            mate(self.base.front_port, self.block.bottom_port)

    class ByJoint(Assembly):
        def build(self):
            self.base = Base()
            self.block = Block()
            joint(self.base.front_port, self.block.bottom_port)

    a, b = evaluate(ByMate()), evaluate(ByJoint())
    assert bounds(a.children["block"].body.shape) == pytest.approx(bounds(b.children["block"].body.shape), abs=TOL)
    # 1d's rule: the moving face centre on the anchor's, normals opposed
    assert bounds(a.children["block"].body.shape) == pytest.approx((-10, -30, -3, 10, -20, 7), abs=TOL)


# --- chains and cycles --------------------------------------------------------------------------------


@pytest.mark.parametrize("order", list(itertools.permutations("abc")))
def test_a_chain_lands_the_same_in_any_declaration_order(order):
    class Chain(Assembly):
        def build(self):
            self.base = Base().at(10 * mm, 0 * mm, turn=20 * deg)
            self.a, self.b, self.c = Block(), Block(), Block()
            steps = {
                "a": lambda: joint(self.base.top_port, self.a.bottom_port, turn=15 * deg),
                "b": lambda: joint(self.a.top_port, self.b.bottom_port, offset=(2 * mm, 0 * mm, 1 * mm)),
                "c": lambda: joint(self.b.top_port, self.c.bottom_port, turn=90 * deg),
            }
            for name in order:
                steps[name]()

    chain = Chain()
    built = evaluate(chain)
    got = [built.frame_of(chain.c.origin)]
    a_top = port_frame(built, chain.a.top_port)
    b_bottom = port_frame(built, chain.b.bottom_port)
    assert b_bottom.origin == pytest.approx(a_top.point(2, 0, 1), abs=TOL)
    b_top = port_frame(built, chain.b.top_port)
    assert_frame(port_frame(built, chain.c.bottom_port),
                 Frame(b_top.origin, b_top.u, b_top.v, b_top.n).turned(90).flipped())
    expected = _chain_reference()
    assert_frame(got[0], expected)
    assert [s[0] for s in _placement_order(chain)].count("joint") == 3


def _chain_reference() -> Frame:
    class Chain(Assembly):
        def build(self):
            self.base = Base().at(10 * mm, 0 * mm, turn=20 * deg)
            self.a, self.b, self.c = Block(), Block(), Block()
            joint(self.base.top_port, self.a.bottom_port, turn=15 * deg)
            joint(self.a.top_port, self.b.bottom_port, offset=(2 * mm, 0 * mm, 1 * mm))
            joint(self.b.top_port, self.c.bottom_port, turn=90 * deg)

    chain = Chain()
    return evaluate(chain).frame_of(chain.c.origin)


def test_a_joint_cycle_is_joint_cycle():
    class Loop(Assembly):
        def build(self):
            self.a, self.b = Block(), Block()
            joint(self.a.top_port, self.b.bottom_port)
            joint(self.b.top_port, self.a.bottom_port)

    with pytest.raises(ModelError) as info:
        evaluate(Loop())
    assert info.value.code == "joint-cycle"
    assert info.value.message == "joint cycle: loop.b -> loop.a -> loop.b"


def test_a_cycle_through_a_placement_is_joint_cycle():
    class Loop(Assembly):
        def build(self):
            self.a, self.b = Block(), Block()
            self.a.on(self.b.top_port)
            joint(self.a.top_port, self.b.bottom_port)

    with pytest.raises(ModelError) as info:
        evaluate(Loop())
    assert info.value.code == "joint-cycle" and info.value.message.startswith("placement cycle: ")


# --- selectors under joint turns (§8.8 scoped selectors row) ------------------------------------------


def test_a_jointed_and_turned_part_resolves_its_selector_to_its_modelled_start():
    class Post(Part):
        def build(self):
            self.post = Box(4 * mm, 6 * mm, 10 * mm)
            self.port("foot", self.post.face("-z"))

    class Kit(Assembly):
        def build(self):
            self.base = Base()
            self.p = Post()
            joint(self.base.front_port, self.p.foot, turn=35 * deg)

    kit = Kit()
    built = evaluate(kit)
    post = kit.p.post
    assert built.selected(post.face("-z")).tag == post.start.tag
    assert built.selected(post.face("+z")).tag == post.end.tag
    # in the world the foot faces +y now (against the base's front, which faces -y)
    assert plane_normal(built.faces(post.face("-z")).one().face) == pytest.approx((0, 1, 0), abs=1e-9)


# --- a bookshelf-style datum anchor -------------------------------------------------------------------


def test_a_datum_anchor_stands_a_panel_upright_at_the_back():
    width, depth, span, foot, t = 800.0, 300.0, 1200.0, 40.0, 12.0

    class Panel(Part):
        def build(self):
            self.board = Box(width * mm, span * mm, t * mm)
            self.port("face", self.board.bottom)

    class Shelf(Assembly):
        def build(self):
            # the back plane: at the back (y = depth/2), facing into the shelf
            self.back_plane = Datum.frame(at=(0 * mm, depth / 2 * mm, 0 * mm), normal="-y")
            self.back = Panel()
            joint(self.back_plane, self.back.face, offset=(0 * mm, (foot + span / 2) * mm, 0 * mm))

    shelf = Shelf()
    built = evaluate(shelf)
    assert bounds(built.children["back"].body.shape) == pytest.approx(
        (-width / 2, depth / 2 - t, foot, width / 2, depth / 2, foot + span), abs=TOL)


# --- fix round 1 --------------------------------------------------------------------------------------


def test_the_offset_is_in_the_anchor_parts_own_axes_after_at_and_turn():
    class Kit(Assembly):
        def build(self):
            self.base = Base().at(100 * mm, 0 * mm, 0 * mm, turn=90 * deg)
            self.block = Block()
            joint(self.base.top_port, self.block.bottom_port, offset=(5 * mm, 0 * mm, 0 * mm))

    kit = Kit()
    built = evaluate(kit)
    # the base's top u is its own +x, turned onto world +y: 5mm along u is +y
    assert port_frame(built, kit.block.bottom_port).origin == pytest.approx((100, 5, 4), abs=TOL)
    assert bounds(built.children["block"].body.shape) == pytest.approx((95, -5, 4, 105, 15, 14), abs=TOL)


def test_a_datum_on_a_childs_origin_port():
    class Exposed(Part):
        def build(self):
            self.body = Box(10 * mm, 10 * mm, 10 * mm)
            self.port("origin", self.origin)

    class Kit(Assembly):
        def build(self):
            self.a = Exposed().at(50 * mm, 0 * mm, turn=90 * deg)
            self.lvl = Datum.offset(self.a.origin, 5 * mm)

    kit = Kit()
    built = evaluate(kit)
    assert_frame(built.frame_of(kit.lvl), Frame((50, 0, 5), (0, 1, 0), (-1, 0, 0), (0, 0, 1)))
