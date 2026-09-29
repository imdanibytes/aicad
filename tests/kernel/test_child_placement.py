"""Placing child parts (spec §3.3; the placements half of §8.8's joints and
placements row): `.at(x, y, z, turn)` and `.on(ref, offset, lift, turn)`
put the child's origin frame onto the target frame, co-directed, in the
parent's frame. Chains through ports are placed in dependency order, and a
child's `local_body` stays as modelled."""
import math

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from aicad import Assembly, Box, Datum, Part, deg, mm
from aicad.kernel.evaluate import _placement_order, evaluate
from aicad.kernel.faces import bounds
from aicad.kernel.frames import WORLD, Frame, frame_from_normal, placement_transform

TOL = 1e-6


class Bracket(Part):
    def build(self):
        self.base = Box(40 * mm, 20 * mm, 4 * mm)
        self.upright = Box(40 * mm, 4 * mm, 30 * mm).on(self.base.top, offset=(0 * mm, 8 * mm))
        self.port("shelf", self.upright.front)
        self.port("top", self.upright.top)


def assert_frame(got: Frame, want: Frame, tol: float = TOL):
    for a, b in zip((got.origin, got.u, got.v, got.n), (want.origin, want.u, want.v, want.n)):
        assert a == pytest.approx(b, abs=tol)


def test_at_moves_the_childs_body_by_its_offset():
    class Shelf(Assembly):
        def build(self):
            self.left = Bracket()
            self.right = Bracket().at(600 * mm, 0 * mm, 0 * mm)

    built = evaluate(Shelf())
    left, right = built.children["left"], built.children["right"]
    assert bounds(right.body.shape) == pytest.approx(
        tuple(c + (600 if i % 3 == 0 else 0) for i, c in enumerate(bounds(left.body.shape))), abs=TOL)
    assert left.placement is None
    assert built.placement_of("left") == {"by": "origin"}
    record = built.placement_of("right")
    assert record["by"] == "at" and record["source"].endswith(f"test_child_placement.py:{Shelf.build.__code__.co_firstlineno + 2}")
    assert record["at"] == [{"value": 600.0, "unit": "mm"}, {"value": 0.0, "unit": "mm"}, {"value": 0.0, "unit": "mm"}]
    assert record["turn"] == {"value": 0.0, "unit": "deg"}


def test_at_with_a_turn_turns_plus_x_onto_plus_y():
    class Shelf(Assembly):
        def build(self):
            self.b = Bracket().at(0 * mm, 0 * mm, turn=90 * deg)

    shelf = Shelf()
    built = evaluate(shelf)
    frame = built.frame_of(shelf.b.origin)
    assert_frame(frame, Frame((0, 0, 0), (0, 1, 0), (-1, 0, 0), (0, 0, 1)))
    x0, y0, _, x1, y1, _ = bounds(built.children["b"].body.shape)
    assert (x1 - x0, y1 - y0) == pytest.approx((20, 40), abs=1e-3)


def test_on_a_datum_puts_the_origin_there_co_directed():
    class Rack(Assembly):
        def build(self):
            self.tilt = Datum.frame(at=(5 * mm, 6 * mm, 7 * mm), normal="+x", turn=20 * deg)
            self.levels = Datum.offsets(self.tilt, [10 * mm, 20 * mm, 30 * mm])
            self.shelf = Bracket().on(self.levels[2])

    rack = Rack()
    built = evaluate(rack)
    assert_frame(built.frame_of(rack.shelf.origin), built.frame_of(rack.levels[2]))
    record = built.placement_of("shelf")
    assert record["by"] == "on" and record["ref"] == "rack.levels[2]"
    assert record["offset"] == [{"value": 0.0, "unit": "mm"}] * 2 and record["lift"] == {"value": 0.0, "unit": "mm"}


def test_on_a_childs_port_lands_offset_and_lifted():
    class Shelf(Assembly):
        def build(self):
            self.left = Bracket().at(100 * mm, 50 * mm, 0 * mm, turn=30 * deg)
            self.board = Bracket().on(self.left.shelf, offset=(10 * mm, 0 * mm), lift=5 * mm)

    shelf = Shelf()
    built = evaluate(shelf)
    port = built.frame_of(shelf.left.shelf.ref)
    assert_frame(built.frame_of(shelf.board.origin), port.placed((10.0, 0.0), 5.0))
    assert built.placement_of("board")["ref"] == "shelf.left.shelf"


@pytest.mark.parametrize("order", ["abc", "cba", "bca", "cab"])
def test_chains_through_ports_place_in_dependency_order(order):
    # `self.b` must exist before `self.c` can name its port, so the child is
    # created first and placed later where the order needs it.
    class Chain(Assembly):
        def build(self):
            self.a, self.b, self.c = Bracket(), Bracket(), Bracket()
            steps = {
                "a": lambda: self.a.at(10 * mm, 20 * mm, 0 * mm, turn=45 * deg),
                "b": lambda: self.b.on(self.a.top, turn=90 * deg),
                "c": lambda: self.c.on(self.b.shelf, lift=2 * mm),
            }
            for name in order:
                steps[name]()

    chain = Chain()
    built = evaluate(chain)
    assert [s[1].name for s in _placement_order(chain) if s[0] == "place"] == ["a", "b", "c"]
    a = built.frame_of(chain.a.origin)
    assert_frame(a, WORLD.placed((10.0, 20.0), 0.0, 45.0))
    b = built.frame_of(chain.b.origin)
    assert_frame(b, built.frame_of(chain.a.top.ref).placed(turn=90.0))
    assert_frame(built.frame_of(chain.c.origin), built.frame_of(chain.b.shelf.ref).placed(lift=2.0))


def test_a_placement_cycle_is_joint_cycle():
    from aicad.core.graph import ModelError

    class Loop(Assembly):
        def build(self):
            self.a, self.b = Bracket(), Bracket()
            self.a.on(self.b.top)
            self.b.on(self.a.top)

    with pytest.raises(ModelError) as info:
        evaluate(Loop())
    assert info.value.code == "joint-cycle" and "loop.a" in info.value.message


def test_an_assembly_datum_on_a_childs_port_follows_the_child():
    class Rack(Assembly):
        def build(self):
            self.a = Bracket().at(50 * mm, 0 * mm, 0 * mm)
            self.above = Datum.offset(self.a.top, 10 * mm)
            self.b = Bracket().on(self.above)

    rack = Rack()
    built = evaluate(rack)
    top = built.frame_of(rack.a.top.ref)
    assert_frame(built.frame_of(rack.above), top.moved_along(10.0))
    assert_frame(built.frame_of(rack.b.origin), top.moved_along(10.0))


def test_placement_leaves_every_local_body_as_modelled():
    class Shelf(Assembly):
        def build(self):
            self.left = Bracket().at(100 * mm, 50 * mm, 7 * mm, turn=30 * deg)
            self.board = Bracket().on(self.left.shelf, offset=(10 * mm, 0 * mm), lift=5 * mm)

    alone = bounds(evaluate(Bracket()).body.shape)
    built = evaluate(Shelf())
    for child in built.children.values():
        assert bounds(child.local_body.shape) == pytest.approx(alone, abs=TOL)
        assert bounds(child.body.shape) != pytest.approx(alone, abs=TOL)


def test_a_mate_and_a_placement_chain_through_each_other():
    from aicad import mate

    class Mixed(Part):
        def build(self):
            self.a = Bracket().at(0 * mm, 0 * mm, 100 * mm)
            self.b = Bracket()
            self.c = Bracket().on(self.b.top)
            mate(self.a.top, self.b.shelf)

    mixed = Mixed()
    built = evaluate(mixed)
    assert_frame(built.frame_of(mixed.b.shelf.ref), built.frame_of(mixed.a.top.ref).flipped())
    assert_frame(built.frame_of(mixed.c.origin), built.frame_of(mixed.b.top.ref))
    assert built.placement_of("b")["by"] == "joint"


# --- the transform (Hypothesis, the §8.8 fuzz column) --------------------------------------------------

unit = st.floats(-1, 1, allow_nan=False)
coord = st.floats(-500, 500, allow_nan=False)
angle = st.floats(-360, 360, allow_nan=False)


def _det(m):
    return (m[0][0] * (m[1][1] * m[2][2] - m[1][2] * m[2][1]) - m[0][1] * (m[1][0] * m[2][2] - m[1][2] * m[2][0])
            + m[0][2] * (m[1][0] * m[2][1] - m[1][1] * m[2][0]))


@given(st.tuples(coord, coord, coord), st.tuples(unit, unit, unit), angle, st.tuples(coord, coord), coord, angle)
def test_placement_transform_is_rigid_proper_and_lands_on_the_target(origin, normal, turn, offset, lift, spin):
    if sum(c * c for c in normal) < 1e-4:
        normal = (0.0, 0.0, 1.0)
    target = frame_from_normal(origin, normal, turn).placed(offset, lift, spin)
    trsf = placement_transform(target)
    m = [[trsf.Value(r, c) for c in (1, 2, 3)] for r in (1, 2, 3)]
    assert _det(m) == pytest.approx(1.0, abs=1e-9)
    for r in range(3):
        for c in range(3):
            dot = sum(m[k][r] * m[k][c] for k in range(3))
            assert dot == pytest.approx(1.0 if r == c else 0.0, abs=1e-9)
    assert_frame(WORLD.transformed(trsf), target)


@settings(max_examples=15, deadline=None)
@given(st.tuples(coord, coord, coord), st.sampled_from(["+x", "-x", "+y", "-y", "+z", "-z"]), angle,
       st.tuples(coord, coord), coord, angle)
def test_on_a_random_datum_lands_on_its_placed_frame(at, normal, turn, offset, lift, spin):
    class Rack(Assembly):
        def build(self):
            self.d = Datum.frame(at=tuple(c * mm for c in at), normal=normal, turn=turn * deg)
            self.b = Bracket().on(self.d, offset=(offset[0] * mm, offset[1] * mm), lift=lift * mm, turn=spin * deg)

    rack = Rack()
    built = evaluate(rack)
    want = built.frame_of(rack.d).placed(offset, lift, spin)
    assert_frame(built.frame_of(rack.b.origin), want)
    assert math.isclose(sum(a * b for a, b in zip(want.n, built.frame_of(rack.d).n)), 1.0, abs_tol=1e-9)
